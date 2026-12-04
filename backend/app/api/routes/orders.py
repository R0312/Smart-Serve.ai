from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.order import (
    OrderCreate,
    OrderItemInput,
    OrderItemQuantityUpdate,
    OrderResponse,
    OrderStatusUpdate,
)
from app.services.order_service import OrderService


router = APIRouter(
    prefix="/api/v1/orders",
    tags=["Orders"],
)


@router.post(
    "/",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_order(
    data: OrderCreate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.create_order(
        db, membership.restaurant_id, membership.user_id, data
    )


@router.get("/", response_model=list[OrderResponse])
async def list_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    table_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.list_orders(
        db,
        membership.restaurant_id,
        status_filter=status_filter,
        table_id=table_id,
        limit=limit,
    )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.get_order(db, membership.restaurant_id, order_id)


@router.post("/{order_id}/items", response_model=OrderResponse)
async def add_order_item(
    order_id: UUID,
    item: OrderItemInput,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.add_item(
        db, membership.restaurant_id, order_id, item
    )


@router.patch("/{order_id}/items/{order_item_id}", response_model=OrderResponse)
async def update_order_item_quantity(
    order_id: UUID,
    order_item_id: UUID,
    data: OrderItemQuantityUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.update_item_quantity(
        db, membership.restaurant_id, order_id, order_item_id, data
    )


@router.delete("/{order_id}/items/{order_item_id}", response_model=OrderResponse)
async def remove_order_item(
    order_id: UUID,
    order_item_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.remove_item(
        db, membership.restaurant_id, order_id, order_item_id
    )


@router.post("/{order_id}/confirm", response_model=OrderResponse)
async def confirm_order_and_fire_kot(
    order_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.confirm_and_fire_kot(
        db, membership.restaurant_id, order_id
    )


@router.post("/{order_id}/fire-kot", response_model=OrderResponse)
async def fire_additional_kot(
    order_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.confirm_and_fire_kot(
        db, membership.restaurant_id, order_id
    )


@router.patch("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: UUID,
    data: OrderStatusUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.update_order_status(
        db, membership.restaurant_id, order_id, data.status
    )
