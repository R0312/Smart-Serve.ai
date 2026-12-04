
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas.restaurant import (
    RestaurantCreate,
    RestaurantUpdate,
    RestaurantResponse,
)
from app.services.restaurant_service import RestaurantService


router = APIRouter(
    prefix="/api/v1/restaurants",
    tags=["Restaurants"]
)


@router.post(
    "/",
    response_model=RestaurantResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_restaurant(
    restaurant_data: RestaurantCreate,
    db: AsyncSession = Depends(get_db)
):
    return await RestaurantService.create_restaurant(
        db,
        restaurant_data
    )


@router.get(
    "/",
    response_model=list[RestaurantResponse]
)
async def get_all_restaurants(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    return await RestaurantService.get_all_restaurants(
        db,
        skip,
        limit
    )


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantResponse
)
async def get_restaurant(
    restaurant_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    return await RestaurantService.get_restaurant(
        db,
        restaurant_id
    )


@router.put(
    "/{restaurant_id}",
    response_model=RestaurantResponse
)
async def update_restaurant(
    restaurant_id: UUID,
    update_data: RestaurantUpdate,
    db: AsyncSession = Depends(get_db)
):
    return await RestaurantService.update_restaurant(
        db,
        restaurant_id,
        update_data
    )


@router.delete("/{restaurant_id}")
async def delete_restaurant(
    restaurant_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    return await RestaurantService.delete_restaurant(
        db,
        restaurant_id
    )
