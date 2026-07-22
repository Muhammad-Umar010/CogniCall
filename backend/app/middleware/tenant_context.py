"""Extract and validate tenant context from JWT or header."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Resolve tenant_id from Authorization header and attach to request state."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.tenant_id = None
        request.state.user_id = None
        # Tenant resolution delegated to auth dependency — placeholder for middleware enrichment
        return await call_next(request)
