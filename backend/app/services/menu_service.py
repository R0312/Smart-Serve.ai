from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.menu import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
)
from app.schemas.menu import (
    MenuCategoryCreate,
    MenuCategoryUpdate,
    MenuItemCreate,
    MenuItemUpdate,
    ModifierGroupCreate,
    ModifierGroupUpdate,
    ModifierOptionCreate,
)


class MenuService:
    """Service layer for menu categories, menu items, and modifier groups."""

    # ==========================================
    # CATEGORIES
    # ==========================================

    @staticmethod
    async def create_category(
        db: AsyncSession, restaurant_id: UUID, data: MenuCategoryCreate
    ) -> MenuCategory:
        category = MenuCategory(restaurant_id=restaurant_id, **data.model_dump())
        db.add(category)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category with this name already exists in the restaurant",
            )
        await db.refresh(category)
        return category

    @staticmethod
    async def list_categories(
        db: AsyncSession, restaurant_id: UUID, active_only: bool = False
    ) -> list[MenuCategory]:
        query = select(MenuCategory).where(MenuCategory.restaurant_id == restaurant_id)
        if active_only:
            query = query.where(MenuCategory.is_active.is_(True))
        query = query.order_by(MenuCategory.display_order.asc(), MenuCategory.name.asc())
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_category(
        db: AsyncSession,
        restaurant_id: UUID,
        category_id: UUID,
        data: MenuCategoryUpdate,
    ) -> MenuCategory:
        result = await db.execute(
            select(MenuCategory).where(
                MenuCategory.id == category_id,
                MenuCategory.restaurant_id == restaurant_id,
            )
        )
        category = result.scalar_one_or_none()
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu category not found",
            )
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(category, key, value)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category with this name already exists in the restaurant",
            )
        await db.refresh(category)
        return category

    @staticmethod
    async def delete_category(
        db: AsyncSession, restaurant_id: UUID, category_id: UUID
    ) -> dict[str, str]:
        result = await db.execute(
            select(MenuCategory).where(
                MenuCategory.id == category_id,
                MenuCategory.restaurant_id == restaurant_id,
            )
        )
        category = result.scalar_one_or_none()
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu category not found",
            )
        await db.delete(category)
        await db.commit()
        return {"message": "Category deleted successfully"}

    # ==========================================
    # MODIFIER GROUPS & OPTIONS
    # ==========================================

    @staticmethod
    async def create_modifier_group(
        db: AsyncSession, restaurant_id: UUID, data: ModifierGroupCreate
    ) -> ModifierGroup:
        if data.max_select < data.min_select:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="max_select must be greater than or equal to min_select",
            )
        group = ModifierGroup(
            restaurant_id=restaurant_id,
            name=data.name,
            is_required=data.is_required,
            min_select=data.min_select,
            max_select=data.max_select,
        )
        for opt in data.options:
            group.options.append(ModifierOption(**opt.model_dump()))
        db.add(group)
        await db.commit()
        return await MenuService.get_modifier_group(db, restaurant_id, group.id)

    @staticmethod
    async def list_modifier_groups(
        db: AsyncSession, restaurant_id: UUID
    ) -> list[ModifierGroup]:
        result = await db.execute(
            select(ModifierGroup)
            .options(selectinload(ModifierGroup.options))
            .where(ModifierGroup.restaurant_id == restaurant_id)
            .order_by(ModifierGroup.created_at.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_modifier_group(
        db: AsyncSession, restaurant_id: UUID, group_id: UUID
    ) -> ModifierGroup:
        result = await db.execute(
            select(ModifierGroup)
            .options(selectinload(ModifierGroup.options))
            .where(
                ModifierGroup.id == group_id,
                ModifierGroup.restaurant_id == restaurant_id,
            )
            .execution_options(populate_existing=True)
        )
        group = result.scalar_one_or_none()
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Modifier group not found",
            )
        return group

    @staticmethod
    async def update_modifier_group(
        db: AsyncSession,
        restaurant_id: UUID,
        group_id: UUID,
        data: ModifierGroupUpdate,
    ) -> ModifierGroup:
        group = await MenuService.get_modifier_group(db, restaurant_id, group_id)
        changes = data.model_dump(exclude_unset=True)
        min_sel = changes.get("min_select", group.min_select)
        max_sel = changes.get("max_select", group.max_select)
        if max_sel < min_sel:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="max_select must be >= min_select",
            )
        for k, v in changes.items():
            setattr(group, k, v)
        await db.commit()
        return await MenuService.get_modifier_group(db, restaurant_id, group_id)

    @staticmethod
    async def add_modifier_option(
        db: AsyncSession,
        restaurant_id: UUID,
        group_id: UUID,
        data: ModifierOptionCreate,
    ) -> ModifierOption:
        group = await MenuService.get_modifier_group(db, restaurant_id, group_id)
        option = ModifierOption(group_id=group.id, **data.model_dump())
        db.add(option)
        await db.commit()
        await db.refresh(option)
        return option

    # ==========================================
    # MENU ITEMS
    # ==========================================

    @staticmethod
    async def _load_modifier_groups(
        db: AsyncSession, restaurant_id: UUID, group_ids: list[UUID]
    ) -> list[ModifierGroup]:
        if not group_ids:
            return []
        result = await db.execute(
            select(ModifierGroup)
            .options(selectinload(ModifierGroup.options))
            .where(
                ModifierGroup.restaurant_id == restaurant_id,
                ModifierGroup.id.in_(group_ids),
            )
        )
        groups = list(result.scalars().all())
        if len(groups) != len(set(group_ids)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more modifier groups not found in this restaurant",
            )
        return groups

    @staticmethod
    async def _validate_category(
        db: AsyncSession, restaurant_id: UUID, category_id: UUID | None
    ) -> None:
        if category_id is None:
            return
        res = await db.execute(
            select(MenuCategory.id).where(
                MenuCategory.id == category_id,
                MenuCategory.restaurant_id == restaurant_id,
            )
        )
        if res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu category not found in this restaurant",
            )

    @staticmethod
    async def create_item(
        db: AsyncSession, restaurant_id: UUID, data: MenuItemCreate
    ) -> MenuItem:
        await MenuService._validate_category(db, restaurant_id, data.category_id)
        groups = await MenuService._load_modifier_groups(
            db, restaurant_id, data.modifier_group_ids
        )
        payload = data.model_dump(exclude={"modifier_group_ids"})
        payload["station"] = payload["station"].upper()
        item = MenuItem(restaurant_id=restaurant_id, **payload)
        item.modifier_groups = groups
        db.add(item)
        await db.commit()
        return await MenuService.get_item(db, restaurant_id, item.id)

    @staticmethod
    async def list_items(
        db: AsyncSession,
        restaurant_id: UUID,
        category_id: UUID | None = None,
        available_only: bool = False,
        station: str | None = None,
    ) -> list[MenuItem]:
        query = (
            select(MenuItem)
            .options(
                selectinload(MenuItem.modifier_groups).selectinload(
                    ModifierGroup.options
                )
            )
            .where(MenuItem.restaurant_id == restaurant_id)
        )
        if category_id is not None:
            query = query.where(MenuItem.category_id == category_id)
        if available_only:
            query = query.where(MenuItem.is_available.is_(True))
        if station:
            query = query.where(MenuItem.station == station.upper())
        query = query.order_by(MenuItem.name.asc())
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_item(
        db: AsyncSession, restaurant_id: UUID, item_id: UUID
    ) -> MenuItem:
        result = await db.execute(
            select(MenuItem)
            .options(
                selectinload(MenuItem.modifier_groups).selectinload(
                    ModifierGroup.options
                )
            )
            .where(
                MenuItem.id == item_id,
                MenuItem.restaurant_id == restaurant_id,
            )
            .execution_options(populate_existing=True)
        )
        item = result.scalar_one_or_none()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu item not found",
            )
        return item

    @staticmethod
    async def update_item(
        db: AsyncSession,
        restaurant_id: UUID,
        item_id: UUID,
        data: MenuItemUpdate,
    ) -> MenuItem:
        item = await MenuService.get_item(db, restaurant_id, item_id)
        changes = data.model_dump(exclude_unset=True)
        if "category_id" in changes:
            await MenuService._validate_category(
                db, restaurant_id, changes["category_id"]
            )
        if "modifier_group_ids" in changes:
            group_ids = changes.pop("modifier_group_ids") or []
            item.modifier_groups = await MenuService._load_modifier_groups(
                db, restaurant_id, group_ids
            )
        if "station" in changes and changes["station"] is not None:
            changes["station"] = changes["station"].upper()
        for k, v in changes.items():
            setattr(item, k, v)
        await db.commit()
        return await MenuService.get_item(db, restaurant_id, item_id)

    @staticmethod
    async def set_item_availability(
        db: AsyncSession,
        restaurant_id: UUID,
        item_id: UUID,
        is_available: bool,
    ) -> MenuItem:
        item = await MenuService.get_item(db, restaurant_id, item_id)
        item.is_available = is_available
        await db.commit()
        return await MenuService.get_item(db, restaurant_id, item_id)

    @staticmethod
    async def delete_item(
        db: AsyncSession, restaurant_id: UUID, item_id: UUID
    ) -> dict[str, str]:
        item = await MenuService.get_item(db, restaurant_id, item_id)
        await db.delete(item)
        await db.commit()
        return {"message": "Menu item deleted successfully"}
