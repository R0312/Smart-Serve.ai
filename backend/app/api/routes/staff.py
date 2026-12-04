from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.staff import (
    StaffCreateRequest,
    StaffMemberResponse,
    StaffUpdateRequest,
)
from app.services.staff_service import StaffService


router = APIRouter(
    prefix="/api/v1/staff",
    tags=["Staff Management"],
)


@router.get("/", response_model=list[StaffMemberResponse])
async def list_staff(
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await StaffService.list_staff(db, membership.restaurant_id)


@router.post(
    "/",
    response_model=StaffMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_staff(
    data: StaffCreateRequest,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await StaffService.add_staff(db, membership, data)


@router.patch("/{membership_id}", response_model=StaffMemberResponse)
async def update_staff(
    membership_id: UUID,
    data: StaffUpdateRequest,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await StaffService.update_staff(db, membership, membership_id, data)


@router.delete("/{membership_id}")
async def remove_staff(
    membership_id: UUID,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await StaffService.remove_staff(db, membership, membership_id)
