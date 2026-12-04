
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.restaurant import RestaurantCreate, RestaurantUpdate


class RestaurantService:

    @staticmethod
    async def create_restaurant(
        db: AsyncSession,
        restaurant_data: RestaurantCreate
    ):
        # Check whether email already exists
        existing = await RestaurantRepository.get_by_email(
            db,
            restaurant_data.email
        )

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Restaurant with this email already exists"
            )

        return await RestaurantRepository.create(
            db,
            restaurant_data.model_dump()
        )

    @staticmethod
    async def get_restaurant(
        db: AsyncSession,
        restaurant_id: UUID
    ):
        restaurant = await RestaurantRepository.get_by_id(
            db,
            restaurant_id
        )

        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Restaurant not found"
            )

        return restaurant

    @staticmethod
    async def get_all_restaurants(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 20
    ):
        return await RestaurantRepository.get_all(
            db,
            skip,
            limit
        )

    @staticmethod
    async def update_restaurant(
        db: AsyncSession,
        restaurant_id: UUID,
        update_data: RestaurantUpdate
    ):
        restaurant = await RestaurantService.get_restaurant(
            db,
            restaurant_id
        )

        changes = update_data.model_dump(exclude_unset=True)

        if "email" in changes:
            existing = await RestaurantRepository.get_by_email(
                db,
                changes["email"]
            )

            if existing and existing.id != restaurant_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email is already used by another restaurant"
                )

        return await RestaurantRepository.update(
            db,
            restaurant,
            changes
        )

    @staticmethod
    async def delete_restaurant(
        db: AsyncSession,
        restaurant_id: UUID
    ):
        restaurant = await RestaurantService.get_restaurant(
            db,
            restaurant_id
        )

        await RestaurantRepository.delete(db, restaurant)

        return {"message": "Restaurant deleted successfully"}
