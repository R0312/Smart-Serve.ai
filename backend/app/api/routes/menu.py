from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.menu import (
    MenuCategoryCreate,
    MenuCategoryResponse,
    MenuCategoryUpdate,
    MenuItemAvailabilityUpdate,
    MenuItemCreate,
    MenuItemResponse,
    MenuItemUpdate,
    ModifierGroupCreate,
    ModifierGroupResponse,
    ModifierGroupUpdate,
    ModifierOptionCreate,
    ModifierOptionResponse,
)
from app.services.menu_service import MenuService


router = APIRouter(
    prefix="/api/v1/menu",
    tags=["Menu & Modifiers"],
)


# ==========================================
# CATEGORIES
# ==========================================


@router.post(
    "/categories",
    response_model=MenuCategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    data: MenuCategoryCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.create_category(db, membership.restaurant_id, data)


@router.get("/categories", response_model=list[MenuCategoryResponse])
async def list_categories(
    active_only: bool = Query(default=False),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.list_categories(
        db, membership.restaurant_id, active_only=active_only
    )


@router.patch("/categories/{category_id}", response_model=MenuCategoryResponse)
async def update_category(
    category_id: UUID,
    data: MenuCategoryUpdate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.update_category(
        db, membership.restaurant_id, category_id, data
    )


@router.delete("/categories/{category_id}")
async def delete_category(
    category_id: UUID,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.delete_category(
        db, membership.restaurant_id, category_id
    )


# ==========================================
# MODIFIER GROUPS & OPTIONS
# ==========================================


@router.post(
    "/modifier-groups",
    response_model=ModifierGroupResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_modifier_group(
    data: ModifierGroupCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.create_modifier_group(
        db, membership.restaurant_id, data
    )


@router.get("/modifier-groups", response_model=list[ModifierGroupResponse])
async def list_modifier_groups(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.list_modifier_groups(db, membership.restaurant_id)


@router.patch("/modifier-groups/{group_id}", response_model=ModifierGroupResponse)
async def update_modifier_group(
    group_id: UUID,
    data: ModifierGroupUpdate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.update_modifier_group(
        db, membership.restaurant_id, group_id, data
    )


@router.post(
    "/modifier-groups/{group_id}/options",
    response_model=ModifierOptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_modifier_option(
    group_id: UUID,
    data: ModifierOptionCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.add_modifier_option(
        db, membership.restaurant_id, group_id, data
    )


# ==========================================
# MENU ITEMS
# ==========================================


@router.post(
    "/items",
    response_model=MenuItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_menu_item(
    data: MenuItemCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.create_item(db, membership.restaurant_id, data)


@router.get("/items", response_model=list[MenuItemResponse])
async def list_menu_items(
    category_id: UUID | None = Query(default=None),
    available_only: bool = Query(default=False),
    station: str | None = Query(default=None),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.list_items(
        db,
        membership.restaurant_id,
        category_id=category_id,
        available_only=available_only,
        station=station,
    )


@router.get("/items/{item_id}", response_model=MenuItemResponse)
async def get_menu_item(
    item_id: UUID,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.get_item(db, membership.restaurant_id, item_id)


@router.patch("/items/{item_id}", response_model=MenuItemResponse)
async def update_menu_item(
    item_id: UUID,
    data: MenuItemUpdate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.update_item(
        db, membership.restaurant_id, item_id, data
    )


@router.patch("/items/{item_id}/availability", response_model=MenuItemResponse)
async def set_menu_item_availability(
    item_id: UUID,
    data: MenuItemAvailabilityUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.set_item_availability(
        db, membership.restaurant_id, item_id, data.is_available
    )


@router.delete("/items/{item_id}")
async def delete_menu_item(
    item_id: UUID,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await MenuService.delete_item(db, membership.restaurant_id, item_id)
