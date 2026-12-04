from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.billing import (
    BillQuoteRequest,
    BillQuoteResponse,
    BillingSummaryResponse,
    InvoiceResponse,
    PaymentCreateRequest,
    PaymentResponse,
    PaymentResultResponse,
)
from app.services.billing_service import BillingService


router = APIRouter(
    prefix="/api/v1/billing",
    tags=["Billing & Payments"],
)


@router.post("/orders/{order_id}/quote", response_model=BillQuoteResponse)
async def quote_order_bill(
    order_id: UUID,
    data: BillQuoteRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.quote_bill(
        db, membership.restaurant_id, order_id, data
    )


@router.post("/orders/{order_id}/payments", response_model=PaymentResultResponse)
async def record_order_payment(
    order_id: UUID,
    data: PaymentCreateRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.record_payment(
        db, membership.restaurant_id, order_id, membership.user_id, data
    )


@router.get("/orders/{order_id}/payments", response_model=list[PaymentResponse])
async def list_order_payments(
    order_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.list_order_payments(
        db, membership.restaurant_id, order_id
    )


@router.post("/payments/{payment_id}/refund", response_model=PaymentResponse)
async def refund_payment(
    payment_id: UUID,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.refund_payment(
        db, membership.restaurant_id, payment_id
    )


@router.get("/orders/{order_id}/invoice", response_model=InvoiceResponse)
async def get_order_invoice(
    order_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.get_or_generate_invoice(
        db, membership.restaurant_id, order_id
    )


@router.get("/summary", response_model=BillingSummaryResponse)
async def get_billing_summary(
    since: datetime | None = Query(default=None),
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await BillingService.get_billing_summary(
        db, membership.restaurant_id, since=since
    )
