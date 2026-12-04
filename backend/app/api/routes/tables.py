from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.table import (
    FloorPlanSummary,
    ReservationCreate,
    ReservationResponse,
    ReservationSeatRequest,
    ReservationUpdate,
    TableCreate,
    TableResponse,
    TableStatusUpdate,
    TableUpdate,
)
from app.services.table_service import TableService


router = APIRouter(
    prefix="/api/v1",
    tags=["Tables & Reservations"],
)


# ==========================================
# TABLES & FLOOR PLAN
# ==========================================


@router.post(
    "/tables",
    response_model=TableResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_table(
    data: TableCreate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.create_table(db, membership.restaurant_id, data)


@router.get("/tables", response_model=list[TableResponse])
async def list_tables(
    section: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.list_tables(
        db, membership.restaurant_id, section=section, status_filter=status_filter
    )


@router.get("/tables/floor-plan", response_model=FloorPlanSummary)
async def get_floor_plan(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.get_floor_plan(db, membership.restaurant_id)


@router.patch("/tables/{table_id}", response_model=TableResponse)
async def update_table(
    table_id: UUID,
    data: TableUpdate,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.update_table(
        db, membership.restaurant_id, table_id, data
    )


@router.patch("/tables/{table_id}/status", response_model=TableResponse)
async def update_table_status(
    table_id: UUID,
    data: TableStatusUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.update_table(
        db,
        membership.restaurant_id,
        table_id,
        TableUpdate(status=data.status),
    )


@router.delete("/tables/{table_id}")
async def delete_table(
    table_id: UUID,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.delete_table(db, membership.restaurant_id, table_id)


# ==========================================
# RESERVATIONS
# ==========================================


@router.post(
    "/reservations",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_reservation(
    data: ReservationCreate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.create_reservation(
        db, membership.restaurant_id, data
    )


@router.get("/reservations", response_model=list[ReservationResponse])
async def list_reservations(
    status_filter: str | None = Query(default=None, alias="status"),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.list_reservations(
        db, membership.restaurant_id, status_filter=status_filter
    )


@router.patch("/reservations/{reservation_id}", response_model=ReservationResponse)
async def update_reservation(
    reservation_id: UUID,
    data: ReservationUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.update_reservation(
        db, membership.restaurant_id, reservation_id, data
    )


@router.post("/reservations/{reservation_id}/seat", response_model=ReservationResponse)
async def seat_reservation(
    reservation_id: UUID,
    data: ReservationSeatRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await TableService.seat_reservation(
        db, membership.restaurant_id, reservation_id, table_id=data.table_id
    )
