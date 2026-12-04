from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from tests.test_auth_and_staff import register_and_login


@pytest.mark.asyncio
async def test_ai_requires_gemini_key(client, monkeypatch):
    _, _, headers = await register_and_login(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)

    res = await client.post(
        "/api/v1/ai/waiter/chat",
        headers=headers,
        json={"message": "What vegetarian options do you have?"},
    )
    assert res.status_code == 503


@pytest.mark.asyncio
async def test_ai_waiter_upsell_insights_and_triage(client, monkeypatch):
    _, _, headers = await register_and_login(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key")

    # Seed menu & table
    table = (
        await client.post(
            "/api/v1/tables",
            headers=headers,
            json={"table_number": "A1", "capacity": 4},
        )
    ).json()

    pizza = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "name": "Margherita Pizza",
                "price": "12.00",
                "is_vegetarian": True,
                "station": "OVEN",
            },
        )
    ).json()
    lemonade = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "name": "Mint Lemonade",
                "price": "3.50",
                "is_vegetarian": True,
                "is_vegan": True,
                "station": "BAR",
            },
        )
    ).json()

    # 1. AI Waiter Chat with auto_apply_to_order=True
    fake_waiter_ai = {
        "reply": "I have added 2 Margherita Pizzas to Table A1 for you!",
        "intent": "ORDER",
        "items": [
            {
                "menu_item_id": pizza["id"],
                "quantity": 2,
                "modifier_option_ids": [],
                "notes": "Well done",
                "reason": "Vegetarian classic requested by guest",
            },
            {
                "menu_item_id": "00000000-0000-0000-0000-000000000999",
                "quantity": 1,
            },
        ],
    }

    with patch(
        "app.services.ai_service.GeminiClient.generate_json",
        new=AsyncMock(return_value=fake_waiter_ai),
    ):
        chat_res = await client.post(
            "/api/v1/ai/waiter/chat",
            headers=headers,
            json={
                "message": "We want two vegetarian pizzas well done",
                "table_id": table["id"],
                "auto_apply_to_order": True,
            },
        )
    assert chat_res.status_code == 200, chat_res.text
    chat_data = chat_res.json()
    assert len(chat_data["suggested_items"]) == 1  # Hallucinated ID filtered out
    assert chat_data["applied_order_id"] is not None
    order_id = chat_data["applied_order_id"]
    assert Decimal(chat_data["applied_order"]["subtotal"]) == Decimal("24.00")

    # Confirm order so KOT exists for triage & insights
    await client.post(f"/api/v1/orders/{order_id}/confirm", headers=headers)

    # 2. Upsell Recommendations
    fake_upsell = {
        "recommendations": [
            {
                "menu_item_id": pizza["id"],  # already in order -> should be excluded
                "pitch": "Duplicate",
                "reason": "Duplicate",
            },
            {
                "menu_item_id": lemonade["id"],
                "pitch": "Pair your Margherita with a fresh Mint Lemonade!",
                "reason": "Refreshing citrus cuts through rich mozzarella",
            },
        ]
    }
    with patch(
        "app.services.ai_service.GeminiClient.generate_json",
        new=AsyncMock(return_value=fake_upsell),
    ):
        upsell_res = await client.post(
            "/api/v1/ai/upsell",
            headers=headers,
            json={"order_id": order_id, "max_suggestions": 3},
        )
    assert upsell_res.status_code == 200
    recs = upsell_res.json()["recommendations"]
    assert len(recs) == 1
    assert recs[0]["menu_item_id"] == lemonade["id"]

    # 3. Kitchen Triage
    tickets = (await client.get("/api/v1/kds/tickets", headers=headers)).json()
    fake_triage = {
        "summary": "Fire oven pizza first.",
        "batching_tips": ["Prep dough before garnish"],
        "prioritized_tickets": [
            {
                "ticket_id": tickets[0]["id"],
                "priority_rank": 1,
                "action": "START_NOW",
                "reason": "Longest bake time",
            }
        ],
    }
    with patch(
        "app.services.ai_service.GeminiClient.generate_json",
        new=AsyncMock(return_value=fake_triage),
    ):
        triage_res = await client.post("/api/v1/ai/kitchen-triage", headers=headers)
    assert triage_res.status_code == 200
    assert triage_res.json()["prioritized_tickets"][0]["ticket_id"] == tickets[0]["id"]

    # 4. Operational Insights
    fake_insights = {
        "executive_summary": "Strong pizza demand with quick kitchen turnaround.",
        "top_opportunities": ["Bundle Margherita Pizza with Mint Lemonade"],
        "inventory_actions": ["Stock levels healthy"],
        "kitchen_bottlenecks": ["No bottlenecks detected"],
    }
    with patch(
        "app.services.ai_service.GeminiClient.generate_json",
        new=AsyncMock(return_value=fake_insights),
    ):
        insights_res = await client.get("/api/v1/ai/insights", headers=headers)
    assert insights_res.status_code == 200
    assert insights_res.json()["metrics_snapshot"]["top_selling_items"][0]["name"] == "Margherita Pizza"
