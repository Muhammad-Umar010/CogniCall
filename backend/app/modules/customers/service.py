"""Customer 360, lifecycle, memory, journeys, and follow-ups."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, NotFoundError
from app.models import AutonomousWorkflow, Call, CallIntelligence, CampaignContact
from app.models.enterprise import (
    Customer,
    CustomerFollowup,
    CustomerJourney,
    CustomerJourneyStep,
    CustomerLifecycle,
    CustomerLifecycleEvent,
    CustomerMemory,
    CustomerPreference,
)
from app.modules.campaigns.catalog import TOOL_IDS
from app.modules.crm.phone import normalize_phone
from app.modules.customers.events import emit_customer_event
from app.modules.customers.planner import (
    MEMORY_LIMIT,
    classify_memory_source,
    compact_customer_context,
    next_action_plan,
    plan_journey,
)
from app.modules.customers.policy import evaluate_outbound, preferred_channel
from app.modules.customers.schemas import (
    CustomerUpsertRequest,
    FollowupCreateRequest,
    JourneyCreateRequest,
    LifecycleUpdateRequest,
    MemoryCreateRequest,
    MemoryUpdateRequest,
    PreferenceUpdateRequest,
)
from app.modules.customers.state import InvalidLifecycleTransition, apply_transition
from app.modules.execution.schemas import WorkflowCreateRequest
from app.modules.execution.service import ExecutionService
from app.repositories.call import CallRepository
from app.repositories.customer import (
    CustomerFollowupRepository,
    CustomerInteractionRepository,
    CustomerJourneyRepository,
    CustomerJourneyStepRepository,
    CustomerLifecycleEventRepository,
    CustomerLifecycleRepository,
    CustomerMemoryRepository,
    CustomerPreferenceRepository,
    CustomerRepository,
)


class CustomerService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._customers = CustomerRepository(db, tenant_id)
        self._lifecycles = CustomerLifecycleRepository(db, tenant_id)
        self._lifecycle_events = CustomerLifecycleEventRepository(db, tenant_id)
        self._memories = CustomerMemoryRepository(db, tenant_id)
        self._preferences = CustomerPreferenceRepository(db, tenant_id)
        self._journeys = CustomerJourneyRepository(db, tenant_id)
        self._steps = CustomerJourneyStepRepository(db, tenant_id)
        self._followups = CustomerFollowupRepository(db, tenant_id)
        self._interactions = CustomerInteractionRepository(db, tenant_id)
        self._calls = CallRepository(db, tenant_id)

    async def upsert(self, data: CustomerUpsertRequest) -> dict[str, Any]:
        customer = await self.ensure_customer(
            phone_number=data.phone_number,
            email=data.email,
            display_name=data.display_name,
            contact_id=data.contact_id,
        )
        return await self._customer_payload(customer)

    async def list_customers(self, page: int, page_size: int) -> dict[str, Any]:
        rows, total = await self._customers.list_page(page=page, page_size=page_size)
        items = [await self._customer_payload(row) for row in rows]
        pages = (total + page_size - 1) // page_size if page_size else 1
        return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}

    async def ensure_customer(
        self,
        *,
        phone_number: str | None,
        email: str | None = None,
        display_name: str | None = None,
        contact_id: UUID | None = None,
    ) -> Customer:
        phone = normalize_phone(phone_number)
        if not phone:
            raise ConflictError("A phone number is required to identify a customer")
        existing = await self._customers.get_by_phone(phone)
        if existing:
            if display_name and not existing.display_name:
                existing.display_name = display_name
            if email and not existing.email:
                existing.email = email
            if contact_id and not existing.primary_contact_id:
                existing.primary_contact_id = contact_id
            await self._db.flush()
            return existing
        customer = Customer(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            phone_number=phone,
            email=email,
            display_name=display_name,
            primary_contact_id=contact_id,
        )
        await self._customers.create(customer)
        await self._lifecycles.create(
            CustomerLifecycle(
                id=uuid.uuid4(),
                tenant_id=self._tenant_id,
                customer_id=customer.id,
                state="new",
                source="system",
                reason="customer.created",
            )
        )
        await self._preferences.create(
            CustomerPreference(id=uuid.uuid4(), tenant_id=self._tenant_id, customer_id=customer.id)
        )
        await emit_customer_event(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            event_type="customer.created",
            source="system",
            payload={"phone_number": phone},
            dedup_key=f"customer.created:{customer.id}",
        )
        return customer

    async def get_context(self, customer_id: UUID) -> dict[str, Any]:
        customer = await self._require_customer(customer_id)
        lifecycle = await self._lifecycles.get_for_customer(customer.id)
        prefs = await self._ensure_preferences(customer.id)
        memories = await self._memories.list_for_customer(customer.id)
        journeys = await self._journeys.list_for_customer(customer.id)
        followups = await self._followups.list_for_customer(customer.id)
        interactions = await self._interactions.list_for_customer(customer.id, limit=40)
        calls = await self._calls.list_recent_by_phone(customer.phone_number, limit=10)
        contacts = await self._list_contacts(customer.phone_number)
        workflows = await self._list_workflows(customer, calls)
        intelligence = await self._intelligence_for_calls(calls)
        unresolved = [
            journey.current_objective or journey.journey_type
            for journey in journeys
            if journey.status in {"active", "waiting", "paused"}
        ]
        context = {
            "customer": await self._customer_payload(customer, lifecycle),
            "lifecycle": self._lifecycle_payload(customer.id, lifecycle),
            "preferences": self._preference_payload(customer.id, prefs),
            "memories": [self._memory_payload(item) for item in memories],
            "journeys": [await self._journey_payload(item, include_steps=True) for item in journeys],
            "followups": [self._followup_payload(item) for item in followups],
            "calls": [
                {
                    "id": str(call.id),
                    "status": call.status,
                    "direction": getattr(call, "direction", None),
                    "created_at": call.created_at.isoformat() if call.created_at else None,
                    "disposition": getattr(call, "disposition", None),
                }
                for call in calls
            ],
            "intelligence": intelligence,
            "contacts": [
                {
                    "id": str(contact.id),
                    "campaign_id": str(contact.campaign_id),
                    "name": contact.name,
                    "status": contact.status,
                    "last_outcome": contact.last_outcome,
                }
                for contact in contacts
            ],
            "workflows": [
                {
                    "id": str(workflow.id),
                    "status": workflow.status,
                    "workflow_type": workflow.workflow_type,
                    "customer_request": workflow.customer_request,
                    "outcome": workflow.outcome,
                }
                for workflow in workflows
            ],
            "timeline": [self._interaction_payload(item) for item in interactions],
            "unresolved_objectives": unresolved,
        }
        context["next_action"] = next_action_plan(context)
        context["prompt"] = compact_customer_context(context)
        return context

    async def get_lifecycle(self, customer_id: UUID) -> dict[str, Any]:
        customer = await self._require_customer(customer_id)
        lifecycle = await self._lifecycles.get_for_customer(customer.id)
        return self._lifecycle_payload(customer.id, lifecycle)

    async def update_lifecycle(
        self,
        customer_id: UUID,
        data: LifecycleUpdateRequest,
        actor: str | None = None,
    ) -> dict[str, Any]:
        customer = await self._require_customer(customer_id)
        return await self._set_lifecycle(
            customer,
            data.state,
            source=data.source,
            confidence=data.confidence,
            reason=data.reason,
            extra=data.extra,
            actor=actor,
        )

    async def lifecycle_history(self, customer_id: UUID) -> list[dict[str, Any]]:
        await self._require_customer(customer_id)
        rows = await self._lifecycle_events.list_for_customer(customer_id)
        return [
            {
                "id": row.id,
                "from_state": row.from_state,
                "to_state": row.to_state,
                "source": row.source,
                "confidence": row.confidence,
                "reason": row.reason,
                "actor": row.actor,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    async def list_memories(self, customer_id: UUID) -> list[dict[str, Any]]:
        await self._require_customer(customer_id)
        return [self._memory_payload(item) for item in await self._memories.list_for_customer(customer_id)]

    async def create_memory(self, customer_id: UUID, data: MemoryCreateRequest) -> dict[str, Any]:
        await self._require_customer(customer_id)
        existing = await self._memories.get_by_key(customer_id, data.key)
        source_kind, verified = classify_memory_source(data.source_kind, data.confidence)
        if existing:
            if existing.source_kind == "verified_fact" and source_kind not in {"verified_fact", "system_derived"}:
                raise ConflictError("Customer-provided or inferred memory cannot overwrite a verified fact")
            if existing.is_verified and source_kind in {"ai_inference", "customer_provided"}:
                raise ConflictError("Untrusted memory cannot overwrite a verified customer memory")
            existing.value = data.value
            existing.category = data.category
            existing.source_kind = source_kind
            existing.confidence = data.confidence
            existing.is_verified = verified
            existing.extra = data.extra
            await self._db.flush()
            return self._memory_payload(existing)
        if await self._memories.count_for_customer(customer_id) >= MEMORY_LIMIT:
            raise ConflictError("Customer memory limit reached")
        row = CustomerMemory(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            customer_id=customer_id,
            key=data.key,
            value=data.value,
            category=data.category,
            source_kind=source_kind,
            confidence=data.confidence,
            is_verified=verified,
            extra=data.extra,
        )
        await self._memories.create(row)
        return self._memory_payload(row)

    async def update_memory(self, customer_id: UUID, memory_id: UUID, data: MemoryUpdateRequest) -> dict[str, Any]:
        await self._require_customer(customer_id)
        row = await self._memories.get_by_id(memory_id)
        if row is None or row.customer_id != customer_id:
            raise NotFoundError("CustomerMemory", str(memory_id))
        if data.source_kind:
            source_kind, verified = classify_memory_source(data.source_kind, data.confidence)
            if row.is_verified and source_kind in {"ai_inference", "customer_provided"}:
                raise ConflictError("Untrusted memory cannot overwrite a verified customer memory")
            if row.source_kind == "verified_fact" and source_kind not in {"verified_fact", "system_derived"}:
                raise ConflictError("Customer-provided or inferred memory cannot overwrite a verified fact")
            row.source_kind = source_kind
            row.is_verified = verified
        if data.value is not None:
            row.value = data.value
        if data.category is not None:
            row.category = data.category
        if data.confidence is not None:
            row.confidence = data.confidence
        if data.extra is not None:
            row.extra = data.extra
        await self._db.flush()
        return self._memory_payload(row)

    async def delete_memory(self, customer_id: UUID, memory_id: UUID) -> None:
        await self._require_customer(customer_id)
        row = await self._memories.get_by_id(memory_id)
        if row is None or row.customer_id != customer_id:
            raise NotFoundError("CustomerMemory", str(memory_id))
        await self._memories.delete(row)

    async def get_preferences(self, customer_id: UUID) -> dict[str, Any]:
        await self._require_customer(customer_id)
        prefs = await self._ensure_preferences(customer_id)
        return self._preference_payload(customer_id, prefs)

    async def update_preferences(self, customer_id: UUID, data: PreferenceUpdateRequest) -> dict[str, Any]:
        await self._require_customer(customer_id)
        prefs = await self._ensure_preferences(customer_id)
        previous_opt_out = prefs.opted_out or prefs.do_not_contact
        for field in (
            "preferred_channel",
            "preferred_language",
            "timezone",
            "sms_enabled",
            "email_enabled",
            "voice_enabled",
            "opted_out",
            "do_not_contact",
            "quiet_hours_start",
            "quiet_hours_end",
            "frequency_limit_per_day",
            "extra",
        ):
            value = getattr(data, field)
            if value is not None:
                setattr(prefs, field, value)
        await self._db.flush()
        await self._db.refresh(prefs)
        await emit_customer_event(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=customer_id,
            event_type="customer.preference_changed",
            source="human",
            dedup_key=f"pref:{customer_id}:{datetime.now(UTC).isoformat()}",
        )
        if (prefs.opted_out or prefs.do_not_contact) and not previous_opt_out:
            await emit_customer_event(
                self._db,
                tenant_id=self._tenant_id,
                customer_id=customer_id,
                event_type="customer.opted_out",
                source="human",
                dedup_key=f"optout:{customer_id}",
            )
        return self._preference_payload(customer_id, prefs)

    async def create_journey(self, customer_id: UUID, data: JourneyCreateRequest) -> dict[str, Any]:
        customer = await self._require_customer(customer_id)
        if data.idempotency_key:
            existing = await self._journeys.get_by_idempotency(data.idempotency_key)
            if existing:
                return await self._journey_payload(existing)
        plan = plan_journey(
            data.journey_type,
            objective=data.objective,
            authorized_tools=data.authorized_tools,
            suggested_steps=data.suggested_steps,
            delay_seconds=data.delay_seconds,
        )
        journey = CustomerJourney(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            contact_id=data.contact_id or customer.primary_contact_id,
            journey_type=plan["journey_type"],
            current_objective=plan["objective"],
            current_step=0,
            next_action=plan.get("next_action"),
            status="active",
            plan=plan,
            idempotency_key=data.idempotency_key,
            extra={"channel": data.channel},
        )
        await self._journeys.create(journey)
        for item in plan["steps"]:
            self._db.add(
                CustomerJourneyStep(
                    id=uuid.uuid4(),
                    tenant_id=self._tenant_id,
                    journey_id=journey.id,
                    sequence=int(item["sequence"]),
                    step_type=str(item["step_type"]),
                    tool_id=item.get("tool_id"),
                    status="pending",
                    input=item.get("input") or {},
                    idempotency_key=f"{journey.id}:{item['sequence']}",
                )
            )
        await self._db.flush()
        await emit_customer_event(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            event_type="customer.journey.created",
            journey_id=journey.id,
            source="system",
            payload={"type": journey.journey_type},
            dedup_key=f"journey.created:{journey.id}",
        )
        if data.execute:
            await self.advance_journey(journey.id)
        return await self._journey_payload(journey)

    async def get_journey(self, journey_id: UUID) -> dict[str, Any]:
        return await self._journey_payload(await self._require_journey(journey_id))

    async def list_journeys(self, customer_id: UUID) -> list[dict[str, Any]]:
        await self._require_customer(customer_id)
        return [await self._journey_payload(item) for item in await self._journeys.list_for_customer(customer_id)]

    async def pause_journey(self, journey_id: UUID) -> dict[str, Any]:
        journey = await self._require_journey(journey_id)
        if journey.status in {"completed", "cancelled"}:
            raise ConflictError("Completed or cancelled journeys cannot be paused")
        journey.status = "paused"
        journey.paused_at = datetime.now(UTC)
        await self._db.flush()
        return await self._journey_payload(journey)

    async def resume_journey(self, journey_id: UUID) -> dict[str, Any]:
        journey = await self._require_journey(journey_id)
        if journey.status != "paused":
            raise ConflictError("Only paused journeys can be resumed")
        journey.status = "active"
        journey.paused_at = None
        journey.scheduled_at = datetime.now(UTC)
        await self._db.flush()
        await self.advance_journey(journey.id)
        return await self._journey_payload(journey)

    async def cancel_journey(self, journey_id: UUID) -> dict[str, Any]:
        journey = await self._require_journey(journey_id)
        journey.status = "cancelled"
        journey.cancelled_at = datetime.now(UTC)
        await self._db.flush()
        return await self._journey_payload(journey)

    async def retry_journey(self, journey_id: UUID) -> dict[str, Any]:
        journey = await self._require_journey(journey_id)
        if journey.status not in {"failed", "waiting", "active"}:
            raise ConflictError("Journey cannot be retried from its current status")
        journey.status = "active"
        journey.error_information = None
        for step in await self._steps.list_for_journey(journey.id):
            if step.status == "failed":
                step.status = "pending"
                step.error_information = None
        await self._db.flush()
        await self.advance_journey(journey.id)
        return await self._journey_payload(journey)

    async def schedule_followup(self, customer_id: UUID, data: FollowupCreateRequest) -> dict[str, Any]:
        customer = await self._require_customer(customer_id)
        if data.idempotency_key:
            existing = await self._followups.get_by_idempotency(data.idempotency_key)
            if existing:
                return self._followup_payload(existing)
        when = data.scheduled_at or datetime.now(UTC) + timedelta(seconds=int(data.delay_seconds or 0))
        row = CustomerFollowup(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            journey_id=data.journey_id,
            channel=data.channel,
            objective=data.objective,
            status="scheduled",
            scheduled_at=when,
            maximum_retries=data.maximum_retries,
            payload=data.payload,
            idempotency_key=data.idempotency_key,
        )
        await self._followups.create(row)
        return self._followup_payload(row)

    async def list_followups(self, customer_id: UUID) -> list[dict[str, Any]]:
        await self._require_customer(customer_id)
        return [self._followup_payload(item) for item in await self._followups.list_for_customer(customer_id)]

    async def cancel_followup(self, followup_id: UUID) -> dict[str, Any]:
        row = await self._followups.get_by_id(followup_id)
        if row is None:
            raise NotFoundError("CustomerFollowup", str(followup_id))
        row.status = "cancelled"
        await self._db.flush()
        await self._db.refresh(row)
        return self._followup_payload(row)

    async def check_outbound(
        self,
        *,
        phone_number: str | None,
        channel: str,
        customer_id: UUID | None = None,
        call_id: UUID | None = None,
    ) -> dict[str, Any]:
        customer = None
        if customer_id:
            customer = await self._customers.get_by_id(customer_id)
        if customer is None:
            phone = normalize_phone(phone_number)
            if not phone and call_id:
                call = await self._calls.get_by_id(call_id)
                if call is not None:
                    phone = normalize_phone(call.phone_number)
            if phone:
                customer = await self._customers.get_by_phone(phone)
                if customer is None:
                    customer = await self.ensure_customer(phone_number=phone)
        if customer is None:
            return {"allowed": True, "reason": None}
        prefs = await self._ensure_preferences(customer.id)
        recent = await self._interactions.recent_outbound_count(customer.id)
        decision = evaluate_outbound(prefs, channel=channel, recent_count=recent)
        if not decision.allowed:
            await emit_customer_event(
                self._db,
                tenant_id=self._tenant_id,
                customer_id=customer.id,
                event_type="customer.communication.blocked",
                channel=channel,
                outcome=decision.reason,
                source="policy",
                call_id=call_id,
                payload={"reason": decision.reason},
                dedup_key=f"blocked:{customer.id}:{channel}:{datetime.now(UTC).strftime('%Y%m%d%H%M')}",
            )
        return {
            "allowed": decision.allowed,
            "reason": decision.reason,
            "customer_id": str(customer.id),
            "preferred_channel": preferred_channel(prefs),
        }

    async def advance_journey(self, journey_id: UUID) -> dict[str, Any]:
        journey = await self._require_journey(journey_id)
        if journey.status in {"paused", "cancelled", "completed"}:
            return await self._journey_payload(journey)
        steps = await self._steps.list_for_journey(journey.id)
        pending = next((step for step in steps if step.status in {"pending", "waiting", "failed"}), None)
        if pending is None:
            journey.status = "completed"
            journey.completed_at = datetime.now(UTC)
            journey.next_action = None
            await emit_customer_event(
                self._db,
                tenant_id=self._tenant_id,
                customer_id=journey.customer_id,
                event_type="customer.workflow_completed",
                journey_id=journey.id,
                workflow_id=journey.workflow_id,
                outcome="completed",
                source="system",
                dedup_key=f"journey.completed:{journey.id}",
            )
            await self._db.flush()
            return await self._journey_payload(journey)
        journey.current_step = pending.sequence
        journey.next_action = pending.tool_id or pending.step_type
        if pending.step_type == "wait":
            now = datetime.now(UTC)
            if pending.status == "waiting":
                if pending.scheduled_at and pending.scheduled_at > now:
                    return await self._journey_payload(journey)
                pending.status = "completed"
                await self._db.flush()
                return await self.advance_journey(journey.id)
            delay = int((pending.input or {}).get("delay_seconds") or 86400)
            if delay <= 0:
                pending.status = "completed"
                await self._db.flush()
                return await self.advance_journey(journey.id)
            pending.status = "waiting"
            pending.scheduled_at = now + timedelta(seconds=delay)
            journey.status = "waiting"
            journey.scheduled_at = pending.scheduled_at
            await self._db.flush()
            return await self._journey_payload(journey)
        if pending.step_type == "lifecycle":
            customer = await self._require_customer(journey.customer_id)
            target = str((pending.input or {}).get("state") or "interested")
            try:
                await self._set_lifecycle(
                    customer,
                    target,
                    source=str((pending.input or {}).get("source") or "system"),
                    reason="journey_step",
                )
                pending.status = "completed"
            except ConflictError as exc:
                pending.status = "failed"
                pending.error_information = str(exc)
                journey.status = "failed"
                journey.error_information = str(exc)
            await self._db.flush()
            if pending.status == "completed":
                return await self.advance_journey(journey.id)
            return await self._journey_payload(journey)
        tool_id = pending.tool_id
        if not tool_id or tool_id not in TOOL_IDS:
            pending.status = "failed"
            pending.error_information = "unknown_or_invented_tool"
            journey.status = "failed"
            journey.error_information = pending.error_information
            await self._db.flush()
            return await self._journey_payload(journey)
        if tool_id == "send_notification":
            check = await self.check_outbound(
                phone_number=None,
                channel=str((journey.extra or {}).get("channel") or (pending.input or {}).get("channel") or "sms"),
                customer_id=journey.customer_id,
            )
            if not check["allowed"]:
                pending.status = "failed"
                pending.error_information = check["reason"]
                journey.status = "waiting"
                journey.error_information = check["reason"]
                journey.scheduled_at = datetime.now(UTC) + timedelta(hours=12)
                await self._db.flush()
                return await self._journey_payload(journey)
        workflow = await ExecutionService(self._db, self._tenant_id).create(
            WorkflowCreateRequest(
                customer_request=journey.current_objective or journey.journey_type,
                workflow_type=journey.journey_type,
                channel=str((journey.extra or {}).get("channel") or "sms"),
                contact_id=journey.contact_id,
                idempotency_key=pending.idempotency_key,
                suggested_steps=[{"tool_id": tool_id, "step_type": "tool", "input": pending.input or {}}],
                execute=True,
                extra={"journey_id": str(journey.id), "customer_id": str(journey.customer_id)},
            )
        )
        pending.workflow_id = workflow.id
        journey.workflow_id = workflow.id
        if workflow.status == "completed":
            pending.status = "completed"
            pending.output = {"workflow_id": str(workflow.id), "status": workflow.status, "outcome": workflow.outcome}
            await self._db.flush()
            return await self.advance_journey(journey.id)
        if workflow.status in {"waiting", "retrying"}:
            pending.status = "waiting"
            journey.status = "waiting"
        else:
            pending.status = "failed"
            pending.error_information = workflow.error_information or workflow.status
            journey.status = "failed"
            journey.error_information = pending.error_information
            await emit_customer_event(
                self._db,
                tenant_id=self._tenant_id,
                customer_id=journey.customer_id,
                event_type="customer.workflow_failed",
                journey_id=journey.id,
                workflow_id=workflow.id,
                outcome=pending.error_information,
                source="system",
                dedup_key=f"journey.failed:{journey.id}:{pending.sequence}",
            )
        await self._db.flush()
        return await self._journey_payload(journey)

    async def process_due_followup(self, followup: CustomerFollowup) -> dict[str, Any]:
        check = await self.check_outbound(
            phone_number=None,
            channel=followup.channel,
            customer_id=followup.customer_id,
        )
        if not check["allowed"]:
            followup.block_reason = check["reason"]
            if followup.retry_count < followup.maximum_retries:
                followup.retry_count += 1
                followup.status = "scheduled"
                followup.scheduled_at = datetime.now(UTC) + timedelta(hours=6)
            else:
                followup.status = "blocked"
            await self._db.flush()
            return self._followup_payload(followup)
        workflow = await ExecutionService(self._db, self._tenant_id).create(
            WorkflowCreateRequest(
                customer_request=followup.objective,
                workflow_type="followup",
                channel=followup.channel,
                idempotency_key=f"followup:{followup.id}:{followup.retry_count}",
                suggested_steps=[
                    {
                        "tool_id": "send_notification",
                        "step_type": "tool",
                        "input": {"message": followup.objective, "channel": followup.channel},
                    }
                ],
                execute=True,
                extra={"followup_id": str(followup.id), "customer_id": str(followup.customer_id)},
            )
        )
        followup.workflow_id = workflow.id
        if workflow.status == "completed":
            followup.status = "completed"
            followup.completed_at = datetime.now(UTC)
        elif workflow.status in {"waiting", "retrying"}:
            followup.status = "scheduled"
            followup.scheduled_at = datetime.now(UTC) + timedelta(minutes=5)
        else:
            followup.block_reason = workflow.error_information or workflow.status
            if followup.retry_count < followup.maximum_retries:
                followup.retry_count += 1
                followup.status = "scheduled"
                followup.scheduled_at = datetime.now(UTC) + timedelta(hours=1)
            else:
                followup.status = "failed"
        await self._db.flush()
        return self._followup_payload(followup)

    async def operations_overview(self) -> dict[str, Any]:
        lifecycle_rows = await self._db.execute(
            select(CustomerLifecycle.state, func.count())
            .where(CustomerLifecycle.tenant_id == self._tenant_id)
            .group_by(CustomerLifecycle.state)
        )
        states = {state: int(count) for state, count in lifecycle_rows.all()}
        journey_rows = await self._db.execute(
            select(CustomerJourney.status, func.count())
            .where(CustomerJourney.tenant_id == self._tenant_id)
            .group_by(CustomerJourney.status)
        )
        journeys = {status: int(count) for status, count in journey_rows.all()}
        followup_rows = await self._db.execute(
            select(CustomerFollowup.status, func.count())
            .where(CustomerFollowup.tenant_id == self._tenant_id)
            .group_by(CustomerFollowup.status)
        )
        followups = {status: int(count) for status, count in followup_rows.all()}
        blocked = await self._db.scalar(
            select(func.count()).select_from(CustomerFollowup).where(
                CustomerFollowup.tenant_id == self._tenant_id,
                CustomerFollowup.status == "blocked",
            )
        )
        customers = await self._customers.count()
        completed = journeys.get("completed", 0)
        total_j = sum(journeys.values())
        completed_f = followups.get("completed", 0)
        total_f = sum(followups.values())
        opted = await self._db.scalar(
            select(func.count()).select_from(CustomerPreference).where(
                CustomerPreference.tenant_id == self._tenant_id,
                or_(CustomerPreference.opted_out.is_(True), CustomerPreference.do_not_contact.is_(True)),
            )
        )
        stats = {
            "customers": customers,
            "lifecycle_counts": states,
            "journey_counts": journeys,
            "followup_counts": followups,
            "blocked_communications": int(blocked or 0),
            "opted_out_customers": int(opted or 0),
            "journey_completion_rate": completed / total_j if total_j else 0,
            "followup_success_rate": completed_f / total_f if total_f else 0,
            "unresolved_customer_rate": (
                journeys.get("active", 0) + journeys.get("waiting", 0) + journeys.get("failed", 0)
            )
            / customers
            if customers
            else 0,
            "lifecycle_conversion_rate": (states.get("converted", 0) + states.get("active", 0)) / customers
            if customers
            else 0,
        }
        active = await self._journeys.list_active(20)
        upcoming = await self._followups.list_upcoming(20)
        stats["active_journeys"] = [await self._journey_payload(item, include_steps=False) for item in active]
        stats["upcoming_followups"] = [self._followup_payload(item) for item in upcoming]
        return stats

    async def _set_lifecycle(
        self,
        customer: Customer,
        target: str,
        *,
        source: str,
        confidence: float | None = None,
        reason: str | None = None,
        extra: dict | None = None,
        actor: str | None = None,
    ) -> dict[str, Any]:
        lifecycle = await self._lifecycles.get_for_customer(customer.id)
        if lifecycle is None:
            lifecycle = CustomerLifecycle(
                id=uuid.uuid4(),
                tenant_id=self._tenant_id,
                customer_id=customer.id,
                state="new",
                source="system",
            )
            await self._lifecycles.create(lifecycle)
        current = lifecycle.state
        try:
            applied = apply_transition(
                current,
                target,
                source=source,
                confidence=confidence,
                current_source=lifecycle.source,
            )
        except InvalidLifecycleTransition as exc:
            raise ConflictError(str(exc)) from exc
        if applied == current:
            return self._lifecycle_payload(customer.id, lifecycle)
        dedup = f"lifecycle:{customer.id}:{current}:{applied}:{source}"
        if await self._lifecycle_events.get_by_dedup(dedup):
            return self._lifecycle_payload(customer.id, lifecycle)
        event = CustomerLifecycleEvent(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            from_state=current,
            to_state=applied,
            source=source,
            confidence=confidence,
            reason=reason,
            actor=actor,
            extra=extra,
            dedup_key=dedup,
        )
        await self._lifecycle_events.create(event)
        lifecycle.previous_state = current
        lifecycle.state = applied
        lifecycle.source = source
        lifecycle.confidence = confidence
        lifecycle.reason = reason
        lifecycle.extra = extra
        await self._db.flush()
        await self._db.refresh(lifecycle)
        await emit_customer_event(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=customer.id,
            event_type="customer.lifecycle_changed",
            source=source,
            payload={"from": current, "to": applied, "confidence": confidence},
            dedup_key=f"changed:{dedup}",
        )
        return self._lifecycle_payload(customer.id, lifecycle)

    async def _require_customer(self, customer_id: UUID) -> Customer:
        customer = await self._customers.get_by_id(customer_id)
        if customer is None:
            raise NotFoundError("Customer", str(customer_id))
        return customer

    async def _require_journey(self, journey_id: UUID) -> CustomerJourney:
        journey = await self._journeys.get_by_id(journey_id)
        if journey is None:
            raise NotFoundError("CustomerJourney", str(journey_id))
        return journey

    async def _ensure_preferences(self, customer_id: UUID) -> CustomerPreference:
        prefs = await self._preferences.get_for_customer(customer_id)
        if prefs:
            return prefs
        prefs = CustomerPreference(id=uuid.uuid4(), tenant_id=self._tenant_id, customer_id=customer_id)
        await self._preferences.create(prefs)
        return prefs

    async def _list_contacts(self, phone: str) -> list[CampaignContact]:
        result = await self._db.execute(
            select(CampaignContact).where(
                CampaignContact.tenant_id == self._tenant_id,
                CampaignContact.phone_number == phone,
            )
        )
        return list(result.scalars().all())

    async def _list_workflows(self, customer: Customer, calls: list[Call]) -> list[AutonomousWorkflow]:
        call_ids = [call.id for call in calls]
        filters = []
        if customer.primary_contact_id:
            filters.append(AutonomousWorkflow.contact_id == customer.primary_contact_id)
        if call_ids:
            filters.append(AutonomousWorkflow.call_id.in_(call_ids))
        if not filters:
            return []
        result = await self._db.execute(
            select(AutonomousWorkflow)
            .where(AutonomousWorkflow.tenant_id == self._tenant_id, or_(*filters))
            .order_by(AutonomousWorkflow.created_at.desc())
            .limit(20)
        )
        return list(result.scalars().all())

    async def _intelligence_for_calls(self, calls: list[Call]) -> list[dict[str, Any]]:
        if not calls:
            return []
        result = await self._db.execute(
            select(CallIntelligence).where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.call_id.in_([call.id for call in calls]),
            )
        )
        return [
            {
                "call_id": str(row.call_id),
                "primary_intent": row.primary_intent,
                "overall_sentiment": row.overall_sentiment,
                "outcome": row.outcome,
                "intent_confidence": row.intent_confidence,
                "sentiment_confidence": row.sentiment_confidence,
                "outcome_confidence": row.outcome_confidence,
            }
            for row in result.scalars().all()
        ]

    async def _customer_payload(self, customer: Customer, lifecycle: CustomerLifecycle | None = None) -> dict[str, Any]:
        await self._db.refresh(customer)
        lifecycle = lifecycle or await self._lifecycles.get_for_customer(customer.id)
        return {
            "id": customer.id,
            "tenant_id": customer.tenant_id,
            "phone_number": customer.phone_number,
            "email": customer.email,
            "display_name": customer.display_name,
            "primary_contact_id": customer.primary_contact_id,
            "lifecycle_state": lifecycle.state if lifecycle else "new",
            "created_at": customer.created_at,
            "updated_at": customer.updated_at,
        }

    def _lifecycle_payload(self, customer_id: UUID, lifecycle: CustomerLifecycle | None) -> dict[str, Any]:
        if lifecycle is None:
            return {
                "customer_id": customer_id,
                "state": "new",
                "previous_state": None,
                "source": "system",
                "confidence": None,
                "reason": None,
                "extra": None,
                "updated_at": datetime.now(UTC),
            }
        return {
            "customer_id": customer_id,
            "state": lifecycle.state,
            "previous_state": lifecycle.previous_state,
            "source": lifecycle.source,
            "confidence": lifecycle.confidence,
            "reason": lifecycle.reason,
            "extra": lifecycle.extra,
            "updated_at": lifecycle.updated_at,
        }

    def _memory_payload(self, row: CustomerMemory) -> dict[str, Any]:
        return {
            "id": row.id,
            "customer_id": row.customer_id,
            "key": row.key,
            "value": row.value,
            "category": row.category,
            "source_kind": row.source_kind,
            "confidence": row.confidence,
            "is_verified": row.is_verified,
            "extra": row.extra,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    def _preference_payload(self, customer_id: UUID, prefs: CustomerPreference) -> dict[str, Any]:
        return {
            "customer_id": customer_id,
            "preferred_channel": prefs.preferred_channel,
            "preferred_language": prefs.preferred_language,
            "timezone": prefs.timezone,
            "sms_enabled": prefs.sms_enabled,
            "email_enabled": prefs.email_enabled,
            "voice_enabled": prefs.voice_enabled,
            "opted_out": prefs.opted_out,
            "do_not_contact": prefs.do_not_contact,
            "quiet_hours_start": prefs.quiet_hours_start,
            "quiet_hours_end": prefs.quiet_hours_end,
            "frequency_limit_per_day": prefs.frequency_limit_per_day,
            "extra": prefs.extra,
            "updated_at": prefs.updated_at,
        }

    async def _journey_payload(self, journey: CustomerJourney, include_steps: bool = True) -> dict[str, Any]:
        await self._db.refresh(journey)
        steps = await self._steps.list_for_journey(journey.id) if include_steps else []
        return {
            "id": journey.id,
            "customer_id": journey.customer_id,
            "journey_type": journey.journey_type,
            "current_objective": journey.current_objective,
            "current_step": journey.current_step,
            "next_action": journey.next_action,
            "status": journey.status,
            "workflow_id": journey.workflow_id,
            "scheduled_at": journey.scheduled_at,
            "plan": journey.plan,
            "error_information": journey.error_information,
            "created_at": journey.created_at,
            "updated_at": journey.updated_at,
            "steps": [
                {
                    "id": step.id,
                    "sequence": step.sequence,
                    "step_type": step.step_type,
                    "tool_id": step.tool_id,
                    "workflow_id": step.workflow_id,
                    "status": step.status,
                    "scheduled_at": step.scheduled_at,
                    "input": step.input,
                    "output": step.output,
                    "error_information": step.error_information,
                }
                for step in steps
            ],
        }

    def _followup_payload(self, row: CustomerFollowup) -> dict[str, Any]:
        return {
            "id": row.id,
            "customer_id": row.customer_id,
            "journey_id": row.journey_id,
            "workflow_id": row.workflow_id,
            "channel": row.channel,
            "objective": row.objective,
            "status": row.status,
            "scheduled_at": row.scheduled_at,
            "retry_count": row.retry_count,
            "maximum_retries": row.maximum_retries,
            "block_reason": row.block_reason,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    def _interaction_payload(self, row) -> dict[str, Any]:
        return {
            "id": row.id,
            "channel": row.channel,
            "event_type": row.event_type,
            "outcome": row.outcome,
            "source": row.source,
            "call_id": row.call_id,
            "workflow_id": row.workflow_id,
            "journey_id": row.journey_id,
            "payload": row.payload,
            "created_at": row.created_at,
        }
