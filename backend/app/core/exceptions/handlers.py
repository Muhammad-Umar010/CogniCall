"""Custom application exceptions."""

from fastapi import HTTPException, status


class CogniCallException(Exception):
    """Base exception for CogniCall domain errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(CogniCallException):
    """Resource not found."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(f"{resource} '{identifier}' not found", code="NOT_FOUND")


class UnauthorizedError(CogniCallException):
    """Authentication required or invalid."""

    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message, code="UNAUTHORIZED")


class ForbiddenError(CogniCallException):
    """Insufficient permissions."""

    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, code="FORBIDDEN")


class TenantIsolationError(CogniCallException):
    """Cross-tenant access violation."""

    def __init__(self) -> None:
        super().__init__("Cross-tenant access denied", code="TENANT_ISOLATION")


class PaymentProviderError(CogniCallException):
    """Payment provider operation failed."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(f"Payment provider '{provider}': {message}", code="PAYMENT_ERROR")


class ConflictError(CogniCallException):
    """Resource conflict (duplicate, state conflict)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="CONFLICT")


class ServiceUnavailableError(CogniCallException):
    """External dependency not configured or unavailable."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="SERVICE_UNAVAILABLE")


def cognicall_exception_handler(exc: CogniCallException) -> HTTPException:
    """Map domain exceptions to HTTP responses."""
    status_map = {
        "NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "UNAUTHORIZED": status.HTTP_401_UNAUTHORIZED,
        "FORBIDDEN": status.HTTP_403_FORBIDDEN,
        "TENANT_ISOLATION": status.HTTP_403_FORBIDDEN,
        "PAYMENT_ERROR": status.HTTP_502_BAD_GATEWAY,
        "CONFLICT": status.HTTP_409_CONFLICT,
        "SERVICE_UNAVAILABLE": status.HTTP_503_SERVICE_UNAVAILABLE,
        "PROVIDER_NOT_CONFIGURED": status.HTTP_503_SERVICE_UNAVAILABLE,
        "CONFIGURATION_REQUIRED": status.HTTP_503_SERVICE_UNAVAILABLE,
        "OAUTH_STATE_INVALID": status.HTTP_400_BAD_REQUEST,
        "CRM_ERROR": status.HTTP_502_BAD_GATEWAY,
        "WEBHOOK_VERIFICATION_FAILED": status.HTTP_403_FORBIDDEN,
        "TELEPHONY_ERROR": status.HTTP_502_BAD_GATEWAY,
        "ROUTING_ERROR": status.HTTP_404_NOT_FOUND,
    }
    return HTTPException(
        status_code=status_map.get(exc.code, status.HTTP_500_INTERNAL_SERVER_ERROR),
        detail={"code": exc.code, "message": exc.message},
    )
