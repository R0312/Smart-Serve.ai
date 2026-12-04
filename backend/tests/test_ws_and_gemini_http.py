from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.ws_manager import KDSConnectionManager
from app.services.ai_service import GeminiClient


@pytest.mark.asyncio
async def test_kds_websocket_manager_broadcast_and_cleanup():
    manager = KDSConnectionManager()
    rid = uuid4()

    healthy_ws = MagicMock()
    healthy_ws.accept = AsyncMock()
    healthy_ws.send_json = AsyncMock()

    dead_ws = MagicMock()
    dead_ws.accept = AsyncMock()
    dead_ws.send_json = AsyncMock(side_effect=RuntimeError("Socket closed"))

    await manager.connect(rid, healthy_ws)
    await manager.connect(rid, dead_ws)

    await manager.broadcast(rid, "kot.created", {"ticket_number": "KOT-0001"})

    healthy_ws.send_json.assert_awaited_once()
    sent_payload = healthy_ws.send_json.call_args.args[0]
    assert sent_payload["event"] == "kot.created"
    assert sent_payload["data"]["ticket_number"] == "KOT-0001"
    # Dead socket should be automatically pruned
    assert dead_ws not in manager._connections[rid]


@pytest.mark.asyncio
async def test_gemini_client_http_parsing_and_error_handling(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "fake-key")

    ok_response = MagicMock()
    ok_response.status_code = 200
    ok_response.json.return_value = {
        "candidates": [
            {"content": {"parts": [{"text": '{"reply": "Hello!", "items": []}'}]}}
        ]
    }

    with patch.object(
        httpx.AsyncClient, "post", new=AsyncMock(return_value=ok_response)
    ):
        parsed = await GeminiClient.generate_json(
            system_instruction="sys",
            contents=[{"role": "user", "parts": [{"text": "hi"}]}],
        )
    assert parsed["reply"] == "Hello!"

    err_response = MagicMock()
    err_response.status_code = 500
    err_response.text = "upstream error"

    with patch.object(
        httpx.AsyncClient, "post", new=AsyncMock(return_value=err_response)
    ):
        with pytest.raises(HTTPException) as exc_info:
            await GeminiClient.generate_json(
                system_instruction="sys",
                contents=[{"role": "user", "parts": [{"text": "hi"}]}],
            )
    assert exc_info.value.status_code == 502
