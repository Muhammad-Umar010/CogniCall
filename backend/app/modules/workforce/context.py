"""Compact conversation context for AI-to-AI handoff. Reuses CRM, tools, and transcripts."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentActionLog, Call, CallTranscriptSegment, ConversationContext
from app.modules.workforce.capabilities import detect_intent
from app.repositories.crm import CrmContactLinkRepository
from app.repositories.workforce import ConversationContextRepository


def compact_transcript(segments: list[CallTranscriptSegment], *, limit: int = 8) -> str:
    recent = segments[-limit:]
    lines = []
    for item in recent:
        text = (item.text or "").strip()
        if not text:
            continue
        lines.append(f"{item.speaker}: {text[:240]}")
    return " | ".join(lines)


def sanitize_context(payload: dict[str, Any]) -> dict[str, Any]:
    """Keep only operational, tenant-local fields. Do not copy unrelated tenant data."""
    allowed = {
        "summary",
        "current_intent",
        "customer_identifier",
        "campaign_id",
        "agent_state",
        "previous_actions",
        "tool_results",
        "knowledge_refs",
        "unresolved_issue",
        "authentication_state",
        "disposition_context",
        "language",
        "goal",
        "pending_action",
        "completed_actions",
    }
    return {key: value for key, value in payload.items() if key in allowed}


class ConversationContextBuilder:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._contexts = ConversationContextRepository(db, tenant_id)

    async def build_for_call(
        self,
        call: Call,
        *,
        utterance: str | None = None,
        source_agent_id: UUID | None = None,
        extra: dict[str, Any] | None = None,
    ) -> ConversationContext:
        segments = list(
            (
                await self._db.execute(
                    select(CallTranscriptSegment)
                    .where(
                        CallTranscriptSegment.tenant_id == self._tenant_id,
                        CallTranscriptSegment.call_id == call.id,
                    )
                    .order_by(CallTranscriptSegment.sequence.asc())
                )
            ).scalars().all()
        )
        summary = compact_transcript(segments)
        if not summary and call.transcript:
            summary = str(call.transcript)[:1200]
        detected = detect_intent(utterance or summary)
        logs = list(
            (
                await self._db.execute(
                    select(AgentActionLog)
                    .where(
                        AgentActionLog.tenant_id == self._tenant_id,
                        AgentActionLog.call_id == call.id,
                    )
                    .order_by(AgentActionLog.created_at.desc())
                    .limit(8)
                )
            ).scalars().all()
        )
        tool_results = [
            {
                "tool_id": row.tool_id,
                "status": row.status,
                "result": row.result if row.status in {"ok", "success"} else None,
            }
            for row in reversed(logs)
        ]
        knowledge_refs = [
            item["result"].get("query")
            for item in tool_results
            if item["tool_id"] == "knowledge_search" and isinstance(item.get("result"), dict)
        ]
        customer_identifier = call.phone_number or call.from_number
        crm_links = await CrmContactLinkRepository(self._db, self._tenant_id).get_for_call(call.id)
        authentication_state = {
            "crm_linked": bool(crm_links),
            "contact_id": str(call.contact_id) if call.contact_id else None,
        }
        extra_safe = sanitize_context(extra or {})
        context = ConversationContext(
            tenant_id=self._tenant_id,
            call_id=call.id,
            summary=extra_safe.get("summary") or summary,
            current_intent=extra_safe.get("current_intent") or detected.get("intent"),
            customer_identifier=customer_identifier,
            campaign_id=call.campaign_id,
            agent_state={
                "source_agent_id": str(source_agent_id or call.agent_id),
                "conversation_state": call.conversation_state,
                "goal": extra_safe.get("goal"),
                "pending_action": extra_safe.get("pending_action"),
            },
            previous_actions=extra_safe.get("previous_actions")
            or extra_safe.get("completed_actions")
            or [item["tool_id"] for item in tool_results],
            tool_results=tool_results,
            knowledge_refs=knowledge_refs,
            unresolved_issue=extra_safe.get("unresolved_issue") or detected.get("intent"),
            authentication_state=authentication_state,
            disposition_context={
                "disposition": call.disposition,
                "resolution_outcome": call.resolution_outcome,
            },
        )
        return await self._contexts.create(context)

    def as_payload(self, context: ConversationContext) -> dict[str, Any]:
        return sanitize_context(
            {
                "summary": context.summary,
                "current_intent": context.current_intent,
                "customer_identifier": context.customer_identifier,
                "campaign_id": str(context.campaign_id) if context.campaign_id else None,
                "agent_state": context.agent_state,
                "previous_actions": context.previous_actions,
                "tool_results": context.tool_results,
                "knowledge_refs": context.knowledge_refs,
                "unresolved_issue": context.unresolved_issue,
                "authentication_state": context.authentication_state,
                "disposition_context": context.disposition_context,
            }
        )
