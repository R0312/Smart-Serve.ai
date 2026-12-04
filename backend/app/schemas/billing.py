from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


PaymentMethod = Literal["CASH", "CARD", "UPI", "WALLET", "OTHER"]


class BillQuoteRequest(BaseModel):
    discount_amount: Decimal | None = Field(default=None, ge=0)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
    tax_rate: Decimal | None = Field(default=None, ge=0, le=1)
    service_charge: Decimal | None = Field(default=None, ge=0)


class BillQuoteResponse(BaseModel):
    order_id: UUID
    order_number: str
    subtotal: Decimal
    discount_amount: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    service_charge: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    payment_status: str


class PaymentCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    tip_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    method: PaymentMethod
    reference_number: str | None = Field(default=None, max_length=120)
    release_table_status: Literal["AVAILABLE", "CLEANING"] = "AVAILABLE"


class PaymentResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    order_id: UUID
    amount: Decimal
    tip_amount: Decimal
    method: str
    status: str
    reference_number: str | None
    processed_by_user_id: UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaymentResultResponse(BaseModel):
    payment: PaymentResponse
    order_id: UUID
    payment_status: str
    order_status: str
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal


class InvoiceResponse(BaseModel):
    id: UUID
    restaurant_id: UUID
    order_id: UUID
    invoice_number: str
    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    service_charge: Decimal
    tip_total: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    line_items_snapshot: list[dict]
    issued_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BillingSummaryResponse(BaseModel):
    total_orders: int
    paid_orders: int
    gross_revenue: Decimal
    total_tax: Decimal
    total_discounts: Decimal
    total_tips: Decimal
    average_ticket: Decimal
    payments_by_method: dict[str, Decimal]
