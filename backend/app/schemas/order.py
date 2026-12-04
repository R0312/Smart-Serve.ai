from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


OrderType = Literal["DINE_IN", "TAKEAWAY", "DELIVERY"]
OrderStatus = Literal[
    "DRAFT", "CONFIRMED", "PREPARING", "READY", "SERVED", "COMPLETED", "CANCELLED"
]
KOTStatus = Literal["QUEUED", "PREPARING", "READY", "BUMPED"]


class OrderItemInput(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(default=1, ge=1, le=100)
    modifier_option_ids: list[UUID] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=300)


class OrderItemQuantityUpdate(BaseModel):
    quantity: int = Field(ge=1, le=100)
    notes: str | None = Field(default=None, max_length=300)


class OrderCreate(BaseModel):
    table_id: UUID | None = None
    order_type: OrderType = "DINE_IN"
    customer_name: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=500)
    tax_rate: Decimal = Field(default=Decimal("0.0500"), ge=0, le=1)
    service_charge: Decimal = Field(default=Decimal("0.00"), ge=0)
    items: list[OrderItemInput] = Field(default_factory=list)
    auto_confirm: bool = False


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderItemResponse(BaseModel):
    id: UUID
    order_id: UUID
    menu_item_id: UUID | None
    item_name_snapshot: str
    station: str
    unit_price: Decimal
    quantity: int
    modifiers_snapshot: list[dict]
    modifiers_total: Decimal
    line_total: Decimal
    notes: str | None
    kot_status: str
    kot_ticket_id: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KitchenTicketResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    order_id: UUID
    ticket_number: str
    station: str
    status: str
    priority: int
    notes: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class KDSStatusUpdate(BaseModel):
    status: KOTStatus


class KDSMetricsResponse(BaseModel):
    queued_count: int
    preparing_count: int
    ready_count: int
    avg_prep_minutes: float | None
    by_station: dict[str, int]


class OrderResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    table_id: UUID | None
    created_by_user_id: UUID | None
    order_number: str
    order_type: str
    status: str
    customer_name: str | None
    notes: str | None
    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    service_charge: Decimal
    total_amount: Decimal
    payment_status: str
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse] = Field(default_factory=list)
    kitchen_tickets: list[KitchenTicketResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
