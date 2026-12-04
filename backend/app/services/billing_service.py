import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import Invoice, Payment
from app.models.order import Order
from app.models.table import RestaurantTable
from app.schemas.billing import (
    BillQuoteRequest,
    BillingSummaryResponse,
    PaymentCreateRequest,
)
from app.services.order_service import OrderService


CENT = Decimal("0.01")


def _money(val: Decimal) -> Decimal:
    return val.quantize(CENT, rounding=ROUND_HALF_UP)


class BillingService:
    """Service layer for bill quotes, split payments, refunds, invoices, and sales summaries."""

    @staticmethod
    async def _paid_and_tip_totals(
        db: AsyncSession, order_id: UUID
    ) -> tuple[Decimal, Decimal]:
        res = await db.execute(
            select(Payment).where(
                Payment.order_id == order_id, Payment.status == "COMPLETED"
            )
        )
        payments = list(res.scalars().all())
        paid = _money(sum((Decimal(p.amount) for p in payments), Decimal("0.00")))
        tips = _money(sum((Decimal(p.tip_amount) for p in payments), Decimal("0.00")))
        return paid, tips

    @staticmethod
    async def quote_bill(
        db: AsyncSession,
        restaurant_id: UUID,
        order_id: UUID,
        data: BillQuoteRequest,
    ) -> dict:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        if order.status == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot quote a cancelled order",
            )
        if order.payment_status == "PAID":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order is already fully paid",
            )

        if data.tax_rate is not None:
            order.tax_rate = data.tax_rate
        if data.service_charge is not None:
            order.service_charge = _money(data.service_charge)

        if data.discount_percent is not None:
            order.discount_amount = _money(
                Decimal(order.subtotal) * (data.discount_percent / Decimal("100"))
            )
        elif data.discount_amount is not None:
            order.discount_amount = _money(data.discount_amount)

        OrderService.recalculate_totals(order)
        await db.commit()
        await db.refresh(order)

        paid, _ = await BillingService._paid_and_tip_totals(db, order.id)
        balance_due = max(Decimal("0.00"), _money(Decimal(order.total_amount) - paid))

        return {
            "order_id": order.id,
            "order_number": order.order_number,
            "subtotal": order.subtotal,
            "discount_amount": order.discount_amount,
            "tax_rate": order.tax_rate,
            "tax_amount": order.tax_amount,
            "service_charge": order.service_charge,
            "total_amount": order.total_amount,
            "amount_paid": paid,
            "balance_due": balance_due,
            "payment_status": order.payment_status,
        }

    @staticmethod
    async def _upsert_invoice(
        db: AsyncSession, order: Order, amount_paid: Decimal, tip_total: Decimal
    ) -> Invoice:
        existing_res = await db.execute(
            select(Invoice).where(Invoice.order_id == order.id)
        )
        invoice = existing_res.scalar_one_or_none()
        line_items = [
            {
                "item_name": i.item_name_snapshot,
                "quantity": i.quantity,
                "unit_price": str(i.unit_price),
                "modifiers": i.modifiers_snapshot,
                "line_total": str(i.line_total),
            }
            for i in order.items
            if i.kot_status != "CANCELLED"
        ]

        if invoice is None:
            count_res = await db.execute(
                select(func.count(Invoice.id)).where(
                    Invoice.restaurant_id == order.restaurant_id
                )
            )
            seq = int(count_res.scalar_one()) + 1
            inv_num = f"INV-{seq:05d}-{uuid.uuid4().hex[:4].upper()}"
            invoice = Invoice(
                restaurant_id=order.restaurant_id,
                order_id=order.id,
                invoice_number=inv_num,
                subtotal=order.subtotal,
                tax_rate=order.tax_rate,
                tax_amount=order.tax_amount,
                discount_amount=order.discount_amount,
                service_charge=order.service_charge,
                tip_total=tip_total,
                total_amount=order.total_amount,
                amount_paid=amount_paid,
                line_items_snapshot=line_items,
            )
            db.add(invoice)
        else:
            invoice.subtotal = order.subtotal
            invoice.tax_rate = order.tax_rate
            invoice.tax_amount = order.tax_amount
            invoice.discount_amount = order.discount_amount
            invoice.service_charge = order.service_charge
            invoice.tip_total = tip_total
            invoice.total_amount = order.total_amount
            invoice.amount_paid = amount_paid
            invoice.line_items_snapshot = line_items
        return invoice

    @staticmethod
    async def record_payment(
        db: AsyncSession,
        restaurant_id: UUID,
        order_id: UUID,
        user_id: UUID | None,
        data: PaymentCreateRequest,
    ) -> dict:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        if order.status == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot pay for a cancelled order",
            )
        if order.payment_status == "PAID":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order is already fully paid",
            )

        already_paid, current_tips = await BillingService._paid_and_tip_totals(
            db, order.id
        )
        balance_due = _money(Decimal(order.total_amount) - already_paid)
        pay_amount = _money(data.amount)

        if pay_amount > balance_due:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment amount ({pay_amount}) exceeds remaining balance due ({balance_due})",
            )

        payment = Payment(
            restaurant_id=restaurant_id,
            order_id=order.id,
            amount=pay_amount,
            tip_amount=_money(data.tip_amount),
            method=data.method,
            status="COMPLETED",
            reference_number=data.reference_number,
            processed_by_user_id=user_id,
        )
        db.add(payment)

        new_paid = _money(already_paid + pay_amount)
        new_tips = _money(current_tips + _money(data.tip_amount))
        new_balance = max(Decimal("0.00"), _money(Decimal(order.total_amount) - new_paid))

        if new_balance == Decimal("0.00"):
            order.payment_status = "PAID"
            order.status = "COMPLETED"
            await BillingService._upsert_invoice(db, order, new_paid, new_tips)

            if order.table_id is not None:
                open_other_res = await db.execute(
                    select(func.count(Order.id)).where(
                        Order.restaurant_id == restaurant_id,
                        Order.table_id == order.table_id,
                        Order.id != order.id,
                        Order.status.notin_(["COMPLETED", "CANCELLED"]),
                    )
                )
                if int(open_other_res.scalar_one()) == 0:
                    table_res = await db.execute(
                        select(RestaurantTable).where(
                            RestaurantTable.id == order.table_id,
                            RestaurantTable.restaurant_id == restaurant_id,
                        )
                    )
                    table = table_res.scalar_one_or_none()
                    if table:
                        table.status = data.release_table_status
        else:
            order.payment_status = "PARTIAL"

        await db.commit()
        await db.refresh(payment)
        await db.refresh(order)

        return {
            "payment": payment,
            "order_id": order.id,
            "payment_status": order.payment_status,
            "order_status": order.status,
            "total_amount": order.total_amount,
            "amount_paid": new_paid,
            "balance_due": new_balance,
        }

    @staticmethod
    async def list_order_payments(
        db: AsyncSession, restaurant_id: UUID, order_id: UUID
    ) -> list[Payment]:
        await OrderService.get_order(db, restaurant_id, order_id)
        res = await db.execute(
            select(Payment)
            .where(
                Payment.restaurant_id == restaurant_id,
                Payment.order_id == order_id,
            )
            .order_by(Payment.created_at.asc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def refund_payment(
        db: AsyncSession, restaurant_id: UUID, payment_id: UUID
    ) -> Payment:
        res = await db.execute(
            select(Payment).where(
                Payment.id == payment_id,
                Payment.restaurant_id == restaurant_id,
            )
        )
        payment = res.scalar_one_or_none()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )
        if payment.status == "REFUNDED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment is already refunded",
            )

        payment.status = "REFUNDED"
        await db.flush()

        order = await OrderService.get_order(db, restaurant_id, payment.order_id)
        remaining_paid, remaining_tips = await BillingService._paid_and_tip_totals(
            db, order.id
        )
        if remaining_paid == Decimal("0.00"):
            order.payment_status = "REFUNDED"
        elif remaining_paid < Decimal(order.total_amount):
            order.payment_status = "PARTIAL"

        inv_res = await db.execute(
            select(Invoice).where(Invoice.order_id == order.id)
        )
        invoice = inv_res.scalar_one_or_none()
        if invoice:
            invoice.amount_paid = remaining_paid
            invoice.tip_total = remaining_tips

        await db.commit()
        await db.refresh(payment)
        return payment

    @staticmethod
    async def get_or_generate_invoice(
        db: AsyncSession, restaurant_id: UUID, order_id: UUID
    ) -> Invoice:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        paid, tips = await BillingService._paid_and_tip_totals(db, order.id)
        invoice = await BillingService._upsert_invoice(db, order, paid, tips)
        await db.commit()
        await db.refresh(invoice)
        return invoice

    @staticmethod
    async def get_billing_summary(
        db: AsyncSession,
        restaurant_id: UUID,
        since: datetime | None = None,
    ) -> BillingSummaryResponse:
        order_q = select(Order).where(
            Order.restaurant_id == restaurant_id, Order.status != "CANCELLED"
        )
        pay_q = select(Payment).where(
            Payment.restaurant_id == restaurant_id, Payment.status == "COMPLETED"
        )
        if since is not None:
            order_q = order_q.where(Order.created_at >= since)
            pay_q = pay_q.where(Payment.created_at >= since)

        orders = list((await db.execute(order_q)).scalars().all())
        payments = list((await db.execute(pay_q)).scalars().all())

        paid_orders = [o for o in orders if o.payment_status == "PAID"]
        gross_revenue = _money(
            sum((Decimal(o.total_amount) for o in paid_orders), Decimal("0.00"))
        )
        total_tax = _money(
            sum((Decimal(o.tax_amount) for o in paid_orders), Decimal("0.00"))
        )
        total_discounts = _money(
            sum((Decimal(o.discount_amount) for o in paid_orders), Decimal("0.00"))
        )
        total_tips = _money(
            sum((Decimal(p.tip_amount) for p in payments), Decimal("0.00"))
        )
        avg_ticket = (
            _money(gross_revenue / Decimal(len(paid_orders)))
            if paid_orders
            else Decimal("0.00")
        )

        by_method: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for p in payments:
            by_method[p.method] = _money(by_method[p.method] + Decimal(p.amount))

        return BillingSummaryResponse(
            total_orders=len(orders),
            paid_orders=len(paid_orders),
            gross_revenue=gross_revenue,
            total_tax=total_tax,
            total_discounts=total_discounts,
            total_tips=total_tips,
            average_ticket=avg_ticket,
            payments_by_method=dict(by_method),
        )
