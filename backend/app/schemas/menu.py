from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MenuCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    display_order: int = Field(default=0, ge=0)
    is_active: bool = True


class MenuCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    display_order: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class MenuCategoryResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    name: str
    description: str | None
    display_order: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ModifierOptionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    price_delta: Decimal = Field(default=Decimal("0.00"))
    is_available: bool = True


class ModifierOptionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    price_delta: Decimal | None = None
    is_available: bool | None = None


class ModifierOptionResponse(BaseModel):
    id: UUID
    group_id: UUID
    name: str
    price_delta: Decimal
    is_available: bool

    model_config = ConfigDict(from_attributes=True)


class ModifierGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    is_required: bool = False
    min_select: int = Field(default=0, ge=0)
    max_select: int = Field(default=1, ge=1)
    options: list[ModifierOptionCreate] = Field(default_factory=list)


class ModifierGroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    is_required: bool | None = None
    min_select: int | None = Field(default=None, ge=0)
    max_select: int | None = Field(default=None, ge=1)


class ModifierGroupResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    name: str
    is_required: bool
    min_select: int
    max_select: int
    created_at: datetime
    options: list[ModifierOptionResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class MenuItemCreate(BaseModel):
    category_id: UUID | None = None
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal = Field(ge=0)
    is_available: bool = True
    is_vegetarian: bool = False
    is_vegan: bool = False
    is_gluten_free: bool = False
    allergens: list[str] = Field(default_factory=list)
    prep_time_minutes: int = Field(default=15, ge=0, le=240)
    station: str = Field(default="MAIN", min_length=1, max_length=50)
    image_url: str | None = Field(default=None, max_length=500)
    modifier_group_ids: list[UUID] = Field(default_factory=list)


class MenuItemUpdate(BaseModel):
    category_id: UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal | None = Field(default=None, ge=0)
    is_available: bool | None = None
    is_vegetarian: bool | None = None
    is_vegan: bool | None = None
    is_gluten_free: bool | None = None
    allergens: list[str] | None = None
    prep_time_minutes: int | None = Field(default=None, ge=0, le=240)
    station: str | None = Field(default=None, min_length=1, max_length=50)
    image_url: str | None = Field(default=None, max_length=500)
    modifier_group_ids: list[UUID] | None = None


class MenuItemAvailabilityUpdate(BaseModel):
    is_available: bool


class MenuItemResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    category_id: UUID | None
    name: str
    description: str | None
    price: Decimal
    is_available: bool
    is_vegetarian: bool
    is_vegan: bool
    is_gluten_free: bool
    allergens: list[str]
    prep_time_minutes: int
    station: str
    image_url: str | None
    created_at: datetime
    updated_at: datetime
    modifier_groups: list[ModifierGroupResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
