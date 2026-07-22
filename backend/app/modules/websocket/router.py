"""WebSocket module — real-time call monitoring and events."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging.setup import get_logger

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
            self.active_connections[tenant_id].remove(websocket)

    async def broadcast_to_tenant(self, tenant_id: str, message: dict) -> None:
        if tenant_id in self.active_connections:
            for connection in self.active_connections[tenant_id]:
                await connection.send_json(message)


manager = ConnectionManager()


@router.websocket("/calls/{tenant_id}")
async def call_events_ws(websocket: WebSocket, tenant_id: str) -> None:
    """WebSocket endpoint for live call events."""
    await manager.connect(websocket, tenant_id)
    try:
        while True:
            data = await websocket.receive_json()
            logger.debug("ws_message_received", tenant_id=tenant_id, data=data)
    except WebSocketDisconnect:
        manager.disconnect(websocket, tenant_id)


@router.websocket("/dashboard/{tenant_id}")
async def dashboard_ws(websocket: WebSocket, tenant_id: str) -> None:
    """WebSocket endpoint for real-time dashboard metrics."""
    await manager.connect(websocket, tenant_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, tenant_id)
