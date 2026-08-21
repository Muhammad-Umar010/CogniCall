"""CRM connection, OAuth completion, and contact/sync orchestration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ConflictError, NotFoundError
from app.models import CrmContactLink, CrmIntegration
from app.modules.crm.config import (
    CRM_PROVIDERS,
    is_encryption_configured,
    is_provider_configured,
)
from app.modules.crm.crypto import decrypt_secret, encrypt_secret
from app.modules.crm.oauth import consume_oauth_state, create_oauth_state
from app.modules.crm.phone import caller_phone, normalize_phone
from app.modules.crm.providers.base import CallActivityPayload, ContactMatch, TokenBundle
from app.modules.crm.providers.factory import get_crm_provider
from app.modules.crm.schemas import (
    CallCrmResponse,
    CrmConnectResponse,
    CrmContactResponse,
    CrmIntegrationResponse,
    CrmSyncJobResponse,
)
from app.repositories.call import CallRepository
from app.repositories.crm import (
    CrmContactLinkRepository,
    CrmIntegrationRepository,
    CrmSyncJobRepository,
)

PROVIDER_NAMES = {"hubspot": "HubSpot", "salesforce": "Salesforce"}


class CrmService:
    def __init__(self, db: AsyncSession, tenant_id: UUID, user_id: UUID | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user_id = user_id
        self._integrations = CrmIntegrationRepository(db, tenant_id)
        self._links = CrmContactLinkRepository(db, tenant_id)
        self._jobs = CrmSyncJobRepository(db, tenant_id)
        self._calls = CallRepository(db, tenant_id)

    async def list_integrations(self) -> list[CrmIntegrationResponse]:
        records = {item.provider: item for item in await self._integrations.list_all()}
        results: list[CrmIntegrationResponse] = []
        for provider in CRM_PROVIDERS:
            record = records.get(provider)
            results.append(self._to_integration_response(provider, record))
        return results

    async def start_oauth(self, provider: str) -> CrmConnectResponse:
        provider = provider.strip().lower()
        get_crm_provider(provider)
        if not is_encryption_configured() or not is_provider_configured(provider):
            return CrmConnectResponse(
                status="configuration_required",
                provider=provider,
                message="CRM OAuth credentials or encryption are not configured",
            )
        if self._user_id is None:
            raise ConflictError("Authenticated user is required to start OAuth")
        adapter = get_crm_provider(provider)
        state = await create_oauth_state(
            tenant_id=self._tenant_id,
            provider=provider,
            user_id=self._user_id,
        )
        return CrmConnectResponse(
            status="ready",
            provider=provider,
            authorization_url=adapter.authorization_url(state),
        )

    async def complete_oauth(self, provider: str, code: str, state: str) -> UUID:
        payload = await consume_oauth_state(state, provider)
        tenant_id = UUID(payload["tenant_id"])
        service = CrmService(self._db, tenant_id, UUID(payload["user_id"]))
        await service._store_oauth_tokens(provider, code)
        return tenant_id

    async def disconnect(self, provider: str) -> CrmIntegrationResponse:
        record = await self._integrations.get_by_provider(provider)
        if record is None:
            raise NotFoundError("CRM integration", provider)
        record.status = "disconnected"
        record.encrypted_access_token = None
        record.encrypted_refresh_token = None
        record.token_expires_at = None
        record.disconnected_at = datetime.now(UTC)
        await self._db.flush()
        return self._to_integration_response(provider, record)

    async def get_call_crm(self, call_id: UUID) -> CallCrmResponse:
        call = await self._calls.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        connected = [item.provider for item in await self._integrations.list_connected()]
        jobs = await self._jobs.list_for_call(call_id)
        records = {item.id: item for item in await self._integrations.list_all()}
        links = await self._links.get_for_call(call_id)
        links_by_integration = {link.crm_integration_id: link for link in links}
        responses: list[CrmSyncJobResponse] = []
        for job in jobs:
            integration = records.get(job.crm_integration_id)
            link = links_by_integration.get(job.crm_integration_id)
            responses.append(
                CrmSyncJobResponse(
                    id=job.id,
                    provider=integration.provider if integration else "unknown",
                    status=job.status,
                    attempts=job.attempts,
                    error_message=job.error_message,
                    provider_object_id=job.provider_object_id,
                    started_at=job.started_at,
                    completed_at=job.completed_at,
                    contact=CrmContactResponse(
                        phone_number=link.phone_number,
                        external_contact_id=link.external_contact_id,
                        external_contact_type=link.external_contact_type,
                        display_name=link.display_name,
                        source="local",
                    )
                    if link
                    else None,
                )
            )
        return CallCrmResponse(
            call_id=call_id,
            connected_providers=connected,
            jobs=responses,
        )

    async def ensure_access_token(self, record: CrmIntegration) -> tuple[str, dict]:
        if not record.encrypted_access_token:
            raise ConflictError("CRM integration is not connected")
        adapter = get_crm_provider(record.provider)
        config = dict(record.configuration or {})
        access = decrypt_secret(record.encrypted_access_token)
        expires = record.token_expires_at
        now = datetime.now(UTC)
        if (
            expires is not None
            and expires <= now + timedelta(seconds=60)
            and record.encrypted_refresh_token
        ):
            bundle = await adapter.refresh_access_token(
                decrypt_secret(record.encrypted_refresh_token)
            )
            await self._apply_token_bundle(record, bundle)
            access = bundle.access_token
            config.update(bundle.extra)
        return access, config

    async def match_or_create_contact(
        self,
        record: CrmIntegration,
        phone: str,
        *,
        call_id: UUID | None = None,
    ) -> ContactMatch | None:
        normalized = normalize_phone(phone)
        if not normalized:
            return None
        existing = await self._links.get_by_phone(record.id, normalized)
        if existing:
            if call_id and existing.call_id is None:
                existing.call_id = call_id
                await self._db.flush()
            return ContactMatch(
                external_id=existing.external_contact_id,
                contact_type=existing.external_contact_type,
                display_name=existing.display_name,
                phone_number=existing.phone_number,
            )
        access, extra = await self.ensure_access_token(record)
        adapter = get_crm_provider(record.provider)
        match = await adapter.search_contact(access, normalized, extra)
        source = "provider"
        if match is None:
            match = await adapter.search_lead(access, normalized, extra)
        created = False
        if match is None:
            config = dict(record.configuration or {})
            if config.get("create_contact_if_missing", True):
                match = await adapter.create_contact(access, normalized, extra)
                created = True
                source = "created"
            else:
                return None
        else:
            created = match.created
        link = CrmContactLink(
            tenant_id=self._tenant_id,
            crm_integration_id=record.id,
            call_id=call_id,
            phone_number=normalized,
            external_contact_id=match.external_id,
            external_contact_type=match.contact_type,
            display_name=match.display_name,
        )
        await self._links.create(link)
        match.created = created
        match.phone_number = normalized
        _ = source
        return match

    def activity_payload(self, call, agent_name: str | None, intelligence) -> CallActivityPayload:
        phone = caller_phone(
            direction=call.direction,
            phone_number=call.phone_number,
            from_number=call.from_number,
            to_number=call.to_number,
        )
        return CallActivityPayload(
            call_id=str(call.id),
            direction=call.direction,
            status=call.status,
            duration_seconds=call.duration_seconds,
            started_at=call.started_at.isoformat() if call.started_at else None,
            ended_at=call.ended_at.isoformat() if call.ended_at else None,
            agent_name=agent_name,
            phone_number=phone,
            summary=intelligence.summary if intelligence else None,
            outcome=intelligence.outcome if intelligence else None,
            intent=intelligence.primary_intent if intelligence else None,
            sentiment=intelligence.overall_sentiment if intelligence else None,
            short_summary=intelligence.short_summary if intelligence else None,
        )

    async def _store_oauth_tokens(self, provider: str, code: str) -> CrmIntegration:
        adapter = get_crm_provider(provider)
        bundle = await adapter.exchange_code(code)
        if not bundle.access_token:
            raise ConflictError("OAuth token exchange did not return an access token")
        record = await self._integrations.get_by_provider(provider)
        if record is None:
            record = CrmIntegration(
                tenant_id=self._tenant_id,
                provider=provider,
                status="connected",
            )
            await self._integrations.create(record)
        await self._apply_token_bundle(record, bundle)
        account = await adapter.get_account(bundle.access_token, bundle.extra)
        record.provider_account_id = account.account_id or record.provider_account_id
        record.status = "connected"
        record.connected_at = datetime.now(UTC)
        record.disconnected_at = None
        config = dict(record.configuration or {})
        config.update(bundle.extra)
        config.setdefault("create_contact_if_missing", True)
        record.configuration = config
        await self._db.flush()
        return record

    async def _apply_token_bundle(self, record: CrmIntegration, bundle: TokenBundle) -> None:
        record.encrypted_access_token = encrypt_secret(bundle.access_token)
        if bundle.refresh_token:
            record.encrypted_refresh_token = encrypt_secret(bundle.refresh_token)
        if bundle.expires_in:
            record.token_expires_at = datetime.now(UTC) + timedelta(seconds=int(bundle.expires_in))
        extra = dict(record.configuration or {})
        extra.update(bundle.extra)
        record.configuration = extra

    def _to_integration_response(
        self, provider: str, record: CrmIntegration | None
    ) -> CrmIntegrationResponse:
        configured = is_provider_configured(provider) and is_encryption_configured()
        connected = bool(record and record.status == "connected")
        config = dict(record.configuration or {}) if record else {}
        return CrmIntegrationResponse(
            id=record.id if record else None,
            provider=provider,
            name=PROVIDER_NAMES.get(provider, provider.title()),
            status=record.status if record else "disconnected",
            is_connected=connected,
            configuration_required=not configured,
            provider_account_id=record.provider_account_id if record else None,
            connected_at=record.connected_at if record else None,
            create_contact_if_missing=bool(config.get("create_contact_if_missing", True)),
        )

    def frontend_redirect(self, *, error: str | None = None, provider: str | None = None) -> str:
        base = settings.APP_URL.rstrip("/") + "/integrations"
        params: dict[str, str] = {}
        if error:
            params["crm"] = "error"
            params["message"] = error
        else:
            params["crm"] = "connected"
        if provider:
            params["provider"] = provider
        return f"{base}?{urlencode(params)}"
