from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.jwt import decode_access_token
from app.core.permissions import require_role
from app.core.ws_manager import kds_ws_manager
from app.database.session import get_db
from app.models.membership import RestaurantMembership
from app.models.user import User
from app.schemas.order import (
    KDSMetricsResponse,
    KDSStatusUpdate,
    KitchenTicketResponse,
)
from app.services.order_service import OrderService


router = APIRouter(
    tags=["Kitchen Display System (KDS)"],
)


@router.get("/api/v1/kds/tickets", response_model=list[KitchenTicketResponse])
async def list_kds_tickets(
    station: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    include_bumped: bool = Query(default=False),
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "STAFF", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.list_kds_tickets(
        db,
        membership.restaurant_id,
        station=station,
        status_filter=status_filter,
        include_bumped=include_bumped,
    )


@router.patch(
    "/api/v1/kds/tickets/{ticket_id}/status",
    response_model=KitchenTicketResponse,
)
async def update_kds_ticket_status(
    ticket_id: UUID,
    data: KDSStatusUpdate,
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.update_kds_ticket_status(
        db, membership.restaurant_id, ticket_id, data.status
    )


@router.get("/api/v1/kds/metrics", response_model=KDSMetricsResponse)
async def get_kds_metrics(
    membership: RestaurantMembership = Depends(
        require_role("OWNER", "MANAGER", "KITCHEN")
    ),
    db: AsyncSession = Depends(get_db),
):
    return await OrderService.get_kds_metrics(db, membership.restaurant_id)


@router.websocket("/ws/kds/{restaurant_id}")
async def kds_websocket(
    websocket: WebSocket,
    restaurant_id: UUID,
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    raw_token = token
    if not raw_token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_access_token(raw_token)
        user_id = UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if user is None or not user.is_active:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    mem_res = await db.execute(
        select(RestaurantMembership).where(
            RestaurantMembership.user_id == user_id,
            RestaurantMembership.restaurant_id == restaurant_id,
        )
    )
    if mem_res.scalar_one_or_none() is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await kds_ws_manager.connect(restaurant_id, websocket)
    try:
        await websocket.send_json(
            {"event": "kds.connected", "restaurant_id": str(restaurant_id)}
        )
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        kds_ws_manager.disconnect(restaurant_id, websocket)
