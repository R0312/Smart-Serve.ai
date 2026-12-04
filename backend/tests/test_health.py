
import pytest


@pytest.mark.asyncio
async def test_root_endpoint(client):
    response = await client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Welcome to SmartServe AI"
    assert data["status"] == "running"


@pytest.mark.asyncio
async def test_health_endpoint(client):
    response = await client.get("/health/")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "service": "SmartServe AI"
    }


@pytest.mark.asyncio
async def test_database_health(client):
    response = await client.get("/health/database")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "database": "connected"
    }
