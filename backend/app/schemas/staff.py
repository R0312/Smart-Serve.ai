from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


StaffRole = Literal["OWNER", "MANAGER", "STAFF", "KITCHEN"]


class StaffCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: StaffRole = "STAFF"


class StaffUpdateRequest(BaseModel):
    role: StaffRole | None = None
    is_active: bool | None = None
    name: str | None = Field(default=None, min_length=2, max_length=150)


class StaffMemberResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    restaurant_id: UUID
    name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
