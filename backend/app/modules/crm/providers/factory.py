"""CRM provider factory."""

from app.core.exceptions.handlers import NotFoundError
from app.modules.crm.providers.base import CRMProvider
from app.modules.crm.providers.hubspot import HubSpotProvider
from app.modules.crm.providers.salesforce import SalesforceProvider


def get_crm_provider(provider_name: str) -> CRMProvider:
    name = (provider_name or "").strip().lower()
    providers: dict[str, type[CRMProvider]] = {
        "hubspot": HubSpotProvider,
        "salesforce": SalesforceProvider,
    }
    cls = providers.get(name)
    if cls is None:
        raise NotFoundError("CRM provider", provider_name)
    return cls()
