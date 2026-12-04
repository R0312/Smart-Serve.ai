from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


TableStatus = Literal["AVAILABLE", "OCCUPIED", "RESERVED", "CLEANING"]
ReservationStatus = Literal[
    "PENDING", "CONFIRMED", "SEATED", "COMPLETED", "CANCELLED", "NO_SHOW"
]


class TableCreate(BaseModel):
    table_number: str = Field(min_length=1, max_length=30)
    section: str = Field(default="MAIN", min_length=1, max_length=60)
    capacity: int = Field(default=4, ge=1, le=50)
    status: TableStatus = "AVAILABLE"
    is_active: bool = True


class TableUpdate(BaseModel):
    table_number: str | None = Field(default=None, min_length=1, max_length=30)
    section: str | None = Field(default=None, min_length=1, max_length=60)
    capacity: int | None = Field(default=None, ge=1, le=50)
    status: TableStatus | None = None
    is_active: bool | None = None


class TableStatusUpdate(BaseModel):
    status: TableStatus


class TableResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    table_number: str
    section: str
    capacity: int
    status: str
    qr_code_token: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FloorPlanSummary(BaseModel):
    total_tables: int
    total_capacity: int
    available_count: int
    occupied_count: int
    reserved_count: int
    cleaning_count: int
    tables: list[TableResponse]


class ReservationCreate(BaseModel):
    table_id: UUID | None = None
    customer_name: str = Field(min_length=1, max_length=150)
    customer_phone: str = Field(min_length=5, max_length=30)
    customer_email: EmailStr | None = None
    party_size: int = Field(ge=1, le=50)
    reserved_at: datetime
    notes: str | None = Field(default=None, max_length=500)


class ReservationUpdate(BaseModel):
    table_id: UUID | None = None
    customer_name: str | None = Field(default=None, min_length=1, max_length=150)
    customer_phone: str | None = Field(default=None, min_length=5, max_length=30)
    customer_email: EmailStr | None = None
    party_size: int | None = Field(default=None, ge=1, le=50)
    reserved_at: datetime | None = None
    status: ReservationStatus | None = None
    notes: str | None = Field(default=None, max_length=500)


class ReservationSeatRequest(BaseModel):
    table_id: UUID | None = None


class ReservationResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    table_id: UUID | None
    customer_name: str
    customer_phone: str
    customer_email: EmailStr | None
    party_size: int
    reserved_at: datetime
    status: str
    notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
