"""Audit logging middleware for compliance and security."""

from app.core.logging.setup import get_logger
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = get_logger("audit")


class AuditLogMiddleware(BaseHTTPMiddleware):
    """Log mutating HTTP requests for audit trail."""

    AUDIT_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if request.method in self.AUDIT_METHODS:
            logger.info(
                "audit_event",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                tenant_id=getattr(request.state, "tenant_id", None),
                user_id=getattr(request.state, "user_id", None),
            )
        return response
