import json
import logging
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.inventory import InventoryItem
from app.models.menu import MenuCategory, MenuItem, ModifierGroup
from app.models.order import KitchenTicket, Order, OrderItem
from app.schemas.ai import (
    AIInsightsResponse,
    AISuggestedItem,
    KitchenTriageRecommendation,
    KitchenTriageResponse,
    ProfitPlanResponse,
    UpsellItemRecommendation,
    UpsellRequest,
    UpsellResponse,
    WaiterChatRequest,
    WaiterChatResponse,
)
from app.schemas.order import OrderCreate, OrderItemInput
from app.services.billing_service import BillingService
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.table_service import TableService


logger = logging.getLogger(__name__)


class GeminiClient:
    """Thin async client for Google Gemini generateContent REST API with JSON output."""

    @staticmethod
    async def generate_json(
        system_instruction: str,
        contents: list[dict[str, Any]],
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        if not settings.GEMINI_API_KEY:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GEMINI_API_KEY is not configured. Set it in .env to use AI features.",
            )

        url = (
            f"{settings.GEMINI_API_BASE_URL.rstrip('/')}/models/"
            f"{settings.GEMINI_MODEL}:generateContent"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": settings.GEMINI_API_KEY,
        }

        try:
            async with httpx.AsyncClient(
                timeout=settings.GEMINI_TIMEOUT_SECONDS
            ) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            logger.exception("Gemini HTTP transport failure")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to reach Gemini API: {exc}",
            ) from exc

        if response.status_code >= 400:
            logger.error(
                "Gemini API error %s: %s", response.status_code, response.text[:500]
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Gemini API returned error status {response.status_code}",
            )

        data = response.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object from Gemini")
            return parsed
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.exception("Unexpected Gemini response format: %s", data)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Gemini returned an unexpected response format",
            ) from exc


class AIService:
    """Agentic AI workflows powered by Gemini and live restaurant POS data."""

    @staticmethod
    async def generate_profit_plan(
        db: AsyncSession, restaurant_id: UUID, objective: str
    ) -> ProfitPlanResponse:
        """Coordinate focused restaurant analysts, then synthesize an approval-ready plan."""
        billing = await BillingService.get_billing_summary(db, restaurant_id)
        kds = await OrderService.get_kds_metrics(db, restaurant_id)
        stock = await db.execute(
            select(InventoryItem).where(InventoryItem.restaurant_id == restaurant_id)
        )
        inventory = list(stock.scalars().all())
        sales_res = await db.execute(
            select(OrderItem.item_name_snapshot, func.sum(OrderItem.quantity).label("qty"),
                   func.sum(OrderItem.line_total).label("revenue"))
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.restaurant_id == restaurant_id, Order.status != "CANCELLED",
                   OrderItem.kot_status != "CANCELLED")
            .group_by(OrderItem.item_name_snapshot).order_by(desc("qty")).limit(30)
        )
        sales = [{"name": row.item_name_snapshot, "quantity_sold": int(row.qty),
                  "revenue": str(row.revenue)} for row in sales_res.all()]
        menu_res = await db.execute(
            select(MenuItem).where(MenuItem.restaurant_id == restaurant_id,
                                   MenuItem.is_available.is_(True))
        )
        menu = [{"name": item.name, "price": str(item.price),
                 "prep_time_minutes": item.prep_time_minutes, "station": item.station}
                for item in menu_res.scalars().all()]
        baseline = {
            "period": "all available POS history (no date filter)",
            "gross_revenue": str(billing.gross_revenue),
            "paid_orders": billing.paid_orders,
            "average_ticket": str(billing.average_ticket),
            "discounts": str(billing.total_discounts),
            "sales_by_item": sales,
            "menu": menu,
            "inventory": [{"name": i.name, "on_hand": str(i.quantity_on_hand),
                           "reorder_threshold": str(i.reorder_threshold),
                           "unit": i.unit, "cost_per_unit": str(i.cost_per_unit),
                           "linked_menu_item_id": str(i.menu_item_id) if i.menu_item_id else None}
                          for i in inventory],
            "kitchen": kds.model_dump(),
        }

        async def specialist(name: str, task: str, keys: str) -> dict[str, Any]:
            return await GeminiClient.generate_json(
                system_instruction=(
                    f"You are the {name} specialist in a restaurant profit improvement team. "
                    f"Use only the supplied evidence, avoid claiming unobserved facts, and focus on {task}. "
                    f"Return JSON with {keys}. Give concise actionable strings and label uncertainty."
                ),
                contents=[{"role": "user", "parts": [{"text": json.dumps({"objective": objective, "data": baseline})}]}],
                temperature=0.2,
            )

        sales_agent, inventory_agent, marketing_agent, kitchen_agent = await asyncio.gather(
            specialist("sales and menu analytics", "sales trends and likely low-margin items", "'findings' (list[str])"),
            specialist("inventory", "waste proxies, excess stock, and purchasing opportunities", "'findings' (list[str])"),
            specialist("marketing", "profitable promotions and customer-targeted campaigns grounded in available data", "'findings' (list[str])"),
            specialist("kitchen operations", "delays, throughput, and waste reduction", "'findings' (list[str])"),
        )
        findings = {
            "sales_analysis": sales_agent.get("findings", []),
            "inventory_analysis": inventory_agent.get("findings", []),
            "marketing_recommendations": marketing_agent.get("findings", []),
            "kitchen_recommendations": kitchen_agent.get("findings", []),
        }
        manager = await GeminiClient.generate_json(
            system_instruction=(
                "You are the restaurant manager. Synthesize the objective, POS baseline, and four specialist "
                "reports into an achievable next-month profit plan. Do not invent numeric forecasts or customer "
                "segments. List consequential actions for owner approval; recommendations are not executed. "
                "Return JSON keys: executive_summary (string), actions_requiring_approval (list of strings), "
                "assumptions (list of strings)."
            ),
            contents=[{"role": "user", "parts": [{"text": json.dumps({"objective": objective, "baseline": baseline, "specialists": findings})}]}],
            temperature=0.2,
        )
        def string_list(value: Any) -> list[str]:
            return [str(x) for x in value] if isinstance(value, list) else []

        assumptions = string_list(manager.get("assumptions"))
        assumptions.extend([
            "Historical baseline includes all POS history because this project has no date-range sales comparison yet.",
            "Recipe-level ingredient costs and recorded waste are unavailable, so true item margins and waste cannot be calculated.",
            "Customer profiles and campaign response data are unavailable; targeted marketing suggestions are hypotheses.",
        ])
        return ProfitPlanResponse(
            objective=objective,
            executive_summary=str(manager.get("executive_summary") or "Plan synthesized from current restaurant data."),
            baseline=baseline,
            sales_analysis=string_list(findings["sales_analysis"]),
            inventory_analysis=string_list(findings["inventory_analysis"]),
            marketing_recommendations=string_list(findings["marketing_recommendations"]),
            kitchen_recommendations=string_list(findings["kitchen_recommendations"]),
            actions_requiring_approval=string_list(manager.get("actions_requiring_approval")),
            assumptions=assumptions,
        )

    @staticmethod
    async def _load_menu_context(
        db: AsyncSession, restaurant_id: UUID
    ) -> tuple[list[dict[str, Any]], dict[UUID, MenuItem]]:
        cat_res = await db.execute(
            select(MenuCategory).where(MenuCategory.restaurant_id == restaurant_id)
        )
        categories = {c.id: c.name for c in cat_res.scalars().all()}

        item_res = await db.execute(
            select(MenuItem)
            .options(
                selectinload(MenuItem.modifier_groups).selectinload(
                    ModifierGroup.options
                )
            )
            .where(
                MenuItem.restaurant_id == restaurant_id,
                MenuItem.is_available.is_(True),
            )
            .order_by(MenuItem.name.asc())
        )
        items = list(item_res.scalars().all())
        item_map = {i.id: i for i in items}

        menu_context = []
        for item in items:
            menu_context.append(
                {
                    "id": str(item.id),
                    "name": item.name,
                    "category": categories.get(item.category_id, "Uncategorized"),
                    "price": str(item.price),
                    "description": item.description,
                    "is_vegetarian": item.is_vegetarian,
                    "is_vegan": item.is_vegan,
                    "is_gluten_free": item.is_gluten_free,
                    "allergens": item.allergens,
                    "prep_time_minutes": item.prep_time_minutes,
                    "station": item.station,
                    "modifier_groups": [
                        {
                            "name": g.name,
                            "is_required": g.is_required,
                            "min_select": g.min_select,
                            "max_select": g.max_select,
                            "options": [
                                {
                                    "id": str(o.id),
                                    "name": o.name,
                                    "price_delta": str(o.price_delta),
                                }
                                for o in g.options
                                if o.is_available
                            ],
                        }
                        for g in item.modifier_groups
                    ],
                }
            )
        return menu_context, item_map

    @staticmethod
    async def waiter_chat(
        db: AsyncSession,
        restaurant_id: UUID,
        user_id: UUID | None,
        data: WaiterChatRequest,
    ) -> WaiterChatResponse:
        menu_context, item_map = await AIService._load_menu_context(
            db, restaurant_id
        )

        current_order_ctx: dict[str, Any] | None = None
        if data.order_id is not None:
            order = await OrderService.get_order(db, restaurant_id, data.order_id)
            current_order_ctx = {
                "order_id": str(order.id),
                "order_number": order.order_number,
                "status": order.status,
                "items": [
                    {
                        "name": i.item_name_snapshot,
                        "quantity": i.quantity,
                        "line_total": str(i.line_total),
                    }
                    for i in order.items
                ],
            }

        system_instruction = (
            "You are SmartServe AI, an expert restaurant POS waiter and ordering agent. "
            "Use ONLY items from the provided available menu JSON. Never invent menu_item_id values. "
            "Return valid JSON with keys: "
            "'reply' (string), "
            "'intent' (one of: 'ORDER', 'RECOMMENDATION', 'DIETARY_INFO', 'GENERAL'), "
            "'items' (array of objects with 'menu_item_id' UUID string, 'quantity' int >= 1, "
            "'modifier_option_ids' array of UUID strings, 'notes' string or null, 'reason' string or null)."
        )

        contents: list[dict[str, Any]] = []
        for turn in data.conversation_history:
            contents.append({"role": turn.role, "parts": [{"text": turn.content}]})

        prompt_payload = {
            "customer_or_staff_message": data.message,
            "current_order": current_order_ctx,
            "available_menu": menu_context,
        }
        contents.append(
            {"role": "user", "parts": [{"text": json.dumps(prompt_payload)}]}
        )

        ai_result = await GeminiClient.generate_json(
            system_instruction=system_instruction,
            contents=contents,
            temperature=0.2,
        )

        suggested_items: list[AISuggestedItem] = []
        valid_order_inputs: list[OrderItemInput] = []
        for raw_item in ai_result.get("items", []) or []:
            try:
                mid = UUID(str(raw_item.get("menu_item_id")))
            except (ValueError, TypeError):
                continue
            menu_item = item_map.get(mid)
            if not menu_item:
                continue

            qty = max(1, int(raw_item.get("quantity") or 1))
            mod_ids: list[UUID] = []
            allowed_mod_ids = {
                o.id for g in menu_item.modifier_groups for o in g.options if o.is_available
            }
            for raw_mod in raw_item.get("modifier_option_ids") or []:
                try:
                    mod_uuid = UUID(str(raw_mod))
                    if mod_uuid in allowed_mod_ids:
                        mod_ids.append(mod_uuid)
                except (ValueError, TypeError):
                    continue

            notes = raw_item.get("notes")
            suggested_items.append(
                AISuggestedItem(
                    menu_item_id=mid,
                    name=menu_item.name,
                    quantity=qty,
                    modifier_option_ids=mod_ids,
                    notes=notes,
                    reason=raw_item.get("reason"),
                )
            )
            valid_order_inputs.append(
                OrderItemInput(
                    menu_item_id=mid,
                    quantity=qty,
                    modifier_option_ids=mod_ids,
                    notes=notes,
                )
            )

        applied_order = None
        applied_order_id = None
        if data.auto_apply_to_order and valid_order_inputs:
            if data.order_id is not None:
                for item_in in valid_order_inputs:
                    applied_order = await OrderService.add_item(
                        db, restaurant_id, data.order_id, item_in
                    )
                applied_order_id = applied_order.id
            else:
                created = await OrderService.create_order(
                    db,
                    restaurant_id,
                    user_id,
                    OrderCreate(
                        table_id=data.table_id,
                        order_type="DINE_IN" if data.table_id else "TAKEAWAY",
                        items=valid_order_inputs,
                    ),
                )
                applied_order = created
                applied_order_id = created.id

        return WaiterChatResponse(
            reply=str(ai_result.get("reply") or "Here are my suggestions."),
            intent=str(ai_result.get("intent") or "GENERAL"),
            suggested_items=suggested_items,
            applied_order_id=applied_order_id,
            applied_order=applied_order,
        )

    @staticmethod
    async def suggest_upsells(
        db: AsyncSession, restaurant_id: UUID, data: UpsellRequest
    ) -> UpsellResponse:
        menu_context, item_map = await AIService._load_menu_context(
            db, restaurant_id
        )

        current_item_ids: set[UUID] = set(data.menu_item_ids)
        current_item_names: list[str] = []
        if data.order_id is not None:
            order = await OrderService.get_order(db, restaurant_id, data.order_id)
            for oi in order.items:
                if oi.menu_item_id:
                    current_item_ids.add(oi.menu_item_id)
                current_item_names.append(oi.item_name_snapshot)
        else:
            for mid in current_item_ids:
                if mid in item_map:
                    current_item_names.append(item_map[mid].name)

        candidate_menu = [
            m for m in menu_context if UUID(m["id"]) not in current_item_ids
        ]
        if not candidate_menu:
            return UpsellResponse(recommendations=[])

        system_instruction = (
            "You are a restaurant revenue optimization and pairing assistant. "
            "Recommend complementary drinks, sides, or desserts from candidate_menu only. "
            "Return valid JSON: {'recommendations': [{'menu_item_id': UUID, 'pitch': str, 'reason': str}]}."
        )
        prompt = {
            "current_items": current_item_names,
            "max_suggestions": data.max_suggestions,
            "candidate_menu": candidate_menu,
        }
        ai_result = await GeminiClient.generate_json(
            system_instruction=system_instruction,
            contents=[{"role": "user", "parts": [{"text": json.dumps(prompt)}]}],
            temperature=0.3,
        )

        recommendations: list[UpsellItemRecommendation] = []
        seen: set[UUID] = set()
        for rec in ai_result.get("recommendations", []) or []:
            if len(recommendations) >= data.max_suggestions:
                break
            try:
                mid = UUID(str(rec.get("menu_item_id")))
            except (ValueError, TypeError):
                continue
            if mid in current_item_ids or mid in seen or mid not in item_map:
                continue
            seen.add(mid)
            menu_item = item_map[mid]
            recommendations.append(
                UpsellItemRecommendation(
                    menu_item_id=mid,
                    name=menu_item.name,
                    price=Decimal(menu_item.price),
                    pitch=str(rec.get("pitch") or f"Pairs great with {menu_item.name}"),
                    reason=str(rec.get("reason") or "Complementary pairing"),
                )
            )

        return UpsellResponse(recommendations=recommendations)

    @staticmethod
    async def generate_insights(
        db: AsyncSession, restaurant_id: UUID
    ) -> AIInsightsResponse:
        billing_summary = await BillingService.get_billing_summary(db, restaurant_id)
        kds_metrics = await OrderService.get_kds_metrics(db, restaurant_id)
        low_stock = await InventoryService.get_low_stock_alerts(db, restaurant_id)
        floor_plan = await TableService.get_floor_plan(db, restaurant_id)

        top_items_res = await db.execute(
            select(
                OrderItem.item_name_snapshot,
                func.sum(OrderItem.quantity).label("qty_sold"),
                func.sum(OrderItem.line_total).label("revenue"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                Order.restaurant_id == restaurant_id,
                Order.status != "CANCELLED",
                OrderItem.kot_status != "CANCELLED",
            )
            .group_by(OrderItem.item_name_snapshot)
            .order_by(desc("qty_sold"))
            .limit(10)
        )
        top_items = [
            {
                "name": row.item_name_snapshot,
                "quantity_sold": int(row.qty_sold),
                "revenue": str(row.revenue),
            }
            for row in top_items_res.all()
        ]

        metrics_snapshot = {
            "billing": {
                "total_orders": billing_summary.total_orders,
                "paid_orders": billing_summary.paid_orders,
                "gross_revenue": str(billing_summary.gross_revenue),
                "average_ticket": str(billing_summary.average_ticket),
                "total_tips": str(billing_summary.total_tips),
                "payments_by_method": {
                    k: str(v) for k, v in billing_summary.payments_by_method.items()
                },
            },
            "top_selling_items": top_items,
            "kds": kds_metrics.model_dump(),
            "low_stock_alerts": [
                {
                    "name": i["name"],
                    "quantity_on_hand": str(i["quantity_on_hand"]),
                    "reorder_threshold": str(i["reorder_threshold"]),
                    "unit": i["unit"],
                }
                for i in low_stock
            ],
            "floor_plan": {
                "total_tables": floor_plan["total_tables"],
                "occupied_count": floor_plan["occupied_count"],
                "available_count": floor_plan["available_count"],
            },
        }

        system_instruction = (
            "You are a restaurant operations & revenue analyst AI. "
            "Analyze the provided POS operational metrics and return valid JSON with keys: "
            "'executive_summary' (str), 'top_opportunities' (list[str]), "
            "'inventory_actions' (list[str]), 'kitchen_bottlenecks' (list[str])."
        )
        ai_result = await GeminiClient.generate_json(
            system_instruction=system_instruction,
            contents=[
                {"role": "user", "parts": [{"text": json.dumps(metrics_snapshot)}]}
            ],
            temperature=0.2,
        )

        return AIInsightsResponse(
            executive_summary=str(ai_result.get("executive_summary") or ""),
            top_opportunities=[str(x) for x in ai_result.get("top_opportunities", [])],
            inventory_actions=[str(x) for x in ai_result.get("inventory_actions", [])],
            kitchen_bottlenecks=[str(x) for x in ai_result.get("kitchen_bottlenecks", [])],
            metrics_snapshot=metrics_snapshot,
        )

    @staticmethod
    async def kitchen_triage(
        db: AsyncSession, restaurant_id: UUID
    ) -> KitchenTriageResponse:
        tickets_res = await db.execute(
            select(KitchenTicket)
            .where(
                KitchenTicket.restaurant_id == restaurant_id,
                KitchenTicket.status.in_(["QUEUED", "PREPARING"]),
            )
            .order_by(KitchenTicket.created_at.asc())
        )
        tickets = list(tickets_res.scalars().all())
        if not tickets:
            return KitchenTriageResponse(
                summary="Kitchen queue is currently clear.",
                batching_tips=[],
                prioritized_tickets=[],
            )

        now = datetime.now(timezone.utc)
        ticket_map = {t.id: t for t in tickets}
        ticket_payload = []
        for t in tickets:
            items_res = await db.execute(
                select(OrderItem).where(OrderItem.kot_ticket_id == t.id)
            )
            items = list(items_res.scalars().all())
            created = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
            wait_minutes = round((now - created).total_seconds() / 60.0, 1)
            ticket_payload.append(
                {
                    "ticket_id": str(t.id),
                    "ticket_number": t.ticket_number,
                    "station": t.station,
                    "status": t.status,
                    "wait_minutes": wait_minutes,
                    "items": [
                        {
                            "name": i.item_name_snapshot,
                            "quantity": i.quantity,
                            "notes": i.notes,
                        }
                        for i in items
                    ],
                }
            )

        system_instruction = (
            "You are a kitchen expediter AI. Prioritize active KOT tickets by wait time, "
            "station batching, and prep efficiency. Return valid JSON with keys: "
            "'summary' (str), 'batching_tips' (list[str]), "
            "'prioritized_tickets' (list of {'ticket_id': UUID, 'priority_rank': int, 'action': str, 'reason': str})."
        )
        ai_result = await GeminiClient.generate_json(
            system_instruction=system_instruction,
            contents=[
                {"role": "user", "parts": [{"text": json.dumps(ticket_payload)}]}
            ],
            temperature=0.1,
        )

        prioritized: list[KitchenTriageRecommendation] = []
        for rec in ai_result.get("prioritized_tickets", []) or []:
            try:
                tid = UUID(str(rec.get("ticket_id")))
            except (ValueError, TypeError):
                continue
            ticket = ticket_map.get(tid)
            if not ticket:
                continue
            prioritized.append(
                KitchenTriageRecommendation(
                    ticket_id=tid,
                    ticket_number=ticket.ticket_number,
                    station=ticket.station,
                    priority_rank=int(rec.get("priority_rank") or len(prioritized) + 1),
                    action=str(rec.get("action") or "PREPARE"),
                    reason=str(rec.get("reason") or "Queued order"),
                )
            )

        return KitchenTriageResponse(
            summary=str(ai_result.get("summary") or ""),
            batching_tips=[str(x) for x in ai_result.get("batching_tips", [])],
            prioritized_tickets=prioritized,
        )
