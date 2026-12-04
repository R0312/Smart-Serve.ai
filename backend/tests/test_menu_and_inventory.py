import pytest

from tests.test_auth_and_staff import register_and_login


@pytest.mark.asyncio
async def test_menu_modifiers_and_inventory_alerts(client):
    _, _, headers = await register_and_login(client)

    # Create category
    cat_res = await client.post(
        "/api/v1/menu/categories",
        headers=headers,
        json={"name": "Mains", "display_order": 1},
    )
    assert cat_res.status_code == 201
    category_id = cat_res.json()["id"]

    # Duplicate category blocked
    dup_cat = await client.post(
        "/api/v1/menu/categories",
        headers=headers,
        json={"name": "Mains"},
    )
    assert dup_cat.status_code == 409

    # Create modifier group
    mod_res = await client.post(
        "/api/v1/menu/modifier-groups",
        headers=headers,
        json={
            "name": "Spice Level",
            "is_required": True,
            "min_select": 1,
            "max_select": 1,
            "options": [
                {"name": "Mild", "price_delta": "0.00"},
                {"name": "Extra Spicy", "price_delta": "1.50"},
            ],
        },
    )
    assert mod_res.status_code == 201
    mod_group_id = mod_res.json()["id"]
    assert len(mod_res.json()["options"]) == 2

    # Create menu item
    item_res = await client.post(
        "/api/v1/menu/items",
        headers=headers,
        json={
            "category_id": category_id,
            "name": "Paneer Tikka Bowl",
            "description": "Chargrilled paneer with spiced rice",
            "price": "14.00",
            "is_vegetarian": True,
            "allergens": ["dairy"],
            "prep_time_minutes": 18,
            "station": "GRILL",
            "modifier_group_ids": [mod_group_id],
        },
    )
    assert item_res.status_code == 201
    item_id = item_res.json()["id"]
    assert item_res.json()["station"] == "GRILL"
    assert len(item_res.json()["modifier_groups"]) == 1

    # Link inventory item with low threshold
    inv_res = await client.post(
        "/api/v1/inventory/",
        headers=headers,
        json={
            "menu_item_id": item_id,
            "name": "Paneer Portions",
            "unit": "portions",
            "quantity_on_hand": "6.000",
            "reorder_threshold": "5.000",
            "units_per_order": "1.000",
            "cost_per_unit": "3.20",
        },
    )
    assert inv_res.status_code == 201
    inv_id = inv_res.json()["id"]
    assert inv_res.json()["is_low_stock"] is False

    # Adjust stock down -> triggers low stock alert
    adj_res = await client.post(
        f"/api/v1/inventory/{inv_id}/adjust",
        headers=headers,
        json={"delta": "-2.000", "reason": "Spoilage"},
    )
    assert adj_res.status_code == 200
    assert adj_res.json()["is_low_stock"] is True

    alerts_res = await client.get("/api/v1/inventory/alerts", headers=headers)
    assert alerts_res.status_code == 200
    assert len(alerts_res.json()) == 1

    # Availability toggle
    avail_res = await client.patch(
        f"/api/v1/menu/items/{item_id}/availability",
        headers=headers,
        json={"is_available": False},
    )
    assert avail_res.status_code == 200
    assert avail_res.json()["is_available"] is False
