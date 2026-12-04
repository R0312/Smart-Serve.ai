from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.order import OrderResponse


class ChatTurn(BaseModel):
    role: Literal["user", "model"]
    content: str = Field(min_length=1, max_length=2000)


class WaiterChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    table_id: UUID | None = None
    order_id: UUID | None = None
    conversation_history: list[ChatTurn] = Field(default_factory=list)
    auto_apply_to_order: bool = False


class AISuggestedItem(BaseModel):
    menu_item_id: UUID
    name: str
    quantity: int = 1
    modifier_option_ids: list[UUID] = Field(default_factory=list)
    notes: str | None = None
    reason: str | None = None


class WaiterChatResponse(BaseModel):
    reply: str
    intent: str
    suggested_items: list[AISuggestedItem] = Field(default_factory=list)
    applied_order_id: UUID | None = None
    applied_order: OrderResponse | None = None


class UpsellRequest(BaseModel):
    order_id: UUID | None = None
    menu_item_ids: list[UUID] = Field(default_factory=list)
    max_suggestions: int = Field(default=3, ge=1, le=5)


class UpsellItemRecommendation(BaseModel):
    menu_item_id: UUID
    name: str
    price: Decimal
    pitch: str
    reason: str


class UpsellResponse(BaseModel):
    recommendations: list[UpsellItemRecommendation]


class AIInsightsResponse(BaseModel):
    executive_summary: str
    top_opportunities: list[str]
    inventory_actions: list[str]
    kitchen_bottlenecks: list[str]
    metrics_snapshot: dict[str, Any]


class ProfitPlanRequest(BaseModel):
    objective: str = Field(default="Increase profit next month", min_length=5, max_length=500)


class ProfitPlanResponse(BaseModel):
    objective: str
    executive_summary: str
    baseline: dict[str, Any]
    sales_analysis: list[str]
    inventory_analysis: list[str]
    marketing_recommendations: list[str]
    kitchen_recommendations: list[str]
    actions_requiring_approval: list[str]
    assumptions: list[str]


class KitchenTriageRecommendation(BaseModel):
    ticket_id: UUID
    ticket_number: str
    station: str
    priority_rank: int
    action: str
    reason: str


class KitchenTriageResponse(BaseModel):
    summary: str
    batching_tips: list[str]
    prioritized_tickets: list[KitchenTriageRecommendation]
