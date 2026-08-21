"""Practice Lab — isolated from production calls and CRM writes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.core.exceptions.handlers import ConflictError, NotFoundError
from app.models import AgentEvaluation, AgentPracticeSession
from app.modules.campaigns.schemas import (
    AgentEvaluationResponse,
    PracticeSessionCreateRequest,
    PracticeSessionResponse,
    PracticeTurnRequest,
    PracticeTurnResponse,
)
from app.modules.campaigns.tools import build_agent_runtime
from app.repositories.agent import AgentRepository
from app.repositories.campaign import (
    AgentEvaluationRepository,
    CampaignRepository,
    PracticeSessionRepository,
)


class PracticeService:
    def __init__(self, db: AsyncSession, tenant_id: UUID, user_id: UUID | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user_id = user_id
        self._sessions = PracticeSessionRepository(db, tenant_id)
        self._evals = AgentEvaluationRepository(db, tenant_id)
        self._agents = AgentRepository(db, tenant_id)
        self._campaigns = CampaignRepository(db, tenant_id)
        self._ai = AIServicesClient()

    def _to_session(self, session: AgentPracticeSession) -> PracticeSessionResponse:
        return PracticeSessionResponse.model_validate(session)

    async def list_sessions(self) -> list[PracticeSessionResponse]:
        return [self._to_session(item) for item in await self._sessions.list_recent()]

    async def create_session(self, data: PracticeSessionCreateRequest) -> PracticeSessionResponse:
        agent = await self._agents.get_by_id(data.agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(data.agent_id))
        if data.campaign_id is not None:
            campaign = await self._campaigns.get_by_id(data.campaign_id)
            if campaign is None:
                raise NotFoundError("Campaign", str(data.campaign_id))
        session = AgentPracticeSession(
            tenant_id=self._tenant_id,
            agent_id=data.agent_id,
            campaign_id=data.campaign_id,
            created_by=self._user_id,
            status="active",
            transcript=[],
        )
        created = await self._sessions.create(session)
        return self._to_session(created)

    async def get_session(self, session_id: UUID) -> PracticeSessionResponse:
        session = await self._require(session_id)
        return self._to_session(session)

    async def end_session(self, session_id: UUID) -> PracticeSessionResponse:
        session = await self._require(session_id)
        session.status = "ended"
        session.ended_at = datetime.now(UTC)
        await self._db.flush()
        await self._db.refresh(session)
        return self._to_session(session)

    async def run_turn(self, session_id: UUID, data: PracticeTurnRequest) -> PracticeTurnResponse:
        session = await self._require(session_id)
        if session.status != "active":
            raise ConflictError("Practice session is not active")
        runtime = await build_agent_runtime(
            self._db,
            tenant_id=self._tenant_id,
            agent_id=session.agent_id,
            campaign_id=session.campaign_id,
        )
        transcript = list(session.transcript or [])
        transcript.append({"role": "user", "content": data.message})
        try:
            result = await self._ai.execute_agent(
                user_message=data.message,
                conversation_id=session.conversation_id,
                agent_id=str(session.agent_id),
                tenant_id=str(self._tenant_id),
                system_prompt=runtime["system_prompt"],
                voice_id=runtime.get("voice_id"),
                enable_tools=True,
                authorized_tools=runtime["authorized_tools"],
                knowledge_document_ids=runtime["knowledge_document_ids"],
                campaign_id=runtime.get("campaign_id"),
                fallback_enabled=runtime["fallback_enabled"],
                is_practice=True,
                practice_session_id=str(session.id),
            )
        except AIServicesConfigurationError as exc:
            return PracticeTurnResponse(
                session=self._to_session(session),
                content="",
                tool_results=None,
                configuration_required=[exc.message],
            )
        session.conversation_id = result.get("conversation_id") or session.conversation_id
        transcript.append({"role": "assistant", "content": result.get("content") or ""})
        session.transcript = transcript
        await self._db.flush()
        await self._db.refresh(session)
        return PracticeTurnResponse(
            session=self._to_session(session),
            content=result.get("content") or "",
            tool_results=result.get("tool_results"),
            configuration_required=None,
        )

    async def evaluate(self, session_id: UUID) -> AgentEvaluationResponse:
        session = await self._require(session_id)
        transcript = session.transcript or []
        if not transcript:
            raise ConflictError("Practice session has no transcript to evaluate")
        try:
            payload = await self._ai.evaluate_practice(
                transcript=transcript,
                agent_id=str(session.agent_id),
                tenant_id=str(self._tenant_id),
            )
        except AIServicesConfigurationError as exc:
            record = AgentEvaluation(
                tenant_id=self._tenant_id,
                practice_session_id=session.id,
                agent_id=session.agent_id,
                status="configuration_required",
                error_message=exc.message,
            )
            created = await self._evals.create(record)
            return AgentEvaluationResponse.model_validate(created)
        record = AgentEvaluation(
            tenant_id=self._tenant_id,
            practice_session_id=session.id,
            agent_id=session.agent_id,
            status=payload.get("status") or "completed",
            overall_score=payload.get("overall_score"),
            dimensions=payload.get("dimensions"),
            summary=payload.get("summary"),
            model_provider=payload.get("model_provider"),
            error_message=payload.get("error_message"),
        )
        created = await self._evals.create(record)
        return AgentEvaluationResponse.model_validate(created)

    async def list_evaluations(self, session_id: UUID) -> list[AgentEvaluationResponse]:
        await self._require(session_id)
        return [
            AgentEvaluationResponse.model_validate(item)
            for item in await self._evals.list_for_session(session_id)
        ]

    async def _require(self, session_id: UUID) -> AgentPracticeSession:
        session = await self._sessions.get_by_id(session_id)
        if session is None:
            raise NotFoundError("PracticeSession", str(session_id))
        return session
