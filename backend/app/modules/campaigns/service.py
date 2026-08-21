"""Campaign, assignment, knowledge, contact, and analytics services."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, ForbiddenError, NotFoundError
from app.models import AgentTool, Call, Campaign, CampaignAgentAssignment, CampaignCallSettings, CampaignContact, CampaignKnowledgeLink
from app.modules.campaigns.catalog import CAMPAIGN_MODES, CAMPAIGN_STATUSES, DEFAULT_ENABLED_TOOLS, catalog_public, get_tool_definition
from app.modules.campaigns.schemas import (
    CampaignAnalyticsResponse,
    CampaignAssignmentRequest,
    CampaignAssignmentResponse,
    CampaignCallSettingsRequest,
    CampaignCallSettingsResponse,
    CampaignContactCreateRequest,
    CampaignContactResponse,
    CampaignContactUpdateRequest,
    CampaignCreateRequest,
    CampaignKnowledgeRequest,
    CampaignKnowledgeResponse,
    CampaignOutboundRequest,
    CampaignResponse,
    CampaignUpdateRequest,
    WorkforceAnalyticsResponse,
)
from app.modules.calls.schemas import CallResponse, OutboundCallRequest
from app.modules.calls.service import CallService
from app.repositories.agent import AgentRepository
from app.repositories.call import CallRepository
from app.repositories.campaign import (
    AgentToolRepository,
    CampaignAssignmentRepository,
    CampaignCallSettingsRepository,
    CampaignContactRepository,
    CampaignKnowledgeRepository,
    CampaignRepository,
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
        if data.mode not in CAMPAIGN_MODES:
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
            mode=data.mode,
            status="draft",
            agent_id=data.agent_id,
            business_rules=data.business_rules,
            operating_hours=data.operating_hours,
            fallback_enabled=bool(data.fallback_enabled),
            fallback_policy=data.fallback_policy,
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
        return self._to_response(created)

    async def get_campaign(self, campaign_id: UUID) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        return self._to_response(campaign)

    async def update_campaign(self, campaign_id: UUID, data: CampaignUpdateRequest) -> CampaignResponse:
        campaign = await self._require(campaign_id)
        updates = data.model_dump(exclude_unset=True)
        if "mode" in updates and updates["mode"] not in CAMPAIGN_MODES:
            raise ConflictError(f"mode must be one of: {', '.join(CAMPAIGN_MODES)}")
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
        if campaign.status == "active":
            raise ConflictError("Pause or archive an active campaign before deleting it")
        await self._repo.delete(campaign)

    async def set_status(self, campaign_id: UUID, status: str) -> CampaignResponse:
        if status not in CAMPAIGN_STATUSES:
            raise ConflictError(f"status must be one of: {', '.join(CAMPAIGN_STATUSES)}")
        campaign = await self._require(campaign_id)
        if status == "active":
            assignments = await self._assignments.list_for_campaign(campaign_id)
            if not assignments and campaign.agent_id is None:
                raise ConflictError("Assign an AI agent before activating a campaign")
        campaign.status = status
        await self._db.flush()
        await self._db.refresh(campaign)
        return self._to_response(campaign)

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
        await self._require(campaign_id)
        contact = CampaignContact(
            tenant_id=self._tenant_id,
            campaign_id=campaign_id,
            name=data.name,
            phone_number=data.phone_number,
            email=data.email,
            crm_external_id=data.crm_external_id,
            notes=data.notes,
            status="pending",
        )
        try:
            created = await self._contacts.create(contact)
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("This phone number is already on the campaign") from exc
        return CampaignContactResponse.model_validate(created)

    async def update_contact(
        self, campaign_id: UUID, contact_id: UUID, data: CampaignContactUpdateRequest
    ) -> CampaignContactResponse:
        await self._require(campaign_id)
        contact = await self._contacts.get_by_id(contact_id)
        if contact is None or contact.campaign_id != campaign_id:
            raise NotFoundError("CampaignContact", str(contact_id))
        updates = data.model_dump(exclude_unset=True)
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
        if campaign.status != "active":
            raise ForbiddenError("Campaign must be active to place outbound calls")
        if campaign.mode == "inbound":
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
        await self._require(campaign_id)
        stats = await self._resolution_counts(campaign_id=campaign_id)
        contacts = await self._contacts.count_for_campaign(campaign_id)
        knowledge = len(await self._knowledge.list_for_campaign(campaign_id))
        return CampaignAnalyticsResponse(
            campaign_id=campaign_id,
            eligible_completed_calls=stats["eligible"],
            autonomously_resolved=stats["autonomously_resolved"],
            unresolved=stats["unresolved"],
            exceptional_fallback=stats["exceptional_fallback"],
            autonomous_resolution_rate=stats["rate"],
            contact_count=contacts,
            knowledge_document_count=knowledge,
        )

    async def workforce_analytics(self) -> WorkforceAnalyticsResponse:
        stats = await self._resolution_counts()
        campaign_count = await self._repo.count()
        active_campaigns = len(await self._repo.list_by_status("active"))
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
