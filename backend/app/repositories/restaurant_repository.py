
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.restaurant import Restaurant


class RestaurantRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        restaurant_data: dict
    ) -> Restaurant:
        restaurant = Restaurant(**restaurant_data)

        db.add(restaurant)
        await db.commit()
        await db.refresh(restaurant)

        return restaurant

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        restaurant_id: UUID
    ) -> Restaurant | None:
        result = await db.execute(
            select(Restaurant).where(
                Restaurant.id == restaurant_id
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 20
    ) -> list[Restaurant]:
        result = await db.execute(
            select(Restaurant)
            .offset(skip)
            .limit(limit)
            .order_by(Restaurant.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def update(
        db: AsyncSession,
        restaurant: Restaurant,
        update_data: dict
    ) -> Restaurant:
        for key, value in update_data.items():
            setattr(restaurant, key, value)

        await db.commit()
        await db.refresh(restaurant)

        return restaurant

    @staticmethod
    async def delete(
        db: AsyncSession,
        restaurant: Restaurant
    ) -> None:
        await db.delete(restaurant)
        await db.commit()

    @staticmethod
    async def get_by_email(
        db: AsyncSession,
        email: str
    ) -> Restaurant | None:
        result = await db.execute(
            select(Restaurant).where(
                Restaurant.email == email
            )
        )
        return result.scalar_one_or_none()
