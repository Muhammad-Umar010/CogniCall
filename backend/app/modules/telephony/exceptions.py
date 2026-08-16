"""Telephony domain exceptions."""

from app.core.exceptions.handlers import CogniCallException


class TelephonyError(CogniCallException):
    def __init__(self, message: str, code: str = "TELEPHONY_ERROR") -> None:
        super().__init__(message, code)


class TelephonyNotConfiguredError(TelephonyError):
    def __init__(self, provider: str, detail: str) -> None:
        super().__init__(
            f"Telephony provider '{provider}' is not configured: {detail}",
            "PROVIDER_NOT_CONFIGURED",
        )
        self.provider = provider


class TelephonyWebhookError(TelephonyError):
    def __init__(self, detail: str = "Webhook verification failed") -> None:
        super().__init__(detail, "WEBHOOK_VERIFICATION_FAILED")


class TelephonyRoutingError(TelephonyError):
    def __init__(self, detail: str) -> None:
        super().__init__(detail, "ROUTING_ERROR")
