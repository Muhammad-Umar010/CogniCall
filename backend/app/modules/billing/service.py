"""Billing service — orchestrates payment provider operations."""

from app.modules.billing.providers.base import PaymentProviderProtocol
from app.modules.billing.providers.factory import get_payment_provider


class BillingService:
    """Provider-agnostic billing orchestration."""

    def __init__(self, provider: PaymentProviderProtocol | None = None) -> None:
        self._provider = provider or get_payment_provider()

    @property
    def provider(self) -> PaymentProviderProtocol:
        return self._provider

    # TODO: Implement billing service methods (checkout, subscription management, usage metering)
