from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_role
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.schemas.ai import (
    AIInsightsResponse,
    KitchenTriageResponse,
    ProfitPlanRequest,
    ProfitPlanResponse,
    UpsellRequest,
    UpsellResponse,
    WaiterChatRequest,
    WaiterChatResponse,
)
from app.services.ai_service import AIService


router = APIRouter(
    prefix="/api/v1/ai",
    tags=["Agentic AI (Gemini)"],
)


@router.post("/waiter/chat", response_model=WaiterChatResponse)
async def ai_waiter_chat(
    data: WaiterChatRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await AIService.waiter_chat(
        db, membership.restaurant_id, membership.user_id, data
    )


@router.post("/upsell", response_model=UpsellResponse)
async def ai_upsell_recommendations(
    data: UpsellRequest,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await AIService.suggest_upsells(db, membership.restaurant_id, data)


@router.get("/insights", response_model=AIInsightsResponse)
async def ai_operational_insights(
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await AIService.generate_insights(db, membership.restaurant_id)


@router.post("/profit-plan", response_model=ProfitPlanResponse)
async def ai_profit_improvement_plan(
    data: ProfitPlanRequest,
    membership: RestaurantMembership = Depends(require_role("OWNER", "MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    return await AIService.generate_profit_plan(
        db, membership.restaurant_id, data.objective
    )


@router.post("/kitchen-triage", response_model=KitchenTriageResponse)
async def ai_kitchen_triage(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await AIService.kitchen_triage(db, membership.restaurant_id)
