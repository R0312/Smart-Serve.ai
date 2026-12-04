
import pytest


RESTAURANT_DATA = {
    "name": "Test Restaurant",
    "email": "test@smartserve.com",
    "phone": "9876543210",
    "address": "Bangalore, Karnataka, India"
}


@pytest.mark.asyncio
async def test_create_restaurant(client):
    response = await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == RESTAURANT_DATA["name"]
    assert data["email"] == RESTAURANT_DATA["email"]
    assert data["is_active"] is True
    assert "id" in data


@pytest.mark.asyncio
async def test_get_all_restaurants(client):
    await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    response = await client.get(
        "/api/v1/restaurants/"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["name"] == "Test Restaurant"


@pytest.mark.asyncio
async def test_get_restaurant_by_id(client):
    create_response = await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    restaurant_id = create_response.json()["id"]

    response = await client.get(
        f"/api/v1/restaurants/{restaurant_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == restaurant_id


@pytest.mark.asyncio
async def test_update_restaurant(client):
    create_response = await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    restaurant_id = create_response.json()["id"]

    response = await client.put(
        f"/api/v1/restaurants/{restaurant_id}",
        json={"name": "Updated Restaurant"}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Restaurant"


@pytest.mark.asyncio
async def test_delete_restaurant(client):
    create_response = await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    restaurant_id = create_response.json()["id"]

    delete_response = await client.delete(
        f"/api/v1/restaurants/{restaurant_id}"
    )

    assert delete_response.status_code == 200

    get_response = await client.get(
        f"/api/v1/restaurants/{restaurant_id}"
    )

    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_restaurant_email(client):
    await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    response = await client.post(
        "/api/v1/restaurants/",
        json=RESTAURANT_DATA
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_invalid_restaurant_email(client):
    invalid_data = {
        **RESTAURANT_DATA,
        "email": "not-an-email"
    }

    response = await client.post(
        "/api/v1/restaurants/",
        json=invalid_data
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_restaurant_not_found(client):
    response = await client.get(
        "/api/v1/restaurants/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
