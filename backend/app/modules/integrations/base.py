"""Base integration adapter protocol."""

from abc import ABC, abstractmethod
from typing import Any


class IntegrationAdapter(ABC):
    """Abstract base for CRM and telephony integration adapters."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @abstractmethod
    async def connect(self, credentials: dict[str, Any]) -> bool:
        ...

    @abstractmethod
    async def disconnect(self) -> bool:
        ...

    @abstractmethod
    async def sync_contact(self, contact_data: dict[str, Any]) -> dict[str, Any]:
        ...

    @abstractmethod
    async def log_call_activity(self, call_data: dict[str, Any]) -> dict[str, Any]:
        ...
