"""Integration adapter factory."""

from app.core.exceptions.handlers import CogniCallException
from app.modules.integrations.base import IntegrationAdapter
from app.modules.integrations.crm.hubspot.adapter import HubSpotAdapter
from app.modules.integrations.crm.salesforce.adapter import SalesforceAdapter
from app.modules.integrations.crm.zendesk.adapter import ZendeskAdapter
from app.modules.integrations.telephony.twilio.adapter import TwilioAdapter
from app.modules.integrations.telephony.vonage.adapter import VonageAdapter


def get_integration_adapter(provider: str) -> IntegrationAdapter:
    """Factory: resolve integration adapter by provider name."""
    adapters: dict[str, type[IntegrationAdapter]] = {
        "salesforce": SalesforceAdapter,
        "hubspot": HubSpotAdapter,
        "zendesk": ZendeskAdapter,
        "twilio": TwilioAdapter,
        "vonage": VonageAdapter,
    }

    adapter_cls = adapters.get(provider)
    if adapter_cls is None:
        raise CogniCallException(f"Unknown integration provider: {provider}", code="NOT_FOUND")

    return adapter_cls()
