from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryItem
from app.models.menu import MenuItem
from app.schemas.inventory import (
    InventoryAdjustRequest,
    InventoryItemCreate,
    InventoryItemUpdate,
)


def _serialize_inventory(item: InventoryItem) -> dict:
    return {
        "id": item.id,
        "restaurant_id": item.restaurant_id,
        "menu_item_id": item.menu_item_id,
        "name": item.name,
        "sku": item.sku,
        "unit": item.unit,
        "quantity_on_hand": item.quantity_on_hand,
        "reorder_threshold": item.reorder_threshold,
        "units_per_order": item.units_per_order,
        "cost_per_unit": item.cost_per_unit,
        "is_low_stock": item.quantity_on_hand <= item.reorder_threshold,
        "updated_at": item.updated_at,
    }


class InventoryService:
    """Service layer for inventory tracking, stock deductions, and low-stock alerts."""

    @staticmethod
    async def create_item(
        db: AsyncSession, restaurant_id: UUID, data: InventoryItemCreate
    ) -> dict:
        if data.menu_item_id is not None:
            menu_res = await db.execute(
                select(MenuItem.id).where(
                    MenuItem.id == data.menu_item_id,
                    MenuItem.restaurant_id == restaurant_id,
                )
            )
            if menu_res.scalar_one_or_none() is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Linked menu item not found in this restaurant",
                )

        item = InventoryItem(restaurant_id=restaurant_id, **data.model_dump())
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return _serialize_inventory(item)

    @staticmethod
    async def list_items(db: AsyncSession, restaurant_id: UUID) -> list[dict]:
        result = await db.execute(
            select(InventoryItem)
            .where(InventoryItem.restaurant_id == restaurant_id)
            .order_by(InventoryItem.name.asc())
        )
        return [_serialize_inventory(item) for item in result.scalars().all()]

    @staticmethod
    async def get_low_stock_alerts(
        db: AsyncSession, restaurant_id: UUID
    ) -> list[dict]:
        result = await db.execute(
            select(InventoryItem)
            .where(
                InventoryItem.restaurant_id == restaurant_id,
                InventoryItem.quantity_on_hand <= InventoryItem.reorder_threshold,
            )
            .order_by(InventoryItem.quantity_on_hand.asc())
        )
        return [_serialize_inventory(item) for item in result.scalars().all()]

    @staticmethod
    async def update_item(
        db: AsyncSession,
        restaurant_id: UUID,
        inventory_id: UUID,
        data: InventoryItemUpdate,
    ) -> dict:
        result = await db.execute(
            select(InventoryItem).where(
                InventoryItem.id == inventory_id,
                InventoryItem.restaurant_id == restaurant_id,
            )
        )
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory item not found",
            )
        changes = data.model_dump(exclude_unset=True)
        if "menu_item_id" in changes and changes["menu_item_id"] is not None:
            menu_res = await db.execute(
                select(MenuItem.id).where(
                    MenuItem.id == changes["menu_item_id"],
                    MenuItem.restaurant_id == restaurant_id,
                )
            )
            if menu_res.scalar_one_or_none() is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Linked menu item not found in this restaurant",
                )
        for k, v in changes.items():
            setattr(item, k, v)
        await db.commit()
        await db.refresh(item)
        return _serialize_inventory(item)

    @staticmethod
    async def adjust_stock(
        db: AsyncSession,
        restaurant_id: UUID,
        inventory_id: UUID,
        data: InventoryAdjustRequest,
    ) -> dict:
        result = await db.execute(
            select(InventoryItem).where(
                InventoryItem.id == inventory_id,
                InventoryItem.restaurant_id == restaurant_id,
            )
        )
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory item not found",
            )
        new_qty = item.quantity_on_hand + data.delta
        if new_qty < Decimal("0"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient inventory quantity for adjustment",
            )
        item.quantity_on_hand = new_qty
        await db.commit()
        await db.refresh(item)
        return _serialize_inventory(item)

    @staticmethod
    async def deduct_for_menu_items(
        db: AsyncSession,
        restaurant_id: UUID,
        item_quantities: dict[UUID, int],
    ) -> None:
        """Deduct linked inventory when an order is confirmed. Clamps to 0 and marks 86 if depleted."""
        if not item_quantities:
            return
        result = await db.execute(
            select(InventoryItem).where(
                InventoryItem.restaurant_id == restaurant_id,
                InventoryItem.menu_item_id.in_(list(item_quantities.keys())),
            )
        )
        for inv in result.scalars().all():
            ordered_qty = item_quantities.get(inv.menu_item_id, 0)
            if ordered_qty <= 0:
                continue
            deduction = inv.units_per_order * Decimal(ordered_qty)
            inv.quantity_on_hand = max(Decimal("0.000"), inv.quantity_on_hand - deduction)
            if inv.quantity_on_hand == Decimal("0.000") and inv.menu_item_id is not None:
                menu_res = await db.execute(
                    select(MenuItem).where(MenuItem.id == inv.menu_item_id)
                )
                menu_item = menu_res.scalar_one_or_none()
                if menu_item:
                    menu_item.is_available = False
