"""Campaign, assignment, knowledge, contact, queue, and analytics services."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, ForbiddenError, NotFoundError
from app.models import (
    Agent,
    AgentTool,
    Call,
    CallIntelligence,
    Campaign,
    CampaignAgentAssignment,
    CampaignCallSettings,
    CampaignContact,
    CampaignKnowledgeLink,
    CampaignPhoneNumber,
)
from app.modules.campaigns.catalog import (
    CAMPAIGN_MODES,
    DEFAULT_ENABLED_TOOLS,
    DEFAULT_GUARDRAILS,
    DEFAULT_RETRY_CONFIG,
    DEFAULT_SCHEDULE_CONFIG,
    catalog_public,
    get_tool_definition,
)
from app.modules.campaigns.contacts_csv import parse_contacts_csv
from app.modules.campaigns.dispositions import DEFAULT_DISPOSITIONS
from app.modules.campaigns.events import emit_campaign_event
from app.modules.campaigns.queue import campaign_in_window, inflight_count, queue_pending_contacts
from app.modules.campaigns.schemas import (
    AgentPerformanceResponse,
    CampaignAnalyticsResponse,
    CampaignAssignmentRequest,
    CampaignAssignmentResponse,
    CampaignCallSettingsRequest,
    CampaignCallSettingsResponse,
    CampaignContactCreateRequest,
    CampaignContactImportResponse,
    CampaignContactResponse,
    CampaignContactUpdateRequest,
    CampaignCreateRequest,
    CampaignKnowledgeRequest,
    CampaignKnowledgeResponse,
    CampaignLiveStatusResponse,
    CampaignOutboundRequest,
    CampaignPhoneNumberRequest,
    CampaignPhoneNumberResponse,
    CampaignResponse,
    CampaignScheduleRequest,
    CampaignUpdateRequest,
    LiveCallMonitorResponse,
    WorkforceAnalyticsResponse,
)
from app.modules.campaigns.state import (
    CONTACT_STATUSES,
    OPERATIONAL_STATUSES,
    is_operational,
    mode_for_type,
    normalize_campaign_type,
    validate_transition,
)
from app.modules.calls.schemas import CallResponse, OutboundCallRequest
from app.modules.calls.service import CallService
from app.modules.crm.phone import normalize_phone
from app.repositories.agent import AgentRepository
from app.repositories.call import CallRepository
from app.repositories.campaign import (
    AgentToolRepository,
    CampaignAssignmentRepository,
    CampaignCallSettingsRepository,
    CampaignContactRepository,
    CampaignEventRepository,
    CampaignKnowledgeRepository,
    CampaignPhoneNumberRepository,
    CampaignRepository,
    CampaignStatisticsRepository,
)
from app.repositories.document import DocumentRepository
from app.utils.pagination import build_paginated_response

ELIGIBLE_STATUSES = ("completed",)


class CampaignService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._repo = CampaignRepository(db, tenant_id)
        self._assignments = CampaignAssignmentRepository(db, tenant_id)
        self._knowledge = CampaignKnowledgeRepository(db, tenant_id)
        self._settings = CampaignCallSettingsRepository(db, tenant_id)
        self._contacts = CampaignContactRepository(db, tenant_id)
        self._phones = CampaignPhoneNumberRepository(db, tenant_id)
        self._events = CampaignEventRepository(db, tenant_id)
        self._stats = CampaignStatisticsRepository(db, tenant_id)
        self._agents = AgentRepository(db, tenant_id)
        self._documents = DocumentRepository(db, tenant_id)
        self._tools = AgentToolRepository(db, tenant_id)
        self._calls = CallRepository(db, tenant_id)

    def _to_response(self, campaign: Campaign) -> CampaignResponse:
        return CampaignResponse.model_validate(campaign)

    async def list_campaigns(self, page: int = 1, page_size: int = 20) -> dict:
        total = await self._repo.count()
        offset = (page - 1) * page_size
        items = [self._to_response(item) for item in await self._repo.list_all(offset=offset, limit=page_size)]
        return build_paginated_response(items, total, page, page_size)

    async def create_campaign(self, data: CampaignCreateRequest) -> CampaignResponse:
        campaign_type = normalize_campaign_type(data.campaign_type, data.mode)
        mode = mode_for_type(campaign_type)
        if data.mode and data.mode not in CAMPAIGN_MODES:
            raise ConflictError(f"mode must be one of: {', '.join(CAMPAIGN_MODES)}")
        if data.agent_id is not None:
            agent = await self._agents.get_by_id(data.agent_id)
            if agent is None:
                raise NotFoundError("Agent", str(data.agent_id))
        campaign = Campaign(
            tenant_id=self._tenant_id,
            name=data.name,
            description=data.description,
            industry=data.industry,
            country=data.country,
            region=data.region,
            language=data.language,
            timezone=data.timezone,
            mode=mode,
            campaign_type=campaign_type,
            status="draft",
            agent_id=data.agent_id,
            business_rules=data.business_rules,
            operating_hours=data.operating_hours,
            fallback_enabled=bool(data.fallback_enabled),
            fallback_policy=data.fallback_policy,
            max_concurrent_calls=data.max_concurrent_calls,
            schedule_config=data.schedule_config or DEFAULT_SCHEDULE_CONFIG,
            retry_config=data.retry_config or DEFAULT_RETRY_CONFIG,
            disposition_config=data.disposition_config or {"dispositions": list(DEFAULT_DISPOSITIONS)},
            guardrail_config=data.guardrail_config or DEFAULT_GUARDRAILS,
            allowed_tools=data.allowed_tools,
            max_call_seconds=data.max_call_seconds,
            scheduled_start=data.scheduled_start,
            scheduled_end=data.scheduled_end,
            experiment_config=data.experiment_config,
            optimization_policy=data.optimization_policy,
        )
        try:
            created = await self._repo.create(campaign)
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("A campaign with this name already exists") from exc
        if data.agent_id:
            await self.assign_agent(created.id, CampaignAssignmentRequest(agent_id=data.agent_id, is_primary=True))
            created = await self._repo.get_by_id(created.id) or created
        settings = CampaignCallSettings(tenant_id=self._tenant_id, campaign_id=created.id)
        await self._settings.create(settings)
        await emit_campaign_event(
            self._db,
            tenant_id=self._tenant_id,
            campaign_id=created.id,
            event_type="campaign.created",
            payload={"name": created.name, "campaign_type": created.campaign_type},
            dedup_key=f"campaign-created:{created.id}",
        )
        return self._to_response(created)

    async def get_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        return self._to_response(campaign)

    async def update_campaign(self, campaign_id: UUID, data: CampaignUpdateRequest) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        updates = data.model_dump(exclude_unset=True)
        if "mode" in updates or "campaign_type" in updates:
            campaign_type = normalize_campaign_type(
                updates.get("campaign_type"), updates.get("mode") or campaign.mode
            )
            updates["campaign_type"] = campaign_type
            updates["mode"] = mode_for_type(campaign_type)
        if "agent_id" in updates and updates["agent_id"] is not None:
            agent = await self._agents.get_by_id(updates["agent_id"])
            if agent is None:
                raise NotFoundError("Agent", str(updates["agent_id"]))
        try:
            for key, value in updates.items():
                setattr(campaign, key, value)
            await self._db.flush()
            await self._db.refresh(campaign)
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("A campaign with this name already exists") from exc
        return self._to_response(campaign)

    async def delete_campaign(self, campaign_id: UUID) -> None:
        campaign = await self._require(campaign_id)
        if is_operational(campaign.status):
            raise ConflictError("Pause or archive a running campaign before deleting it")
        await self._repo.delete(campaign)

    async def set_status(self, campaign_id: UUID, status: str) -> CampaignResponse:
        mapping = {"active": "running", "activate": "running"}
        target = mapping.get(status, status)
        if target == "running":
            return await self.start_campaign(campaign_id)
        if target == "paused":
            return await self.pause_campaign(campaign_id)
        if target == "ready":
            return await self.mark_ready(campaign_id)
        if target == "archived":
            return await self.archive_campaign(campaign_id)
        if target == "completed":
            return await self._transition(campaign_id, "completed", "campaign.completed")
        campaign = await self._require(campaign_id)
        validate_transition(campaign.status, target)
        campaign.status = target
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def mark_ready(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if campaign.status == "ready":
            return self._to_response(campaign)
        assignments = await self._assignments.list_for_campaign(campaign_id)
        if not assignments and campaign.agent_id is None:
            raise ConflictError("Assign an AI agent before marking a campaign ready")
        validate_transition(campaign.status, "ready")
        campaign.status = "ready"
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def start_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if is_operational(campaign.status):
            return self._to_response(campaign)
        assignments = await self._assignments.list_for_campaign(campaign_id)
        if not assignments and campaign.agent_id is None:
            raise ConflictError("Assign an AI agent before starting a campaign")
        if campaign.status == "draft":
            validate_transition(campaign.status, "ready")
            campaign.status = "ready"
        validate_transition(campaign.status, "running")
        if campaign.agent_id:
            agent = await self._agents.get_by_id(campaign.agent_id)
            if agent is not None:
                campaign.agent_snapshot = self._agent_snapshot(agent)
        campaign.status = "running"
        campaign.started_at = campaign.started_at or datetime.now(UTC)
        queued = await queue_pending_contacts(self._db, campaign.id)
        await emit_campaign_event(
            self._db,
            tenant_id=self._tenant_id,
            campaign_id=campaign.id,
            event_type="campaign.started",
            payload={"queued_contacts": queued},
            dedup_key=f"campaign-started:{campaign.id}:{int(campaign.started_at.timestamp())}",
        )
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def pause_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if campaign.status == "paused":
            return self._to_response(campaign)
        validate_transition(campaign.status, "paused")
        campaign.status = "paused"
        await emit_campaign_event(
            self._db,
            tenant_id=self._tenant_id,
            campaign_id=campaign.id,
            event_type="campaign.paused",
            payload={},
        )
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def resume_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if is_operational(campaign.status):
            return self._to_response(campaign)
        validate_transition(campaign.status, "running")
        campaign.status = "running"
        await emit_campaign_event(
            self._db,
            tenant_id=self._tenant_id,
            campaign_id=campaign.id,
            event_type="campaign.resumed",
            payload={},
        )
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def schedule_campaign(
        self, campaign_id: UUID, data: CampaignScheduleRequest
    ) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if campaign.status == "draft":
            await self.mark_ready(campaign_id)
            campaign = await self._require(campaign_id)
        validate_transition(campaign.status, "scheduled")
        if data.scheduled_start is not None:
            campaign.scheduled_start = data.scheduled_start
        if data.scheduled_end is not None:
            campaign.scheduled_end = data.scheduled_end
        if data.timezone is not None:
            campaign.timezone = data.timezone
        if data.schedule_config is not None:
            campaign.schedule_config = data.schedule_config
        campaign.status = "scheduled"
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def archive_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if campaign.status == "archived":
            return self._to_response(campaign)
        if is_operational(campaign.status):
            validate_transition(campaign.status, "paused")
            campaign.status = "paused"
        validate_transition(campaign.status, "archived")
        campaign.status = "archived"
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    async def _transition(self, campaign_id: UUID, target: str, event_type: str) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        if campaign.status == target:
            return self._to_response(campaign)
        validate_transition(campaign.status, target)
        campaign.status = target
        if target == "completed":
            campaign.completed_at = datetime.now(UTC)
        await emit_campaign_event(
            self._db,
            tenant_id=self._tenant_id,
            campaign_id=campaign.id,
            event_type=event_type,
            payload={"status": target},
        )
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

    def _agent_snapshot(self, agent: Agent) -> dict:
        return {
            "id": str(agent.id),
            "name": agent.name,
            "display_name": agent.display_name,
            "voice_id": agent.voice_id,
            "system_prompt": agent.system_prompt,
            "greeting": agent.greeting,
            "personality": agent.personality,
            "closing_behavior": agent.closing_behavior,
            "language": agent.language,
            "conversation_style": agent.conversation_style,
            "business_rules": agent.business_rules,
            "operating_config": agent.operating_config,
            "published_at": datetime.now(UTC).isoformat(),
        }

    async def assign_agent(
        self, campaign_id: UUID, data: CampaignAssignmentRequest
    ) -> CampaignAssignmentResponse:
        campaign = await self._require(campaign_id)
        agent = await self._agents.get_by_id(data.agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(data.agent_id))
        existing = await self._assignments.get_assignment(campaign_id, data.agent_id)
        if existing:
            existing.is_primary = data.is_primary
            await self._db.flush()
            if data.is_primary:
                campaign.agent_id = agent.id
                await self._db.flush()
            return CampaignAssignmentResponse.model_validate(existing)
        assignment = CampaignAgentAssignment(
            tenant_id=self._tenant_id,
            campaign_id=campaign_id,
            agent_id=data.agent_id,
            is_primary=data.is_primary,
        )
        created = await self._assignments.create(assignment)
        if data.is_primary or campaign.agent_id is None:
            campaign.agent_id = agent.id
            await self._db.flush()
        await self._ensure_default_tools(agent.id)
        return CampaignAssignmentResponse.model_validate(created)

    async def unassign_agent(self, campaign_id: UUID, agent_id: UUID) -> None:
        campaign = await self._require(campaign_id)
        existing = await self._assignments.get_assignment(campaign_id, agent_id)
        if existing is None:
            raise NotFoundError("CampaignAgentAssignment", f"{campaign_id}:{agent_id}")
        await self._assignments.delete(existing)
        if campaign.agent_id == agent_id:
            remaining = await self._assignments.list_for_campaign(campaign_id)
            campaign.agent_id = remaining[0].agent_id if remaining else None
            await self._db.flush()

    async def list_assignments(self, campaign_id: UUID) -> list[CampaignAssignmentResponse]:
        await self._require(campaign_id)
        rows = await self._assignments.list_for_campaign(campaign_id)
        return [CampaignAssignmentResponse.model_validate(row) for row in rows]

    async def assign_knowledge(
        self, campaign_id: UUID, data: CampaignKnowledgeRequest
    ) -> CampaignKnowledgeResponse:
        await self._require(campaign_id)
        document = await self._documents.get_by_id(data.document_id)
        if document is None:
            raise NotFoundError("Document", str(data.document_id))
        existing = await self._knowledge.get_link(campaign_id, data.document_id)
        if existing:
            return CampaignKnowledgeResponse.model_validate(existing)
        link = CampaignKnowledgeLink(
            tenant_id=self._tenant_id,
            campaign_id=campaign_id,
            document_id=data.document_id,
        )
        created = await self._knowledge.create(link)
        return CampaignKnowledgeResponse.model_validate(created)

    async def unassign_knowledge(self, campaign_id: UUID, document_id: UUID) -> None:
        await self._require(campaign_id)
        existing = await self._knowledge.get_link(campaign_id, document_id)
        if existing is None:
            raise NotFoundError("CampaignKnowledgeLink", str(document_id))
        await self._knowledge.delete(existing)

    async def list_knowledge(self, campaign_id: UUID) -> list[CampaignKnowledgeResponse]:
        await self._require(campaign_id)
        return [
            CampaignKnowledgeResponse.model_validate(row)
            for row in await self._knowledge.list_for_campaign(campaign_id)
        ]

    async def get_call_settings(self, campaign_id: UUID) -> CampaignCallSettingsResponse:
        await self._require(campaign_id)
        settings = await self._settings.get_for_campaign(campaign_id)
        if settings is None:
            settings = await self._settings.create(
                CampaignCallSettings(tenant_id=self._tenant_id, campaign_id=campaign_id)
            )
        return CampaignCallSettingsResponse.model_validate(settings)

    async def update_call_settings(
        self, campaign_id: UUID, data: CampaignCallSettingsRequest
    ) -> CampaignCallSettingsResponse:
        await self._require(campaign_id)
        settings = await self._settings.get_for_campaign(campaign_id)
        if settings is None:
            settings = await self._settings.create(
                CampaignCallSettings(tenant_id=self._tenant_id, campaign_id=campaign_id)
            )
        updates = data.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(settings, key, value)
        await self._db.flush()
        await self._db.refresh(settings)
        return CampaignCallSettingsResponse.model_validate(settings)

    async def list_contacts(self, campaign_id: UUID, page: int = 1, page_size: int = 50) -> dict:
        await self._require(campaign_id)
        total = await self._contacts.count_for_campaign(campaign_id)
        offset = (page - 1) * page_size
        items = [
            CampaignContactResponse.model_validate(row)
            for row in await self._contacts.list_for_campaign(campaign_id, offset=offset, limit=page_size)
        ]
        return build_paginated_response(items, total, page, page_size)

    async def create_contact(
        self, campaign_id: UUID, data: CampaignContactCreateRequest
    ) -> CampaignContactResponse:
        campaign = await self._require(campaign_id)
        phone = normalize_phone(data.phone_number)
        if not phone:
            raise ConflictError("A valid phone number is required")
        existing = await self._contacts.get_by_phone(campaign_id, phone)
        if existing is not None:
            raise ConflictError("This phone number is already on the campaign")
        contact = CampaignContact(
            tenant_id=self._tenant_id,
            campaign_id=campaign_id,
            name=data.name,
            phone_number=phone,
            email=data.email,
            crm_external_id=data.crm_external_id,
            notes=data.notes,
            status="queued" if is_operational(campaign.status) else "pending",
        )
        try:
            created = await self._contacts.create(contact)
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("This phone number is already on the campaign") from exc
        return CampaignContactResponse.model_validate(created)

    async def import_contacts(self, campaign_id: UUID, csv_text: str | bytes) -> CampaignContactImportResponse:
        campaign = await self._require(campaign_id)
        parsed = parse_contacts_csv(csv_text)
        created = 0
        duplicates = 0
        invalid = 0
        errors: list[str] = []
        for row in parsed:
            if row.get("error"):
                invalid += 1
                errors.append("invalid_phone")
                continue
            phone = row["phone_number"]
            existing = await self._contacts.get_by_phone(campaign_id, phone)
            if existing is not None:
                duplicates += 1
                continue
            contact = CampaignContact(
                tenant_id=self._tenant_id,
                campaign_id=campaign_id,
                name=row.get("name"),
                phone_number=phone,
                email=row.get("email"),
                crm_external_id=row.get("crm_external_id"),
                notes=row.get("notes"),
                status="queued" if is_operational(campaign.status) else "pending",
            )
            try:
                await self._contacts.create(contact)
                created += 1
            except IntegrityError:
                await self._db.rollback()
                duplicates += 1
        return CampaignContactImportResponse(
            created=created, duplicates=duplicates, invalid=invalid, errors=errors[:20]
        )

    async def retry_contact(self, campaign_id: UUID, contact_id: UUID) -> CampaignContactResponse:
        await self._require(campaign_id)
        contact = await self._contacts.get_by_id(contact_id)
        if contact is None or contact.campaign_id != campaign_id:
            raise NotFoundError("CampaignContact", str(contact_id))
        if contact.status == "calling":
            raise ConflictError("Contact already has an in-progress attempt")
        if contact.status == "opted_out":
            raise ConflictError("Opted-out contacts cannot be retried")
        contact.status = "queued"
        contact.next_retry_at = datetime.now(UTC)
        await self._db.flush()
        await self._db.refresh(contact)
        return CampaignContactResponse.model_validate(contact)

    async def update_contact(
        self, campaign_id: UUID, contact_id: UUID, data: CampaignContactUpdateRequest
    ) -> CampaignContactResponse:
        await self._require(campaign_id)
        contact = await self._contacts.get_by_id(contact_id)
        if contact is None or contact.campaign_id != campaign_id:
            raise NotFoundError("CampaignContact", str(contact_id))
        updates = data.model_dump(exclude_unset=True)
        if "phone_number" in updates and updates["phone_number"]:
            updates["phone_number"] = normalize_phone(updates["phone_number"])
        if "status" in updates and updates["status"] not in CONTACT_STATUSES:
            raise ConflictError(f"status must be one of: {', '.join(CONTACT_STATUSES)}")
        for key, value in updates.items():
            setattr(contact, key, value)
        await self._db.flush()
        await self._db.refresh(contact)
        return CampaignContactResponse.model_validate(contact)

    async def delete_contact(self, campaign_id: UUID, contact_id: UUID) -> None:
        await self._require(campaign_id)
        contact = await self._contacts.get_by_id(contact_id)
        if contact is None or contact.campaign_id != campaign_id:
            raise NotFoundError("CampaignContact", str(contact_id))
        await self._contacts.delete(contact)

    async def list_campaign_calls(self, campaign_id: UUID, page: int = 1, page_size: int = 20) -> dict:
        await self._require(campaign_id)
        query = select(func.count(Call.id)).where(
            Call.tenant_id == self._tenant_id,
            Call.campaign_id == campaign_id,
            Call.is_practice.is_(False),
        )
        scoped_total = int((await self._db.execute(query)).scalar_one() or 0)
        offset = (page - 1) * page_size
        rows = await self._db.execute(
            select(Call)
            .where(
                Call.tenant_id == self._tenant_id,
                Call.campaign_id == campaign_id,
                Call.is_practice.is_(False),
            )
            .order_by(Call.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = [CallResponse.model_validate(call) for call in rows.scalars().all()]
        return build_paginated_response(items, scoped_total, page, page_size)

    async def initiate_outbound(
        self, campaign_id: UUID, data: CampaignOutboundRequest
    ) -> CallResponse:
        campaign = await self._require(campaign_id)
        if not is_operational(campaign.status):
            raise ForbiddenError("Campaign must be running to place outbound calls")
        if (campaign.campaign_type or campaign.mode) == "inbound":
            raise ForbiddenError("This campaign is inbound-only")
        agent_id = data.agent_id or campaign.agent_id
        if agent_id is None:
            raise ConflictError("Assign an agent before placing campaign calls")
        phone = data.phone_number
        contact = None
        if data.contact_id:
            contact = await self._contacts.get_by_id(data.contact_id)
            if contact is None or contact.campaign_id != campaign_id:
                raise NotFoundError("CampaignContact", str(data.contact_id))
            phone = phone or contact.phone_number
        if not phone:
            raise ConflictError("phone_number or contact_id is required")
        call = await CallService(self._db, self._tenant_id).initiate_outbound(
            OutboundCallRequest(
                agent_id=agent_id,
                phone_number=phone,
                metadata={"campaign_id": str(campaign_id), **(data.metadata or {})},
            )
        )
        stored = await self._calls.get_by_id(call.id)
        if stored is not None:
            stored.campaign_id = campaign_id
            stored.contact_id = contact.id if contact else None
            await self._db.flush()
            await self._db.refresh(stored)
            from app.modules.calls.events import emit_call_event

            await emit_call_event(
                self._db,
                tenant_id=self._tenant_id,
                call_id=stored.id,
                event_type="campaign.call.started",
                payload={"campaign_id": str(campaign_id), "agent_id": str(agent_id)},
            )
            return CallResponse.model_validate(stored)
        return call

    async def campaign_analytics(self, campaign_id: UUID) -> CampaignAnalyticsResponse:
        campaign = await self._require(campaign_id)
        stats = await self._resolution_counts(campaign_id=campaign_id)
        contacts = await self._contacts.count_for_campaign(campaign_id)
        knowledge = len(await self._knowledge.list_for_campaign(campaign_id))
        stored = await self._stats.get_for_campaign(campaign_id)
        total = stored.total_calls if stored else 0
        attempted = stored.attempted_calls if stored else 0
        answered = stored.answered_calls if stored else 0
        completed = stored.completed_calls if stored else stats["eligible"]
        failed = stored.failed_calls if stored else 0
        no_answer = stored.no_answer_calls if stored else 0
        duration = stored.total_duration_seconds if stored else 0
        tool_attempts = stored.tool_attempts if stored else 0
        tool_successes = stored.tool_successes if stored else 0
        knowledge_retrievals = stored.knowledge_retrievals if stored else 0
        knowledge_hits = stored.knowledge_hits if stored else 0
        active = await inflight_count(campaign_id)
        hours = 0.0
        if campaign.started_at:
            start = campaign.started_at
            if start.tzinfo is None:
                start = start.replace(tzinfo=UTC)
            hours = max((datetime.now(UTC) - start).total_seconds() / 3600, 0.01)
        return CampaignAnalyticsResponse(
            campaign_id=campaign_id,
            eligible_completed_calls=stats["eligible"],
            autonomously_resolved=stats["autonomously_resolved"],
            unresolved=stats["unresolved"],
            exceptional_fallback=stats["exceptional_fallback"],
            autonomous_resolution_rate=stats["rate"],
            contact_count=contacts,
            knowledge_document_count=knowledge,
            total_calls=total,
            attempted_calls=attempted,
            answered_calls=answered,
            completed_calls=completed,
            failed_calls=failed,
            no_answer_calls=no_answer,
            no_answer_rate=round((no_answer / attempted) * 100, 2) if attempted else 0.0,
            answer_rate=round((answered / attempted) * 100, 2) if attempted else 0.0,
            completion_rate=round((completed / attempted) * 100, 2) if attempted else 0.0,
            average_duration=round(duration / completed, 2) if completed else 0.0,
            successful_outcomes=stored.successful_outcomes if stored else 0,
            failed_outcomes=stored.failed_outcomes if stored else 0,
            dispositions=dict(stored.dispositions or {}) if stored else {},
            calls_per_hour=round(attempted / hours, 2) if hours else 0.0,
            agent_utilization=round(
                min(100.0, (active / max(campaign.max_concurrent_calls, 1)) * 100), 2
            ),
            tool_success_rate=round((tool_successes / tool_attempts) * 100, 2) if tool_attempts else 0.0,
            knowledge_retrieval_success=(
                round((knowledge_hits / knowledge_retrievals) * 100, 2) if knowledge_retrievals else 0.0
            ),
            objective_completion=stored.objective_completions if stored else 0,
            active_calls=active,
        )

    async def workforce_analytics(self) -> WorkforceAnalyticsResponse:
        stats = await self._resolution_counts()
        campaign_count = await self._repo.count()
        active_campaigns = len(await self._repo.list_by_statuses(tuple(OPERATIONAL_STATUSES)))
        active_agents = len(await self._agents.list_active())
        return WorkforceAnalyticsResponse(
            eligible_completed_calls=stats["eligible"],
            autonomously_resolved=stats["autonomously_resolved"],
            unresolved=stats["unresolved"],
            exceptional_fallback=stats["exceptional_fallback"],
            customer_abandoned=stats["customer_abandoned"],
            technical_failure=stats["technical_failure"],
            provider_failure=stats["provider_failure"],
            autonomous_resolution_rate=stats["rate"],
            campaign_count=campaign_count,
            active_campaign_count=active_campaigns,
            active_agent_count=active_agents,
        )

    async def list_agent_tools(self, agent_id: UUID) -> list[dict]:
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        rows = {row.tool_id: row for row in await self._tools.list_for_agent(agent_id)}
        results = []
        for item in catalog_public():
            row = rows.get(item["id"])
            enabled = row.enabled if row else bool(item.get("default_enabled"))
            results.append(
                {
                    "id": row.id if row else None,
                    "tool_id": item["id"],
                    "name": item["name"],
                    "description": item["description"],
                    "category": item["category"],
                    "enabled": enabled,
                    "requires_configuration": item["requires_configuration"],
                    "configuration": row.configuration if row else None,
                    "executable": item["executable"],
                }
            )
        return results

    async def set_agent_tool(
        self, agent_id: UUID, tool_id: str, enabled: bool, configuration: dict | None = None
    ) -> dict:
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        definition = get_tool_definition(tool_id)
        if definition is None:
            raise NotFoundError("Tool", tool_id)
        row = await self._tools.get_for_agent_tool(agent_id, tool_id)
        if row is None:
            row = await self._tools.create(
                AgentTool(
                    tenant_id=self._tenant_id,
                    agent_id=agent_id,
                    tool_id=tool_id,
                    enabled=enabled,
                    configuration=configuration,
                )
            )
        else:
            row.enabled = enabled
            if configuration is not None:
                row.configuration = configuration
            await self._db.flush()
            await self._db.refresh(row)
        return {
            "id": row.id,
            "tool_id": row.tool_id,
            "name": definition["name"],
            "description": definition["description"],
            "category": definition["category"],
            "enabled": row.enabled,
            "requires_configuration": definition["requires_configuration"],
            "configuration": row.configuration,
            "executable": definition["executable"],
        }

    async def list_phone_numbers(self, campaign_id: UUID) -> list[CampaignPhoneNumberResponse]:
        await self._require(campaign_id)
        rows = await self._phones.list_for_campaign(campaign_id)
        return [CampaignPhoneNumberResponse.model_validate(row) for row in rows]

    async def add_phone_number(
        self, campaign_id: UUID, data: CampaignPhoneNumberRequest
    ) -> CampaignPhoneNumberResponse:
        await self._require(campaign_id)
        phone = normalize_phone(data.phone_number)
        if not phone:
            raise ConflictError("A valid phone number is required")
        taken = await self._db.execute(
            select(CampaignPhoneNumber.id).where(
                CampaignPhoneNumber.phone_number == phone,
                CampaignPhoneNumber.tenant_id != self._tenant_id,
            ).limit(1)
        )
        if taken.scalar_one_or_none() is not None:
            raise ConflictError("This phone number is already assigned")
        row = CampaignPhoneNumber(
            tenant_id=self._tenant_id,
            campaign_id=campaign_id,
            phone_number=phone,
            provider=data.provider,
            is_primary=data.is_primary,
        )
        try:
            created = await self._phones.create(row)
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("This phone number is already assigned") from exc
        if data.is_primary:
            settings = await self._settings.get_for_campaign(campaign_id)
            if settings:
                settings.phone_number = phone
                settings.provider = data.provider
                await self._db.flush()
        return CampaignPhoneNumberResponse.model_validate(created)

    async def remove_phone_number(self, campaign_id: UUID, phone_id: UUID) -> None:
        await self._require(campaign_id)
        row = await self._phones.get_by_id(phone_id)
        if row is None or row.campaign_id != campaign_id:
            raise NotFoundError("CampaignPhoneNumber", str(phone_id))
        await self._phones.delete(row)

    async def live_status(self, campaign_id: UUID) -> CampaignLiveStatusResponse:
        campaign = await self._require(campaign_id)
        return CampaignLiveStatusResponse(
            campaign_id=campaign.id,
            status=campaign.status,
            active_calls=await inflight_count(campaign.id),
            queued_contacts=await self._contacts.count_by_status(campaign_id, "queued")
            + await self._contacts.count_by_status(campaign_id, "pending")
            + await self._contacts.count_by_status(campaign_id, "retry_pending"),
            calling_contacts=await self._contacts.count_by_status(campaign_id, "calling"),
            completed_contacts=await self._contacts.count_by_status(campaign_id, "completed"),
            failed_contacts=await self._contacts.count_by_status(campaign_id, "failed"),
            within_calling_window=campaign_in_window(campaign),
            max_concurrent_calls=campaign.max_concurrent_calls,
        )

    async def list_events(self, campaign_id: UUID, limit: int = 50) -> list[dict]:
        await self._require(campaign_id)
        rows = await self._events.list_for_campaign(campaign_id, limit=limit)
        return [
            {
                "id": str(row.id),
                "event_type": row.event_type,
                "payload": row.payload,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]

    async def live_calls(self) -> list[LiveCallMonitorResponse]:
        rows = await self._db.execute(
            select(Call)
            .where(
                Call.tenant_id == self._tenant_id,
                Call.is_practice.is_(False),
                Call.status.in_(("initiated", "ringing", "in_progress", "queued", "initiating")),
            )
            .order_by(Call.created_at.desc())
            .limit(100)
        )
        results: list[LiveCallMonitorResponse] = []
        for call in rows.scalars().all():
            campaign = await self._repo.get_by_id(call.campaign_id) if call.campaign_id else None
            agent = await self._agents.get_by_id(call.agent_id)
            latest_tool = None
            from app.models import VoiceSession
            from app.repositories.campaign import AgentActionLogRepository

            recovery_status = None
            active_providers = None
            error_state = None
            latest_handoff_status = None
            routing_reason = None
            if call.id:
                logs = await AgentActionLogRepository(self._db, self._tenant_id).list_for_call(call.id, limit=1)
                if logs:
                    latest_tool = logs[0].tool_id if logs[0].status in {"ok", "pending"} else logs[0].status
                session = (
                    await self._db.execute(
                        select(VoiceSession).where(
                            VoiceSession.tenant_id == self._tenant_id,
                            VoiceSession.call_id == call.id,
                        )
                    )
                ).scalar_one_or_none()
                if session is not None:
                    recovery_status = session.recovery_status
                    active_providers = session.active_providers
                    error_state = session.error_state
            from app.models import AgentHandoff, RoutingDecision

            decision = (
                await self._db.execute(
                    select(RoutingDecision)
                    .where(
                        RoutingDecision.tenant_id == self._tenant_id,
                        RoutingDecision.call_id == call.id,
                    )
                    .order_by(RoutingDecision.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if decision is not None:
                routing_reason = decision.routing_reason
            handoff = (
                await self._db.execute(
                    select(AgentHandoff)
                    .where(
                        AgentHandoff.tenant_id == self._tenant_id,
                        AgentHandoff.call_id == call.id,
                    )
                    .order_by(AgentHandoff.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if handoff is not None:
                latest_handoff_status = handoff.status
            health = "healthy"
            if error_state:
                health = "degraded"
            if call.status == "failed":
                health = "failed"
            if recovery_status == "recovering":
                health = "recovering"
            results.append(
                LiveCallMonitorResponse(
                    id=call.id,
                    campaign_id=call.campaign_id,
                    campaign_name=campaign.name if campaign else None,
                    agent_id=call.agent_id,
                    agent_name=agent.name if agent else None,
                    status=call.status,
                    direction=call.direction,
                    duration_seconds=call.duration_seconds,
                    contact_id=call.contact_id,
                    phone_number=call.phone_number,
                    transcript=call.transcript,
                    current_action=latest_tool,
                    tool_status=latest_tool,
                    started_at=call.started_at,
                    conversation_state=call.conversation_state,
                    latest_event=call.conversation_state,
                    error_state=error_state,
                    agent_version_id=call.agent_version_id,
                    experiment_variant=call.experiment_variant,
                    recovery_status=recovery_status,
                    active_providers=active_providers,
                    call_health=health,
                    latest_handoff_status=latest_handoff_status,
                    routing_reason=routing_reason,
                )
            )
        return results

    async def agent_performance(self, agent_id: UUID) -> AgentPerformanceResponse:
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        filters = [
            Call.tenant_id == self._tenant_id,
            Call.agent_id == agent_id,
            Call.is_practice.is_(False),
            Call.status.in_(ELIGIBLE_STATUSES),
        ]
        calls = list((await self._db.execute(select(Call).where(*filters))).scalars().all())
        successful = sum(1 for c in calls if c.resolution_outcome == "autonomously_resolved")
        failed = sum(1 for c in calls if c.resolution_outcome != "autonomously_resolved")
        durations = [c.duration_seconds or 0 for c in calls]
        intel_rows = list(
            (
                await self._db.execute(
                    select(CallIntelligence).where(
                        CallIntelligence.tenant_id == self._tenant_id,
                        CallIntelligence.agent_id == agent_id,
                    )
                )
            ).scalars().all()
        )
        sentiments: dict[str, int] = {}
        terminations: dict[str, int] = {}
        unanswered = 0
        for row in intel_rows:
            label = row.overall_sentiment or "unknown"
            sentiments[label] = sentiments.get(label, 0) + 1
            if row.outcome in {"unresolved", "unknown"}:
                unanswered += 1
        for call in calls:
            reason = call.disposition or call.resolution_outcome or call.failure_reason or "unknown"
            terminations[str(reason)] = terminations.get(str(reason), 0) + 1
        from app.models import AgentActionLog

        tool_rows = list(
            (
                await self._db.execute(
                    select(AgentActionLog).where(
                        AgentActionLog.tenant_id == self._tenant_id,
                        AgentActionLog.agent_id == agent_id,
                    )
                )
            ).scalars().all()
        )
        tool_attempts = len(tool_rows)
        tool_ok = sum(1 for row in tool_rows if row.status == "ok" or row.verified)
        knowledge_attempts = [row for row in tool_rows if row.tool_id == "knowledge_search"]
        knowledge_ok = sum(1 for row in knowledge_attempts if row.status == "ok")
        failures = sorted(
            [{"reason": key, "count": value} for key, value in terminations.items()],
            key=lambda item: item["count"],
            reverse=True,
        )[:8]
        return AgentPerformanceResponse(
            agent_id=agent_id,
            successful_conversations=successful,
            failed_conversations=failed,
            objective_completion=successful,
            average_duration=round(sum(durations) / len(durations), 2) if durations else 0.0,
            tool_success_rate=round((tool_ok / tool_attempts) * 100, 2) if tool_attempts else 0.0,
            knowledge_retrieval_success=(
                round((knowledge_ok / len(knowledge_attempts)) * 100, 2) if knowledge_attempts else 0.0
            ),
            unanswered_questions=unanswered,
            common_failure_reasons=failures,
            sentiment_trends=sentiments,
            termination_reasons=terminations,
        )

    async def _ensure_default_tools(self, agent_id: UUID) -> None:
        existing = {row.tool_id for row in await self._tools.list_for_agent(agent_id)}
        for tool_id in DEFAULT_ENABLED_TOOLS:
            if tool_id in existing:
                continue
            await self._tools.create(
                AgentTool(
                    tenant_id=self._tenant_id,
                    agent_id=agent_id,
                    tool_id=tool_id,
                    enabled=True,
                )
            )

    async def _resolution_counts(self, campaign_id: UUID | None = None) -> dict:
        filters = [
            Call.tenant_id == self._tenant_id,
            Call.is_practice.is_(False),
            Call.status.in_(ELIGIBLE_STATUSES),
        ]
        if campaign_id is not None:
            filters.append(Call.campaign_id == campaign_id)

        eligible = int(
            (await self._db.execute(select(func.count(Call.id)).where(*filters))).scalar_one() or 0
        )

        async def _count(outcome: str) -> int:
            return int(
                (
                    await self._db.execute(
                        select(func.count(Call.id)).where(*filters, Call.resolution_outcome == outcome)
                    )
                ).scalar_one()
                or 0
            )

        resolved = await _count("autonomously_resolved")
        unresolved = await _count("unresolved")
        fallback = await _count("exceptional_fallback")
        abandoned = await _count("customer_abandoned")
        technical = await _count("technical_failure")
        provider = await _count("provider_failure")
        rate = round((resolved / eligible) * 100, 2) if eligible else 0.0
        return {
            "eligible": eligible,
            "autonomously_resolved": resolved,
            "unresolved": unresolved,
            "exceptional_fallback": fallback,
            "customer_abandoned": abandoned,
            "technical_failure": technical,
            "provider_failure": provider,
            "rate": rate,
        }

    async def _require(self, campaign_id: UUID) -> Campaign:
        campaign = await self._repo.get_by_id(campaign_id)
        if campaign is None:
            raise NotFoundError("Campaign", str(campaign_id))
        return campaign
