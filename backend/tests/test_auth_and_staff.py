import pytest


async def register_and_login(
    client,
    owner_email: str = "owner@bistro.com",
    restaurant_email: str = "contact@bistro.com",
    restaurant_name: str = "Bistro One",
):
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "owner_name": "Alice Owner",
            "owner_email": owner_email,
            "password": "StrongPassword123!",
            "restaurant_name": restaurant_name,
            "restaurant_email": restaurant_email,
            "phone": "9876543210",
            "address": "100 MG Road, Bangalore",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": owner_email, "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200, login_res.text
    tokens = login_res.json()
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Restaurant-ID": reg_data["restaurant_id"],
    }
    return reg_data, tokens, headers


@pytest.mark.asyncio
async def test_auth_lifecycle_and_refresh_reuse_detection(client):
    reg_data, tokens, headers = await register_and_login(client)
    assert reg_data["role"] == "OWNER"

    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "owner@bistro.com"

    mem_res = await client.get("/api/v1/auth/memberships", headers=headers)
    assert mem_res.status_code == 200
    assert len(mem_res.json()) == 1
    assert mem_res.json()[0]["role"] == "OWNER"

    # Rotate refresh token
    old_refresh = tokens["refresh_token"]
    ref_res = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert ref_res.status_code == 200
    new_refresh = ref_res.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Reusing the old refresh token revokes the entire token family
    reuse_res = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert reuse_res.status_code == 401

    # Even the rotated token should now be revoked
    after_reuse_res = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": new_refresh}
    )
    assert after_reuse_res.status_code == 401

    # Login again and test logout
    login2 = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@bistro.com", "password": "StrongPassword123!"},
    )
    rt2 = login2.json()["refresh_token"]
    logout_res = await client.post("/api/v1/auth/logout", json={"refresh_token": rt2})
    assert logout_res.status_code == 200
    after_logout = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": rt2}
    )
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_staff_rbac_and_cross_tenant_isolation(client):
    _, _, owner_headers = await register_and_login(client)
    reg2, _, owner2_headers = await register_and_login(
        client,
        owner_email="owner2@cafe.com",
        restaurant_email="contact@cafe.com",
        restaurant_name="Cafe Two",
    )

    # Owner adds MANAGER, STAFF, KITCHEN
    mgr_res = await client.post(
        "/api/v1/staff/",
        headers=owner_headers,
        json={
            "name": "Bob Manager",
            "email": "bob@bistro.com",
            "password": "Password123!",
            "role": "MANAGER",
        },
    )
    assert mgr_res.status_code == 201
    mgr_id = mgr_res.json()["membership_id"]

    kitchen_res = await client.post(
        "/api/v1/staff/",
        headers=owner_headers,
        json={
            "name": "Chef Ken",
            "email": "ken@bistro.com",
            "password": "Password123!",
            "role": "KITCHEN",
        },
    )
    assert kitchen_res.status_code == 201

    # Kitchen user cannot list staff
    ken_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ken@bistro.com", "password": "Password123!"},
    )
    ken_headers = {
        "Authorization": f"Bearer {ken_login.json()['access_token']}",
        "X-Restaurant-ID": owner_headers["X-Restaurant-ID"],
    }
    assert (await client.get("/api/v1/staff/", headers=ken_headers)).status_code == 403

    # Manager cannot promote someone to OWNER
    bob_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@bistro.com", "password": "Password123!"},
    )
    bob_headers = {
        "Authorization": f"Bearer {bob_login.json()['access_token']}",
        "X-Restaurant-ID": owner_headers["X-Restaurant-ID"],
    }
    promote_res = await client.patch(
        f"/api/v1/staff/{mgr_id}",
        headers=bob_headers,
        json={"role": "OWNER"},
    )
    assert promote_res.status_code == 403

    # Cross-tenant isolation: owner of Bistro One cannot access Cafe Two
    cross_headers = {
        "Authorization": owner_headers["Authorization"],
        "X-Restaurant-ID": reg2["restaurant_id"],
    }
    assert (await client.get("/api/v1/staff/", headers=cross_headers)).status_code == 403

    # Cannot remove last OWNER
    staff_list = (await client.get("/api/v1/staff/", headers=owner_headers)).json()
    owner_membership = next(s for s in staff_list if s["role"] == "OWNER")
    del_owner = await client.delete(
        f"/api/v1/staff/{owner_membership['membership_id']}",
        headers=owner_headers,
    )
    assert del_owner.status_code == 400
    assert len((await client.get("/api/v1/staff/", headers=owner2_headers)).json()) == 1
