import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.ws_manager import kds_ws_manager
from app.models.menu import MenuItem, ModifierGroup
from app.models.order import KitchenTicket, Order, OrderItem
from app.models.table import RestaurantTable
from app.schemas.order import (
    KDSMetricsResponse,
    OrderCreate,
    OrderItemInput,
    OrderItemQuantityUpdate,
)
from app.services.inventory_service import InventoryService


CENT = Decimal("0.01")


def _money(val: Decimal) -> Decimal:
    return val.quantize(CENT, rounding=ROUND_HALF_UP)


class OrderService:
    """Service layer for POS orders, KOT generation, and Kitchen Display System."""

    @staticmethod
    def recalculate_totals(order: Order) -> None:
        active_items = [i for i in order.items if i.kot_status != "CANCELLED"]
        subtotal = sum((Decimal(i.line_total) for i in active_items), Decimal("0.00"))
        order.subtotal = _money(subtotal)
        discount = min(Decimal(order.discount_amount or 0), order.subtotal)
        order.discount_amount = _money(discount)
        tax_rate = Decimal(order.tax_rate if order.tax_rate is not None else Decimal("0.0500"))
        service_charge = Decimal(order.service_charge or 0)
        taxable = max(Decimal("0.00"), order.subtotal - order.discount_amount)
        order.tax_amount = _money(taxable * tax_rate)
        order.total_amount = _money(taxable + order.tax_amount + service_charge)

    @staticmethod
    async def _build_order_item(
        db: AsyncSession, restaurant_id: UUID, item_in: OrderItemInput
    ) -> OrderItem:
        result = await db.execute(
            select(MenuItem)
            .options(
                selectinload(MenuItem.modifier_groups).selectinload(
                    ModifierGroup.options
                )
            )
            .where(
                MenuItem.id == item_in.menu_item_id,
                MenuItem.restaurant_id == restaurant_id,
            )
        )
        menu_item = result.scalar_one_or_none()
        if not menu_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Menu item {item_in.menu_item_id} not found",
            )
        if not menu_item.is_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item '{menu_item.name}' is currently unavailable",
            )

        selected_ids = set(item_in.modifier_option_ids)
        allowed_options = {}
        for group in menu_item.modifier_groups:
            group_selected = [
                opt for opt in group.options if opt.id in selected_ids
            ]
            if group.is_required and len(group_selected) < max(1, group.min_select):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Modifier group '{group.name}' requires at least {max(1, group.min_select)} selection(s)",
                )
            if len(group_selected) < group.min_select:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Modifier group '{group.name}' requires at least {group.min_select} selection(s)",
                )
            if len(group_selected) > group.max_select:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Modifier group '{group.name}' allows at most {group.max_select} selection(s)",
                )
            for opt in group.options:
                allowed_options[opt.id] = opt

        unknown_opts = selected_ids - set(allowed_options.keys())
        if unknown_opts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more modifier options do not belong to this menu item",
            )

        modifiers_snapshot = []
        modifiers_total = Decimal("0.00")
        for opt_id in item_in.modifier_option_ids:
            opt = allowed_options[opt_id]
            if not opt.is_available:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Modifier option '{opt.name}' is currently unavailable",
                )
            modifiers_snapshot.append(
                {
                    "option_id": str(opt.id),
                    "name": opt.name,
                    "price_delta": str(opt.price_delta),
                }
            )
            modifiers_total += Decimal(opt.price_delta)

        unit_price = _money(Decimal(menu_item.price))
        modifiers_total = _money(modifiers_total)
        line_total = _money((unit_price + modifiers_total) * item_in.quantity)

        return OrderItem(
            menu_item_id=menu_item.id,
            item_name_snapshot=menu_item.name,
            station=menu_item.station,
            unit_price=unit_price,
            quantity=item_in.quantity,
            modifiers_snapshot=modifiers_snapshot,
            modifiers_total=modifiers_total,
            line_total=line_total,
            notes=item_in.notes,
        )

    @staticmethod
    async def create_order(
        db: AsyncSession,
        restaurant_id: UUID,
        user_id: UUID | None,
        data: OrderCreate,
    ) -> Order:
        if data.table_id is not None:
            table_res = await db.execute(
                select(RestaurantTable).where(
                    RestaurantTable.id == data.table_id,
                    RestaurantTable.restaurant_id == restaurant_id,
                )
            )
            if table_res.scalar_one_or_none() is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Table not found in this restaurant",
                )

        count_res = await db.execute(
            select(func.count(Order.id)).where(Order.restaurant_id == restaurant_id)
        )
        seq = int(count_res.scalar_one()) + 1
        order_number = f"ORD-{seq:04d}-{uuid.uuid4().hex[:4].upper()}"

        order = Order(
            restaurant_id=restaurant_id,
            table_id=data.table_id,
            created_by_user_id=user_id,
            order_number=order_number,
            order_type=data.order_type,
            status="DRAFT",
            customer_name=data.customer_name,
            notes=data.notes,
            discount_amount=Decimal("0.00"),
            tax_rate=data.tax_rate,
            service_charge=_money(data.service_charge),
        )

        for item_in in data.items:
            order_item = await OrderService._build_order_item(
                db, restaurant_id, item_in
            )
            order.items.append(order_item)

        OrderService.recalculate_totals(order)
        db.add(order)
        await db.commit()

        loaded = await OrderService.get_order(db, restaurant_id, order.id)
        if data.auto_confirm:
            return await OrderService.confirm_and_fire_kot(
                db, restaurant_id, loaded.id
            )
        return loaded

    @staticmethod
    async def get_order(
        db: AsyncSession, restaurant_id: UUID, order_id: UUID
    ) -> Order:
        result = await db.execute(
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.kitchen_tickets),
            )
            .where(Order.id == order_id, Order.restaurant_id == restaurant_id)
            .execution_options(populate_existing=True)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )
        return order

    @staticmethod
    async def list_orders(
        db: AsyncSession,
        restaurant_id: UUID,
        status_filter: str | None = None,
        table_id: UUID | None = None,
        limit: int = 50,
    ) -> list[Order]:
        query = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.kitchen_tickets),
            )
            .where(Order.restaurant_id == restaurant_id)
        )
        if status_filter:
            query = query.where(Order.status == status_filter.upper())
        if table_id:
            query = query.where(Order.table_id == table_id)
        query = query.order_by(Order.created_at.desc()).limit(limit).execution_options(
            populate_existing=True
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def add_item(
        db: AsyncSession,
        restaurant_id: UUID,
        order_id: UUID,
        item_in: OrderItemInput,
    ) -> Order:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        if order.status in {"COMPLETED", "CANCELLED"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot add items to a {order.status} order",
            )
        order_item = await OrderService._build_order_item(
            db, restaurant_id, item_in
        )
        order.items.append(order_item)
        OrderService.recalculate_totals(order)
        await db.commit()
        return await OrderService.get_order(db, restaurant_id, order.id)

    @staticmethod
    async def update_item_quantity(
        db: AsyncSession,
        restaurant_id: UUID,
        order_id: UUID,
        order_item_id: UUID,
        data: OrderItemQuantityUpdate,
    ) -> Order:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        target = next((i for i in order.items if i.id == order_item_id), None)
        if not target:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order item not found",
            )
        if target.kot_ticket_id is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify quantity of an item already sent to kitchen",
            )
        target.quantity = data.quantity
        if data.notes is not None:
            target.notes = data.notes
        target.line_total = _money(
            (Decimal(target.unit_price) + Decimal(target.modifiers_total))
            * target.quantity
        )
        OrderService.recalculate_totals(order)
        await db.commit()
        return await OrderService.get_order(db, restaurant_id, order.id)

    @staticmethod
    async def remove_item(
        db: AsyncSession,
        restaurant_id: UUID,
        order_id: UUID,
        order_item_id: UUID,
    ) -> Order:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        target = next((i for i in order.items if i.id == order_item_id), None)
        if not target:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order item not found",
            )
        if target.kot_ticket_id is not None:
            target.kot_status = "CANCELLED"
        else:
            order.items.remove(target)
        OrderService.recalculate_totals(order)
        await db.commit()
        return await OrderService.get_order(db, restaurant_id, order.id)

    @staticmethod
    async def confirm_and_fire_kot(
        db: AsyncSession, restaurant_id: UUID, order_id: UUID
    ) -> Order:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        if order.status == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot confirm a cancelled order",
            )

        pending_items = [
            i
            for i in order.items
            if i.kot_ticket_id is None and i.kot_status == "PENDING"
        ]
        if not pending_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No pending items to send to kitchen",
            )

        # Deduct linked inventory
        item_quantities: dict[UUID, int] = defaultdict(int)
        for item in pending_items:
            if item.menu_item_id is not None:
                item_quantities[item.menu_item_id] += item.quantity
        await InventoryService.deduct_for_menu_items(
            db, restaurant_id, dict(item_quantities)
        )

        # Group pending items by kitchen station
        station_groups: dict[str, list[OrderItem]] = defaultdict(list)
        for item in pending_items:
            station_groups[item.station].append(item)

        kot_count_res = await db.execute(
            select(func.count(KitchenTicket.id)).where(
                KitchenTicket.restaurant_id == restaurant_id
            )
        )
        kot_seq = int(kot_count_res.scalar_one())

        created_tickets: list[KitchenTicket] = []
        for idx, (station, station_items) in enumerate(station_groups.items(), start=1):
            ticket_num = f"KOT-{kot_seq + idx:04d}-{uuid.uuid4().hex[:3].upper()}"
            ticket = KitchenTicket(
                restaurant_id=restaurant_id,
                order_id=order.id,
                ticket_number=ticket_num,
                station=station,
                status="QUEUED",
                notes=order.notes,
            )
            db.add(ticket)
            await db.flush()
            for item in station_items:
                item.kot_ticket_id = ticket.id
            created_tickets.append(ticket)

        if order.status == "DRAFT":
            order.status = "CONFIRMED"

        if order.table_id is not None and order.order_type == "DINE_IN":
            table_res = await db.execute(
                select(RestaurantTable).where(
                    RestaurantTable.id == order.table_id,
                    RestaurantTable.restaurant_id == restaurant_id,
                )
            )
            table = table_res.scalar_one_or_none()
            if table and table.status != "OCCUPIED":
                table.status = "OCCUPIED"

        await db.commit()
        updated_order = await OrderService.get_order(db, restaurant_id, order.id)

        for ticket in created_tickets:
            await kds_ws_manager.broadcast(
                restaurant_id,
                "kot.created",
                {
                    "ticket_id": str(ticket.id),
                    "ticket_number": ticket.ticket_number,
                    "order_id": str(order.id),
                    "order_number": order.order_number,
                    "station": ticket.station,
                    "status": ticket.status,
                },
            )
        await kds_ws_manager.broadcast(
            restaurant_id,
            "order.updated",
            {
                "order_id": str(updated_order.id),
                "order_number": updated_order.order_number,
                "status": updated_order.status,
            },
        )
        return updated_order

    @staticmethod
    async def update_order_status(
        db: AsyncSession, restaurant_id: UUID, order_id: UUID, new_status: str
    ) -> Order:
        order = await OrderService.get_order(db, restaurant_id, order_id)
        order.status = new_status
        if new_status == "CANCELLED":
            for item in order.items:
                if item.kot_status in {"PENDING", "IN_PROGRESS"}:
                    item.kot_status = "CANCELLED"
            for ticket in order.kitchen_tickets:
                if ticket.status in {"QUEUED", "PREPARING"}:
                    ticket.status = "BUMPED"
                    ticket.completed_at = datetime.now(timezone.utc)
        await db.commit()
        updated = await OrderService.get_order(db, restaurant_id, order.id)
        await kds_ws_manager.broadcast(
            restaurant_id,
            "order.updated",
            {
                "order_id": str(updated.id),
                "order_number": updated.order_number,
                "status": updated.status,
            },
        )
        return updated

    # ==========================================
    # KDS (KITCHEN DISPLAY SYSTEM)
    # ==========================================

    @staticmethod
    async def list_kds_tickets(
        db: AsyncSession,
        restaurant_id: UUID,
        station: str | None = None,
        status_filter: str | None = None,
        include_bumped: bool = False,
    ) -> list[KitchenTicket]:
        query = select(KitchenTicket).where(
            KitchenTicket.restaurant_id == restaurant_id
        )
        if station:
            query = query.where(KitchenTicket.station == station.upper())
        if status_filter:
            query = query.where(KitchenTicket.status == status_filter.upper())
        elif not include_bumped:
            query = query.where(KitchenTicket.status != "BUMPED")
        query = query.order_by(
            KitchenTicket.priority.desc(), KitchenTicket.created_at.asc()
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_kds_ticket_status(
        db: AsyncSession,
        restaurant_id: UUID,
        ticket_id: UUID,
        new_status: str,
    ) -> KitchenTicket:
        result = await db.execute(
            select(KitchenTicket).where(
                KitchenTicket.id == ticket_id,
                KitchenTicket.restaurant_id == restaurant_id,
            )
        )
        ticket = result.scalar_one_or_none()
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kitchen ticket not found",
            )

        now = datetime.now(timezone.utc)
        ticket.status = new_status
        if new_status == "PREPARING" and ticket.started_at is None:
            ticket.started_at = now
        elif new_status in {"READY", "BUMPED"}:
            if ticket.started_at is None:
                ticket.started_at = now
            if ticket.completed_at is None:
                ticket.completed_at = now

        kot_item_map = {
            "QUEUED": "PENDING",
            "PREPARING": "IN_PROGRESS",
            "READY": "READY",
            "BUMPED": "SERVED",
        }
        order = await OrderService.get_order(db, restaurant_id, ticket.order_id)
        for item in order.items:
            if item.kot_ticket_id == ticket.id and item.kot_status != "CANCELLED":
                item.kot_status = kot_item_map[new_status]

        active_items = [i for i in order.items if i.kot_status != "CANCELLED"]
        if active_items:
            statuses = {i.kot_status for i in active_items}
            if statuses == {"SERVED"} and order.status not in {"COMPLETED", "CANCELLED"}:
                order.status = "SERVED"
            elif statuses <= {"READY", "SERVED"} and "READY" in statuses:
                order.status = "READY"
            elif "IN_PROGRESS" in statuses and order.status in {"CONFIRMED", "DRAFT"}:
                order.status = "PREPARING"

        await db.commit()
        await db.refresh(ticket)

        await kds_ws_manager.broadcast(
            restaurant_id,
            "kot.updated",
            {
                "ticket_id": str(ticket.id),
                "ticket_number": ticket.ticket_number,
                "order_id": str(order.id),
                "order_number": order.order_number,
                "station": ticket.station,
                "status": ticket.status,
                "order_status": order.status,
            },
        )
        return ticket

    @staticmethod
    async def get_kds_metrics(
        db: AsyncSession, restaurant_id: UUID
    ) -> KDSMetricsResponse:
        result = await db.execute(
            select(KitchenTicket).where(
                KitchenTicket.restaurant_id == restaurant_id
            )
        )
        tickets = list(result.scalars().all())
        queued = sum(1 for t in tickets if t.status == "QUEUED")
        preparing = sum(1 for t in tickets if t.status == "PREPARING")
        ready = sum(1 for t in tickets if t.status == "READY")

        by_station: dict[str, int] = defaultdict(int)
        prep_durations: list[float] = []
        for t in tickets:
            if t.status != "BUMPED":
                by_station[t.station] += 1
            if t.started_at and t.completed_at:
                start = t.started_at if t.started_at.tzinfo else t.started_at.replace(tzinfo=timezone.utc)
                end = t.completed_at if t.completed_at.tzinfo else t.completed_at.replace(tzinfo=timezone.utc)
                prep_durations.append((end - start).total_seconds() / 60.0)

        avg_prep = (
            round(sum(prep_durations) / len(prep_durations), 2)
            if prep_durations
            else None
        )
        return KDSMetricsResponse(
            queued_count=queued,
            preparing_count=preparing,
            ready_count=ready,
            avg_prep_minutes=avg_prep,
            by_station=dict(by_station),
        )
