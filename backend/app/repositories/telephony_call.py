"""Unscoped call lookups for verified telephony webhooks."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Agent, Call


class TelephonyCallRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_provider_call_id(self, provider: str, provider_call_id: str) -> Call | None:
        query = select(Call).where(
            Call.provider == provider,
            Call.provider_call_id == provider_call_id,
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_id(self, call_id: UUID) -> Call | None:
        query = select(Call).where(Call.id == call_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def find_agent_by_phone(self, phone_number: str) -> Agent | None:
        query = select(Agent).where(
            Agent.phone_number == phone_number,
            Agent.is_active.is_(True),
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()
