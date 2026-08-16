"""Call intelligence repository."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import CallActionItem, CallIntelligence, CallQualityEvaluation, CallTopic


class IntelligenceRepository:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def get_by_call_id(self, call_id: UUID) -> CallIntelligence | None:
        query = (
            select(CallIntelligence)
            .where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.call_id == call_id,
            )
            .options(
                selectinload(CallIntelligence.topics),
                selectinload(CallIntelligence.action_items),
                selectinload(CallIntelligence.quality_evaluation),
            )
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_or_create_pending(
        self, *, call_id: UUID, agent_id: UUID
    ) -> CallIntelligence:
        existing = await self.get_by_call_id(call_id)
        if existing:
            return existing
        record = CallIntelligence(
            tenant_id=self._tenant_id,
            call_id=call_id,
            agent_id=agent_id,
            processing_status="pending",
        )
        self._db.add(record)
        await self._db.flush()
        return record

    async def replace_topics(
        self, intelligence: CallIntelligence, topics: list[CallTopic]
    ) -> None:
        await self._db.execute(
            delete(CallTopic).where(CallTopic.intelligence_id == intelligence.id)
        )
        for topic in topics:
            self._db.add(topic)
        await self._db.flush()

    async def replace_action_items(
        self, intelligence: CallIntelligence, items: list[CallActionItem]
    ) -> None:
        await self._db.execute(
            delete(CallActionItem).where(CallActionItem.intelligence_id == intelligence.id)
        )
        for item in items:
            self._db.add(item)
        await self._db.flush()

    async def set_quality_evaluation(
        self, intelligence: CallIntelligence, evaluation: CallQualityEvaluation | None
    ) -> None:
        await self._db.execute(
            delete(CallQualityEvaluation).where(
                CallQualityEvaluation.intelligence_id == intelligence.id
            )
        )
        if evaluation is not None:
            self._db.add(evaluation)
        await self._db.flush()
