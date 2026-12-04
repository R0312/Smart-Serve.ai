from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.table import Reservation, RestaurantTable
from app.schemas.table import (
    ReservationCreate,
    ReservationUpdate,
    TableCreate,
    TableUpdate,
)


class TableService:
    """Service layer for restaurant tables, floor plan, and reservations."""

    # ==========================================
    # TABLES & FLOOR PLAN
    # ==========================================

    @staticmethod
    async def create_table(
        db: AsyncSession, restaurant_id: UUID, data: TableCreate
    ) -> RestaurantTable:
        table = RestaurantTable(restaurant_id=restaurant_id, **data.model_dump())
        db.add(table)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Table number already exists in this restaurant",
            )
        await db.refresh(table)
        return table

    @staticmethod
    async def list_tables(
        db: AsyncSession,
        restaurant_id: UUID,
        section: str | None = None,
        status_filter: str | None = None,
    ) -> list[RestaurantTable]:
        query = select(RestaurantTable).where(
            RestaurantTable.restaurant_id == restaurant_id
        )
        if section:
            query = query.where(RestaurantTable.section == section)
        if status_filter:
            query = query.where(RestaurantTable.status == status_filter.upper())
        query = query.order_by(
            RestaurantTable.section.asc(), RestaurantTable.table_number.asc()
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_floor_plan(db: AsyncSession, restaurant_id: UUID) -> dict:
        tables = await TableService.list_tables(db, restaurant_id)
        active_tables = [t for t in tables if t.is_active]
        return {
            "total_tables": len(active_tables),
            "total_capacity": sum(t.capacity for t in active_tables),
            "available_count": sum(1 for t in active_tables if t.status == "AVAILABLE"),
            "occupied_count": sum(1 for t in active_tables if t.status == "OCCUPIED"),
            "reserved_count": sum(1 for t in active_tables if t.status == "RESERVED"),
            "cleaning_count": sum(1 for t in active_tables if t.status == "CLEANING"),
            "tables": tables,
        }

    @staticmethod
    async def get_table(
        db: AsyncSession, restaurant_id: UUID, table_id: UUID
    ) -> RestaurantTable:
        result = await db.execute(
            select(RestaurantTable).where(
                RestaurantTable.id == table_id,
                RestaurantTable.restaurant_id == restaurant_id,
            )
        )
        table = result.scalar_one_or_none()
        if not table:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Table not found",
            )
        return table

    @staticmethod
    async def update_table(
        db: AsyncSession,
        restaurant_id: UUID,
        table_id: UUID,
        data: TableUpdate,
    ) -> RestaurantTable:
        table = await TableService.get_table(db, restaurant_id, table_id)
        for k, v in data.model_dump(exclude_unset=True).items():
            setattr(table, k, v)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Table number already exists in this restaurant",
            )
        await db.refresh(table)
        return table

    @staticmethod
    async def delete_table(
        db: AsyncSession, restaurant_id: UUID, table_id: UUID
    ) -> dict[str, str]:
        table = await TableService.get_table(db, restaurant_id, table_id)
        await db.delete(table)
        await db.commit()
        return {"message": "Table deleted successfully"}

    # ==========================================
    # RESERVATIONS
    # ==========================================

    @staticmethod
    async def create_reservation(
        db: AsyncSession, restaurant_id: UUID, data: ReservationCreate
    ) -> Reservation:
        if data.table_id is not None:
            table = await TableService.get_table(db, restaurant_id, data.table_id)
            if table.capacity < data.party_size:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned table capacity is smaller than party size",
                )

        payload = data.model_dump()
        if payload.get("customer_email") is not None:
            payload["customer_email"] = str(payload["customer_email"])

        reservation = Reservation(restaurant_id=restaurant_id, **payload)
        db.add(reservation)
        await db.commit()
        await db.refresh(reservation)
        return reservation

    @staticmethod
    async def list_reservations(
        db: AsyncSession,
        restaurant_id: UUID,
        status_filter: str | None = None,
    ) -> list[Reservation]:
        query = select(Reservation).where(
            Reservation.restaurant_id == restaurant_id
        )
        if status_filter:
            query = query.where(Reservation.status == status_filter.upper())
        query = query.order_by(Reservation.reserved_at.asc())
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_reservation(
        db: AsyncSession, restaurant_id: UUID, reservation_id: UUID
    ) -> Reservation:
        result = await db.execute(
            select(Reservation).where(
                Reservation.id == reservation_id,
                Reservation.restaurant_id == restaurant_id,
            )
        )
        reservation = result.scalar_one_or_none()
        if not reservation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reservation not found",
            )
        return reservation

    @staticmethod
    async def update_reservation(
        db: AsyncSession,
        restaurant_id: UUID,
        reservation_id: UUID,
        data: ReservationUpdate,
    ) -> Reservation:
        reservation = await TableService.get_reservation(
            db, restaurant_id, reservation_id
        )
        changes = data.model_dump(exclude_unset=True)
        if "table_id" in changes and changes["table_id"] is not None:
            table = await TableService.get_table(
                db, restaurant_id, changes["table_id"]
            )
            party_size = changes.get("party_size", reservation.party_size)
            if table.capacity < party_size:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned table capacity is smaller than party size",
                )
        if "customer_email" in changes and changes["customer_email"] is not None:
            changes["customer_email"] = str(changes["customer_email"])
        for k, v in changes.items():
            setattr(reservation, k, v)
        await db.commit()
        await db.refresh(reservation)
        return reservation

    @staticmethod
    async def seat_reservation(
        db: AsyncSession,
        restaurant_id: UUID,
        reservation_id: UUID,
        table_id: UUID | None = None,
    ) -> Reservation:
        reservation = await TableService.get_reservation(
            db, restaurant_id, reservation_id
        )
        if reservation.status in {"CANCELLED", "NO_SHOW", "COMPLETED"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot seat a reservation with status {reservation.status}",
            )

        target_table_id = table_id or reservation.table_id
        if target_table_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A table_id is required to seat the reservation",
            )

        table = await TableService.get_table(db, restaurant_id, target_table_id)
        if table.capacity < reservation.party_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned table capacity is smaller than party size",
            )
        if table.status == "OCCUPIED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Selected table is currently occupied",
            )

        reservation.table_id = table.id
        reservation.status = "SEATED"
        table.status = "OCCUPIED"
        await db.commit()
        await db.refresh(reservation)
        return reservation
