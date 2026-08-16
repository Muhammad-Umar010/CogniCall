"""Transcript segment repository."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CallTranscriptSegment


class TranscriptRepository:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def list_by_call(self, call_id: UUID) -> list[CallTranscriptSegment]:
        query = (
            select(CallTranscriptSegment)
            .where(
                CallTranscriptSegment.tenant_id == self._tenant_id,
                CallTranscriptSegment.call_id == call_id,
                CallTranscriptSegment.is_final.is_(True),
            )
            .order_by(CallTranscriptSegment.sequence)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def next_sequence(self, call_id: UUID) -> int:
        query = select(func.coalesce(func.max(CallTranscriptSegment.sequence), -1)).where(
            CallTranscriptSegment.call_id == call_id
        )
        result = await self._db.execute(query)
        return int(result.scalar_one()) + 1

    async def upsert_final_segment(
        self,
        *,
        call_id: UUID,
        sequence: int,
        speaker: str,
        role: str,
        text: str,
        is_final: bool = True,
    ) -> CallTranscriptSegment:
        query = select(CallTranscriptSegment).where(
            CallTranscriptSegment.call_id == call_id,
            CallTranscriptSegment.sequence == sequence,
        )
        result = await self._db.execute(query)
        existing = result.scalar_one_or_none()
        if existing:
            existing.text = text
            existing.is_final = is_final
            existing.speaker = speaker
            existing.role = role
            await self._db.flush()
            return existing

        segment = CallTranscriptSegment(
            tenant_id=self._tenant_id,
            call_id=call_id,
            sequence=sequence,
            speaker=speaker,
            role=role,
            text=text,
            is_final=is_final,
        )
        self._db.add(segment)
        await self._db.flush()
        return segment
