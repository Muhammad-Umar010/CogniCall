"""Vonage telephony provider — stub until credentials and SDK are configured."""

from app.modules.telephony.exceptions import TelephonyNotConfiguredError
from app.modules.telephony.protocol import (
    CallStatusEvent,
    InboundCallContext,
    OutboundCallContext,
    ProviderCallResult,
    RecordingEvent,
    TelephonyProvider,
)


class VonageTelephonyProvider(TelephonyProvider):
    @property
    def provider_name(self) -> str:
        return "vonage"

    def is_configured(self) -> bool:
        return False

    def _not_configured(self) -> None:
        raise TelephonyNotConfiguredError(
            "vonage",
            "Vonage telephony is not configured. Set VONAGE credentials when available.",
        )

    def verify_webhook_signature(
        self,
        url: str,
        params: dict[str, str],
        signature: str | None,
    ) -> bool:
        return False

    async def initiate_outbound_call(self, context: OutboundCallContext) -> ProviderCallResult:
        self._not_configured()
        raise AssertionError("unreachable")

    def build_inbound_connect_twiml(self, context: InboundCallContext) -> str:
        self._not_configured()
        raise AssertionError("unreachable")

    def build_outbound_connect_twiml(self, context: InboundCallContext) -> str:
        self._not_configured()
        raise AssertionError("unreachable")

    async def terminate_call(self, provider_call_id: str) -> None:
        self._not_configured()

    def parse_status_event(self, params: dict[str, str]) -> CallStatusEvent:
        self._not_configured()
        raise AssertionError("unreachable")

    def parse_recording_event(self, params: dict[str, str]) -> RecordingEvent | None:
        self._not_configured()
        raise AssertionError("unreachable")

    def map_provider_status(self, provider_status: str) -> str:
        return provider_status
