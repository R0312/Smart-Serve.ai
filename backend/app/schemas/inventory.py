from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InventoryItemCreate(BaseModel):
    menu_item_id: UUID | None = None
    name: str = Field(min_length=1, max_length=150)
    sku: str | None = Field(default=None, max_length=80)
    unit: str = Field(default="pcs", min_length=1, max_length=30)
    quantity_on_hand: Decimal = Field(default=Decimal("0"), ge=0)
    reorder_threshold: Decimal = Field(default=Decimal("5"), ge=0)
    units_per_order: Decimal = Field(default=Decimal("1"), gt=0)
    cost_per_unit: Decimal = Field(default=Decimal("0.00"), ge=0)


class InventoryItemUpdate(BaseModel):
    menu_item_id: UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    sku: str | None = Field(default=None, max_length=80)
    unit: str | None = Field(default=None, min_length=1, max_length=30)
    reorder_threshold: Decimal | None = Field(default=None, ge=0)
    units_per_order: Decimal | None = Field(default=None, gt=0)
    cost_per_unit: Decimal | None = Field(default=None, ge=0)


class InventoryAdjustRequest(BaseModel):
    delta: Decimal
    reason: str | None = Field(default=None, max_length=255)


class InventoryItemResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    menu_item_id: UUID | None
    name: str
    sku: str | None
    unit: str
    quantity_on_hand: Decimal
    reorder_threshold: Decimal
    units_per_order: Decimal
    cost_per_unit: Decimal
    is_low_stock: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
