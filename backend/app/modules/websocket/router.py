"""WebSocket module — real-time call monitoring and events."""

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.logging.setup import get_logger
from app.core.security.audit import log_security_event
from app.core.security.jwt import decode_token

router = APIRouter()
logger = get_logger(__name__)


class ConnectionManager:
    """Manage active WebSocket connections per tenant."""

    def __init__(self) -> None:
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, tenant_id: str) -> None:
        await websocket.accept()
        if tenant_id not in self.active_connections:
            self.active_connections[tenant_id] = []
        self.active_connections[tenant_id].append(websocket)

    def disconnect(self, websocket: WebSocket, tenant_id: str) -> None:
        if tenant_id in self.active_connections:
            try:
                self.active_connections[tenant_id].remove(websocket)
            except ValueError:
                pass

    async def broadcast_to_tenant(self, tenant_id: str, message: dict) -> None:
        if tenant_id not in self.active_connections:
            return
        dead: list[WebSocket] = []
        for connection in self.active_connections[tenant_id]:
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for connection in dead:
            self.disconnect(connection, tenant_id)


manager = ConnectionManager()


def _token_from_socket(websocket: WebSocket, token: str | None) -> str | None:
    from app.core.security.cookies import ACCESS_COOKIE

    cookie_token = websocket.cookies.get(ACCESS_COOKIE)
    if cookie_token:
        return cookie_token
    auth = websocket.headers.get("authorization") or websocket.headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return token


def _authenticate_ws(token: str | None, tenant_id: str) -> bool:
    if not token:
        log_security_event("websocket_rejected", reason="missing_token")
        return False
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        log_security_event("websocket_rejected", reason="invalid_token")
        return False
    token_tenant = payload.get("tenant_id")
    if token_tenant != tenant_id:
        log_security_event("websocket_rejected", reason="cross_tenant")
        return False
    return True


@router.websocket("/calls/{tenant_id}")
async def call_events_ws(
    websocket: WebSocket,
    tenant_id: str,
    token: str | None = Query(None),
) -> None:
    """WebSocket endpoint for live call events."""
    if not _authenticate_ws(_token_from_socket(websocket, token), tenant_id):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await manager.connect(websocket, tenant_id)
    await websocket.send_json(
        {
            "type": "connection.established",
            "tenant_id": tenant_id,
            "message": "Connected. Events are emitted when call/agent/document status changes.",
        }
    )
    try:
        while True:
            data = await websocket.receive_json()
            logger.debug("ws_message_received", tenant_id=tenant_id, data=data)
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, tenant_id)


@router.websocket("/dashboard/{tenant_id}")
async def dashboard_ws(
    websocket: WebSocket,
    tenant_id: str,
    token: str | None = Query(None),
) -> None:
    """WebSocket endpoint for real-time dashboard metrics."""
    if not _authenticate_ws(_token_from_socket(websocket, token), tenant_id):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await manager.connect(websocket, tenant_id)
    await websocket.send_json(
        {
            "type": "connection.established",
            "tenant_id": tenant_id,
            "message": "Dashboard WebSocket connected.",
        }
    )
    try:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, tenant_id)


async def emit_tenant_event(tenant_id: str, event_type: str, payload: dict) -> None:
    """Broadcast a real event to tenant WebSocket subscribers."""
    await manager.broadcast_to_tenant(
        tenant_id,
        {"type": event_type, "tenant_id": tenant_id, "payload": payload},
    )
