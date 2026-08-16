"""Integration service layer."""

import json
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import NotFoundError
from app.models import Integration
from app.modules.integrations.catalog import INTEGRATION_CATALOG, OAUTH_PROVIDERS
from app.modules.integrations.schemas import (
    IntegrationConnectRequest,
    IntegrationProviderResponse,
    IntegrationStatusResponse,
)
from app.repositories.integration import IntegrationRepository


class IntegrationService:
    """Manages CRM and telephony integration connection state."""

    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._repo = IntegrationRepository(db, tenant_id)

    def _get_catalog_entry(self, provider: str) -> dict | None:
        return next((p for p in INTEGRATION_CATALOG if p["id"] == provider), None)

    async def list_integrations(self) -> list[IntegrationProviderResponse]:
        connected = {i.provider: i for i in await self._repo.list_all_unpaginated()}
        results = []
        for entry in INTEGRATION_CATALOG:
            record = connected.get(entry["id"])
            results.append(
                IntegrationProviderResponse(
                    id=entry["id"],
                    name=entry["name"],
                    category=entry["category"],
                    description=entry["description"],
                    is_connected=bool(record and record.is_active and record.credentials_encrypted),
                    logo_url=None,
                )
            )
        return results

    async def connect(self, provider: str, data: IntegrationConnectRequest) -> IntegrationStatusResponse:
        entry = self._get_catalog_entry(provider)
        if entry is None:
            raise NotFoundError("Integration", provider)
        if provider in OAUTH_PROVIDERS:
            return IntegrationStatusResponse(
                provider=provider,
                is_connected=False,
                last_synced_at=None,
                error=f"{provider} requires OAuth configuration — credentials stored but not validated",
            )
        if not data.credentials:
            return IntegrationStatusResponse(
                provider=provider,
                is_connected=False,
                last_synced_at=None,
                error="Credentials required to connect integration",
            )
        existing = await self._repo.get_by_provider(provider)
        encrypted = json.dumps(data.credentials)
        if existing:
            existing.credentials_encrypted = encrypted
            existing.is_active = False
            existing.last_synced_at = None
            record = existing
        else:
            record = Integration(
                tenant_id=self._tenant_id,
                provider=provider,
                category=entry["category"],
                credentials_encrypted=encrypted,
                is_active=False,
            )
            await self._repo.create(record)
        await self._db.flush()
        return IntegrationStatusResponse(
            provider=provider,
            is_connected=False,
            last_synced_at=None,
            error="Credentials saved. External validation pending — integration not yet connected.",
        )

    async def disconnect(self, provider: str) -> IntegrationStatusResponse:
        record = await self._repo.get_by_provider(provider)
        if record is None:
            raise NotFoundError("Integration", provider)
        record.is_active = False
        record.credentials_encrypted = None
        record.last_synced_at = None
        await self._db.flush()
        return IntegrationStatusResponse(
            provider=provider,
            is_connected=False,
            last_synced_at=None,
            error=None,
        )

    async def get_status(self, provider: str) -> IntegrationStatusResponse:
        record = await self._repo.get_by_provider(provider)
        if record is None:
            entry = self._get_catalog_entry(provider)
            if entry is None:
                raise NotFoundError("Integration", provider)
            return IntegrationStatusResponse(
                provider=provider,
                is_connected=False,
                last_synced_at=None,
                error=None,
            )
        return IntegrationStatusResponse(
            provider=provider,
            is_connected=bool(record.is_active and record.credentials_encrypted),
            last_synced_at=record.last_synced_at.isoformat() if record.last_synced_at else None,
            error=None if record.is_active else "External validation pending",
        )
