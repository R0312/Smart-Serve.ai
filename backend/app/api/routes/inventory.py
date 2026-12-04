from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.inventory import (
    InventoryAdjustRequest,
    InventoryItemCreate,
    InventoryItemResponse,
    InventoryItemUpdate,
)
from app.services.inventory_service import InventoryService


router = APIRouter(
    prefix="/api/v1/inventory",
    tags=["Inventory"],
)


@router.post(
    "/",
    response_model=InventoryItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_inventory_item(
    data: InventoryItemCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await InventoryService.create_item(db, membership.restaurant_id, data)


@router.get("/", response_model=list[InventoryItemResponse])
async def list_inventory_items(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await InventoryService.list_items(db, membership.restaurant_id)


@router.get("/alerts", response_model=list[InventoryItemResponse])
async def get_low_stock_alerts(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await InventoryService.get_low_stock_alerts(db, membership.restaurant_id)


@router.patch("/{inventory_id}", response_model=InventoryItemResponse)
async def update_inventory_item(
    inventory_id: UUID,
    data: InventoryItemUpdate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await InventoryService.update_item(
        db, membership.restaurant_id, inventory_id, data
    )


@router.post("/{inventory_id}/adjust", response_model=InventoryItemResponse)
async def adjust_inventory_stock(
    inventory_id: UUID,
    data: InventoryAdjustRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await InventoryService.adjust_stock(
        db, membership.restaurant_id, inventory_id, data
    )
