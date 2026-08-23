"""Agent service layer."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ForbiddenError, NotFoundError
from app.models import Agent
from app.modules.agents.schemas import AgentCreateRequest, AgentDeployRequest, AgentResponse, AgentUpdateRequest
from app.repositories.agent import AgentRepository
from app.utils.pagination import build_paginated_response

VOICE_CONFIG_KEYS = (
    "speaking_style",
    "response_behavior",
    "interruption_sensitivity",
    "silence_timeout_seconds",
    "max_call_duration_seconds",
)


def merge_voice_operating_config(existing: dict | None, updates: dict) -> dict:
    merged = dict(existing or {})
    for key in VOICE_CONFIG_KEYS:
        if key in updates and updates[key] is not None:
            merged[key] = updates[key]
    extra = updates.get("operating_config")
    if isinstance(extra, dict):
        merged.update(extra)
    return merged


class AgentService:
    """Orchestrates AI voice agent CRUD and deployment configuration."""

    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._repo = AgentRepository(db, tenant_id)

    def _to_response(self, agent: Agent) -> AgentResponse:
        return AgentResponse.model_validate(agent)

    async def list_agents(self, page: int = 1, page_size: int = 20) -> dict:
        total = await self._repo.count()
        offset = (page - 1) * page_size
        agents = await self._repo.list_all(offset=offset, limit=page_size)
        items = [self._to_response(a) for a in agents]
        return build_paginated_response(items, total, page, page_size)

    async def create_agent(self, data: AgentCreateRequest) -> AgentResponse:
        count = await self._repo.count()
        if count >= settings.MAX_AGENTS_PER_TENANT:
            raise ForbiddenError(f"Maximum of {settings.MAX_AGENTS_PER_TENANT} agents per organization")
        agent = Agent(
            tenant_id=self._tenant_id,
            name=data.name,
            description=data.description,
            voice_id=data.voice_id,
            system_prompt=data.system_prompt,
            status="draft",
            is_active=False,
            display_name=data.display_name,
            language=data.language or "en",
            personality=data.personality,
            greeting=data.greeting,
            closing_behavior=data.closing_behavior,
            conversation_style=data.conversation_style or data.speaking_style,
            business_rules=data.business_rules,
            operating_config=merge_voice_operating_config(
                data.operating_config,
                data.model_dump(exclude_unset=True),
            )
            or None,
            capabilities=data.capabilities,
            supported_languages=data.supported_languages,
            knowledge_domains=data.knowledge_domains,
            max_concurrency=data.max_concurrency or 1,
            availability=data.availability or "available",
            routing_priority=data.routing_priority if data.routing_priority is not None else 50,
        )
        created = await self._repo.create(agent)
        from app.modules.campaigns.service import CampaignService
        from app.modules.workforce.capabilities import normalize_capabilities
        from app.repositories.workforce import AgentCapabilityRepository

        await CampaignService(self._db, self._tenant_id)._ensure_default_tools(created.id)
        if data.capabilities:
            await AgentCapabilityRepository(self._db, self._tenant_id).replace_for_agent(
                created.id, normalize_capabilities(data.capabilities)
            )
        return self._to_response(created)

    async def get_agent(self, agent_id: UUID) -> AgentResponse:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        return self._to_response(agent)

    async def update_agent(self, agent_id: UUID, data: AgentUpdateRequest) -> AgentResponse:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        updates = data.model_dump(exclude_unset=True)
        voice_updates = {key: updates.pop(key) for key in list(VOICE_CONFIG_KEYS) if key in updates}
        if voice_updates or "operating_config" in updates:
            updates["operating_config"] = merge_voice_operating_config(
                agent.operating_config,
                {**voice_updates, "operating_config": updates.get("operating_config")},
            )
        if "speaking_style" in voice_updates and "conversation_style" not in updates:
            updates["conversation_style"] = voice_updates["speaking_style"]
        await self._repo.update_fields(agent, **updates)
        if "capabilities" in data.model_dump(exclude_unset=True):
            from app.modules.workforce.capabilities import normalize_capabilities
            from app.repositories.workforce import AgentCapabilityRepository

            await AgentCapabilityRepository(self._db, self._tenant_id).replace_for_agent(
                agent.id, normalize_capabilities(agent.capabilities)
            )
        return self._to_response(agent)

    async def delete_agent(self, agent_id: UUID) -> None:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        await self._repo.delete(agent)

    async def deploy_agent(self, agent_id: UUID, data: AgentDeployRequest | None = None) -> dict:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))

        from app.modules.telephony.factory import get_telephony_provider

        telephony = get_telephony_provider()
        phone_number = data.phone_number if data else None

        agent.status = "deployed" if telephony.is_configured() else "pending_telephony"
        agent.is_active = True
        if phone_number:
            agent.phone_number = phone_number
        elif not agent.phone_number and settings.TWILIO_PHONE_NUMBER:
            agent.phone_number = settings.TWILIO_PHONE_NUMBER
        if agent.published_snapshot is None:
            agent.published_snapshot = {
                "name": agent.name,
                "display_name": agent.display_name,
                "voice_id": agent.voice_id,
                "system_prompt": agent.system_prompt,
                "greeting": agent.greeting,
                "personality": agent.personality,
                "closing_behavior": agent.closing_behavior,
                "language": agent.language,
                "business_rules": agent.business_rules,
            }
            agent.published_at = datetime.now(UTC)

        await self._db.flush()
        await self._db.refresh(agent)

        from app.modules.campaigns.events import emit_campaign_event
        from app.repositories.campaign import CampaignAssignmentRepository

        assignments = await CampaignAssignmentRepository(self._db, self._tenant_id).list_for_agent(agent.id)
        for assignment in assignments:
            await emit_campaign_event(
                self._db,
                tenant_id=self._tenant_id,
                campaign_id=assignment.campaign_id,
                event_type="agent.deployed",
                payload={"agent_id": str(agent.id)},
            )

        telephony_status = "configured" if telephony.is_configured() else "not_configured"
        message = (
            "Agent deployed and active for telephony."
            if telephony.is_configured()
            else "Agent saved as pending_telephony. Configure Twilio credentials to place or receive calls."
        )
        return {
            "agent": self._to_response(agent).model_dump(),
            "message": message,
            "phone_number": agent.phone_number,
            "telephony_status": telephony_status,
            "telephony_provider": telephony.provider_name,
        }

    async def set_active(self, agent_id: UUID, is_active: bool) -> AgentResponse:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        agent.is_active = is_active
        if is_active and agent.status in {"draft", "paused"}:
            agent.status = "deployed"
        if not is_active and agent.status in {"active", "deployed"}:
            agent.status = "paused"
        await self._db.flush()
        await self._db.refresh(agent)
        return self._to_response(agent)

    async def publish_agent(self, agent_id: UUID) -> AgentResponse:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        snapshot = {
            "name": agent.name,
            "display_name": agent.display_name,
            "voice_id": agent.voice_id,
            "system_prompt": agent.system_prompt,
            "greeting": agent.greeting,
            "personality": agent.personality,
            "closing_behavior": agent.closing_behavior,
            "language": agent.language,
            "business_rules": agent.business_rules,
            "operating_config": agent.operating_config,
            "conversation_style": agent.conversation_style,
        }
        agent.published_snapshot = snapshot
        agent.published_at = datetime.now(UTC)
        if agent.status in {"draft", "testing"}:
            agent.status = "published"
        from app.modules.reliability.service import ReliabilityService

        await ReliabilityService(self._db, self._tenant_id).publish_agent_version(agent, snapshot)
        await self._db.flush()
        await self._db.refresh(agent)
        return self._to_response(agent)

    async def pause_agent(self, agent_id: UUID) -> AgentResponse:
        agent = await self._repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        agent.status = "paused"
        agent.is_active = False
        from app.modules.campaigns.events import emit_campaign_event
        from app.repositories.campaign import CampaignAssignmentRepository

        assignments = await CampaignAssignmentRepository(self._db, self._tenant_id).list_for_agent(agent.id)
        for assignment in assignments:
            await emit_campaign_event(
                self._db,
                tenant_id=self._tenant_id,
                campaign_id=assignment.campaign_id,
                event_type="agent.paused",
                payload={"agent_id": str(agent.id)},
            )
        await self._db.flush()
        await self._db.refresh(agent)
        return self._to_response(agent)
