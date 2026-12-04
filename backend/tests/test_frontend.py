import pytest


@pytest.mark.asyncio
async def test_frontend_spa_and_assets_served(client):
    root_res = await client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["ui_url"] == "/pos/"

    html_res = await client.get("/pos/")
    assert html_res.status_code == 200
    assert "SmartServe AI" in html_res.text
    assert "/pos/js/app.js" in html_res.text

    for asset in [
        "/pos/styles.css",
        "/pos/js/api.js",
        "/pos/js/state.js",
        "/pos/js/app.js",
        "/pos/js/views/authView.js",
        "/pos/js/views/posView.js",
        "/pos/js/views/kdsView.js",
        "/pos/js/views/tablesView.js",
        "/pos/js/views/adminView.js",
        "/pos/js/views/aiView.js",
    ]:
        res = await client.get(asset)
        assert res.status_code == 200, f"Failed to serve {asset}"
