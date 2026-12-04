from datetime import datetime, timedelta, timezone

import pytest

from tests.test_auth_and_staff import register_and_login


@pytest.mark.asyncio
async def test_tables_floor_plan_and_reservations(client):
    _, _, headers = await register_and_login(client)

    t1 = await client.post(
        "/api/v1/tables",
        headers=headers,
        json={"table_number": "T1", "section": "MAIN", "capacity": 4},
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]

    t2 = await client.post(
        "/api/v1/tables",
        headers=headers,
        json={"table_number": "P1", "section": "PATIO", "capacity": 2},
    )
    assert t2.status_code == 201
    t2_id = t2.json()["id"]

    floor = await client.get("/api/v1/tables/floor-plan", headers=headers)
    assert floor.status_code == 200
    assert floor.json()["total_tables"] == 2
    assert floor.json()["total_capacity"] == 6
    assert floor.json()["available_count"] == 2

    # Party of 4 cannot be assigned to 2-seat table
    bad_resv = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "table_id": t2_id,
            "customer_name": "Too Big Party",
            "customer_phone": "9998887776",
            "party_size": 4,
            "reserved_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        },
    )
    assert bad_resv.status_code == 400

    # Valid reservation and seat
    resv = await client.post(
        "/api/v1/reservations",
        headers=headers,
        json={
            "table_id": t1_id,
            "customer_name": "Priya Sharma",
            "customer_phone": "9998887776",
            "party_size": 4,
            "reserved_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        },
    )
    assert resv.status_code == 201
    resv_id = resv.json()["id"]

    seat_res = await client.post(
        f"/api/v1/reservations/{resv_id}/seat",
        headers=headers,
        json={},
    )
    assert seat_res.status_code == 200
    assert seat_res.json()["status"] == "SEATED"

    floor_after = await client.get("/api/v1/tables/floor-plan", headers=headers)
    assert floor_after.json()["occupied_count"] == 1
    assert floor_after.json()["available_count"] == 1
