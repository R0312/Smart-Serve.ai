from decimal import Decimal

import pytest

from tests.test_auth_and_staff import register_and_login


@pytest.mark.asyncio
async def test_full_pos_order_kds_billing_and_refund_flow(client):
    _, _, headers = await register_and_login(client)

    # Setup table, modifier, menu items, and inventory
    table_res = await client.post(
        "/api/v1/tables",
        headers=headers,
        json={"table_number": "T10", "section": "MAIN", "capacity": 4},
    )
    table_id = table_res.json()["id"]

    mod_res = await client.post(
        "/api/v1/menu/modifier-groups",
        headers=headers,
        json={
            "name": "Toppings",
            "min_select": 0,
            "max_select": 2,
            "options": [{"name": "Extra Cheese", "price_delta": "2.00"}],
        },
    )
    extra_cheese_id = mod_res.json()["options"][0]["id"]
    mod_group_id = mod_res.json()["id"]

    burger = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={
                "name": "Truffle Burger",
                "price": "15.00",
                "station": "GRILL",
                "modifier_group_ids": [mod_group_id],
            },
        )
    ).json()
    soda = (
        await client.post(
            "/api/v1/menu/items",
            headers=headers,
            json={"name": "Craft Cola", "price": "4.00", "station": "BAR"},
        )
    ).json()

    await client.post(
        "/api/v1/inventory/",
        headers=headers,
        json={
            "menu_item_id": burger["id"],
            "name": "Burger Patties",
            "quantity_on_hand": "2.000",
            "reorder_threshold": "1.000",
            "units_per_order": "1.000",
        },
    )

    # Create order: 2 Truffle Burgers (+2.00 extra cheese each = 34.00) + 1 Craft Cola (4.00) = 38.00
    order_res = await client.post(
        "/api/v1/orders/",
        headers=headers,
        json={
            "table_id": table_id,
            "order_type": "DINE_IN",
            "items": [
                {
                    "menu_item_id": burger["id"],
                    "quantity": 2,
                    "modifier_option_ids": [extra_cheese_id],
                },
                {"menu_item_id": soda["id"], "quantity": 1},
            ],
        },
    )
    assert order_res.status_code == 201, order_res.text
    order = order_res.json()
    order_id = order["id"]
    assert Decimal(order["subtotal"]) == Decimal("38.00")
    assert Decimal(order["tax_amount"]) == Decimal("1.90")
    assert Decimal(order["total_amount"]) == Decimal("39.90")

    # Confirm order -> splits into GRILL & BAR KOTs, occupies table, depletes burger stock to 0 (auto-86!)
    confirm_res = await client.post(
        f"/api/v1/orders/{order_id}/confirm", headers=headers
    )
    assert confirm_res.status_code == 200
    confirmed = confirm_res.json()
    assert confirmed["status"] == "CONFIRMED"
    assert len(confirmed["kitchen_tickets"]) == 2
    stations = {t["station"] for t in confirmed["kitchen_tickets"]}
    assert stations == {"GRILL", "BAR"}

    burger_after = (
        await client.get(f"/api/v1/menu/items/{burger['id']}", headers=headers)
    ).json()
    assert burger_after["is_available"] is False

    # KDS transitions
    tickets = (await client.get("/api/v1/kds/tickets", headers=headers)).json()
    assert len(tickets) == 2

    for t in tickets:
        r1 = await client.patch(
            f"/api/v1/kds/tickets/{t['id']}/status",
            headers=headers,
            json={"status": "PREPARING"},
        )
        assert r1.status_code == 200
        r2 = await client.patch(
            f"/api/v1/kds/tickets/{t['id']}/status",
            headers=headers,
            json={"status": "READY"},
        )
        assert r2.status_code == 200
        r3 = await client.patch(
            f"/api/v1/kds/tickets/{t['id']}/status",
            headers=headers,
            json={"status": "BUMPED"},
        )
        assert r3.status_code == 200

    order_served = (
        await client.get(f"/api/v1/orders/{order_id}", headers=headers)
    ).json()
    assert order_served["status"] == "SERVED"

    metrics_res = await client.get("/api/v1/kds/metrics", headers=headers)
    assert metrics_res.status_code == 200
    assert metrics_res.json()["queued_count"] == 0

    # Billing quote with 10% discount -> subtotal 38.00, discount 3.80, taxable 34.20, tax 1.71, total 35.91
    quote_res = await client.post(
        f"/api/v1/billing/orders/{order_id}/quote",
        headers=headers,
        json={"discount_percent": "10"},
    )
    assert quote_res.status_code == 200
    quote = quote_res.json()
    assert Decimal(quote["discount_amount"]) == Decimal("3.80")
    assert Decimal(quote["tax_amount"]) == Decimal("1.71")
    assert Decimal(quote["total_amount"]) == Decimal("35.91")

    # Split payment 1: 20.00 CARD
    p1 = await client.post(
        f"/api/v1/billing/orders/{order_id}/payments",
        headers=headers,
        json={"amount": "20.00", "method": "CARD", "reference_number": "TXN-1"},
    )
    assert p1.status_code == 200
    assert p1.json()["payment_status"] == "PARTIAL"
    assert Decimal(p1.json()["balance_due"]) == Decimal("15.91")

    # Split payment 2: 15.91 UPI + 2.00 tip -> settles order and frees table
    p2 = await client.post(
        f"/api/v1/billing/orders/{order_id}/payments",
        headers=headers,
        json={"amount": "15.91", "tip_amount": "2.00", "method": "UPI"},
    )
    assert p2.status_code == 200
    assert p2.json()["payment_status"] == "PAID"
    assert p2.json()["order_status"] == "COMPLETED"
    assert Decimal(p2.json()["balance_due"]) == Decimal("0.00")

    floor = (await client.get("/api/v1/tables/floor-plan", headers=headers)).json()
    assert floor["available_count"] == 1

    inv_res = await client.get(
        f"/api/v1/billing/orders/{order_id}/invoice", headers=headers
    )
    assert inv_res.status_code == 200
    assert Decimal(inv_res.json()["amount_paid"]) == Decimal("35.91")
    assert Decimal(inv_res.json()["tip_total"]) == Decimal("2.00")

    summary = (await client.get("/api/v1/billing/summary", headers=headers)).json()
    assert summary["paid_orders"] == 1
    assert Decimal(summary["gross_revenue"]) == Decimal("35.91")

    # Refund first payment
    pay1_id = p1.json()["payment"]["id"]
    refund = await client.post(
        f"/api/v1/billing/payments/{pay1_id}/refund", headers=headers
    )
    assert refund.status_code == 200
    assert refund.json()["status"] == "REFUNDED"
