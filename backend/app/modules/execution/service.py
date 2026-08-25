"""Autonomous business execution — plan, authorize, execute, verify, recover."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, NotFoundError
from app.models import AutonomousWorkflow, AutonomousWorkflowAction, AutonomousWorkflowStep, Call
from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.modules.campaigns.catalog import TOOL_IDS
from app.modules.campaigns.tools import DANGEROUS_TOOLS, RETRYABLE_TOOLS, ToolExecutor
from app.modules.execution.events import emit_execution_event
from app.modules.execution.planner import customer_safe_message, plan_request, should_create_workflow
from app.modules.execution.schemas import (
    WorkflowCreateRequest,
    WorkflowResponse,
    WorkflowStepResponse,
)
from app.modules.execution.state import (
    InvalidWorkflowTransition,
    apply_transition,
)
from app.repositories.call import CallRepository
from app.repositories.execution import (
    AutonomousWorkflowActionRepository,
    AutonomousWorkflowEventRepository,
    AutonomousWorkflowRepository,
    AutonomousWorkflowStepRepository,
)

HUMAN_TOOLS = frozenset({"exceptional_fallback", "transfer_call"})
MAX_CYCLES = 24
logger = logging.getLogger(__name__)


def _hash_key(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


class ExecutionService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._workflows = AutonomousWorkflowRepository(db, tenant_id)
        self._steps = AutonomousWorkflowStepRepository(db, tenant_id)
        self._events = AutonomousWorkflowEventRepository(db, tenant_id)
        self._actions = AutonomousWorkflowActionRepository(db, tenant_id)
        self._calls = CallRepository(db, tenant_id)
        self._tools = ToolExecutor(db, tenant_id)

    async def create(self, data: WorkflowCreateRequest) -> WorkflowResponse:
        if data.idempotency_key:
            existing = await self._workflows.get_by_idempotency(data.idempotency_key)
            if existing:
                return await self.get(existing.id)
        plan = plan_request(
            data.customer_request,
            authorized_tools=data.authorized_tools,
            suggested_steps=data.suggested_steps,
        )
        workflow = AutonomousWorkflow(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            call_id=data.call_id,
            contact_id=data.contact_id,
            campaign_id=data.campaign_id,
            agent_id=data.agent_id,
            workflow_type=data.workflow_type or plan["workflow_type"],
            channel=data.channel,
            customer_request=data.customer_request,
            current_state="created",
            status="created",
            priority=data.priority,
            continue_after_call=data.continue_after_call,
            idempotency_key=data.idempotency_key,
            plan=plan,
            memory={"completed": [], "pending": [item.get("tool_id") for item in plan["steps"]], "failures": []},
            extra={**(data.extra or {}), "authorized_tools": data.authorized_tools},
        )
        await self._workflows.create(workflow)
        try:
            from app.core.observability.metrics import increment

            await increment("workflows_created")
        except Exception:
            pass
        for item in plan["steps"]:
            key = f"{workflow.id}:{item['sequence']}:{item.get('tool_id') or item['step_type']}"
            self._db.add(
                AutonomousWorkflowStep(
                    id=uuid.uuid4(),
                    tenant_id=self._tenant_id,
                    workflow_id=workflow.id,
                    sequence=int(item["sequence"]),
                    step_type=str(item["step_type"]),
                    action=item.get("action"),
                    tool_id=item.get("tool_id"),
                    input=item.get("input") or {},
                    status="pending",
                    verify_tool_id=item.get("verify_tool_id"),
                    idempotency_key=key,
                    defer_until_call_end=bool(item.get("defer_until_call_end")),
                )
            )
        await self._db.flush()
        await self._emit(workflow, "workflow.created", payload={"type": workflow.workflow_type})
        await self._set_status(workflow, "planning")
        await self._emit(workflow, "workflow.planned", payload={"steps": len(plan["steps"])})
        if data.execute:
            await self.run(workflow.id)
        else:
            await self._db.refresh(workflow)
        return await self.get(workflow.id)

    async def get(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._require(workflow_id)
        steps = await self._steps.list_for_workflow(workflow_id)
        return self._to_response(workflow, steps)

    async def list_workflows(self, page: int, page_size: int, status: str | None = None) -> dict:
        items, total = await self._workflows.list_page(page=page, page_size=page_size, status=status)
        pages = (total + page_size - 1) // page_size if page_size else 1
        return {
            "items": [self._to_response(row, []) for row in items],
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": pages,
        }

    async def list_steps(self, workflow_id: UUID) -> list[WorkflowStepResponse]:
        await self._require(workflow_id)
        steps = await self._steps.list_for_workflow(workflow_id)
        return [WorkflowStepResponse.model_validate(step) for step in steps]

    async def get_step(self, workflow_id: UUID, step_id: UUID) -> WorkflowStepResponse:
        await self._require(workflow_id)
        step = await self._steps.get_step(workflow_id, step_id)
        if step is None:
            raise NotFoundError("WorkflowStep", str(step_id))
        return WorkflowStepResponse.model_validate(step)

    async def cancel(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._require(workflow_id)
        await self._set_status(workflow, "cancelled")
        await self._emit(workflow, "workflow.cancelled")
        return await self.get(workflow_id)

    async def retry(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._require(workflow_id)
        if workflow.status not in {"failed", "retrying"}:
            raise ConflictError("Only failed workflows can be retried")
        workflow.attempt_count += 1
        await self._set_status(workflow, "executing")
        return await self.run(workflow_id)

    async def resume(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._require(workflow_id)
        if workflow.status in {"completed", "cancelled"}:
            return await self.get(workflow_id)
        if workflow.status in {"waiting", "retrying", "failed", "created", "planning"}:
            await self._set_status(workflow, "executing")
        return await self.run(workflow_id)

    async def run(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._require(workflow_id)
        if workflow.status in {"completed", "cancelled"}:
            return await self.get(workflow_id)
        if workflow.status in {"created", "planning", "waiting", "retrying", "failed", "verifying"}:
            await self._set_status(workflow, "executing")
        if workflow.started_at is None:
            workflow.started_at = datetime.now(UTC)
            await self._emit(workflow, "workflow.started")
        workflow.attempt_count += 1
        steps = await self._steps.list_for_workflow(workflow_id)
        cycles = 0
        executed = 0
        while cycles < MAX_CYCLES and executed < workflow.maximum_steps:
            cycles += 1
            await self._db.refresh(workflow)
            if workflow.status in {"completed", "cancelled", "waiting", "failed"}:
                break
            step = self._next_step(steps)
            if step is None:
                await self._complete(workflow, "completed")
                break
            if step.step_type == "complete":
                step.status = "completed"
                step.completed_at = datetime.now(UTC)
                await self._complete(workflow, "completed")
                break
            if await self._should_wait_for_call(workflow, step):
                await self._set_status(workflow, "waiting")
                workflow.next_run_at = datetime.now(UTC) + timedelta(seconds=5)
                await self._emit(workflow, "workflow.waiting", step_id=step.id)
                break
            executed += 1
            workflow.current_step = step.sequence
            result = await self._execute_step(workflow, step)
            steps = await self._steps.list_for_workflow(workflow_id)
            if result == "waiting":
                break
            if result == "failed":
                recovered = await self._recover(workflow, step)
                if recovered:
                    workflow.recovered = True
                    await self._emit(workflow, "workflow.recovered", step_id=step.id)
                    steps = await self._steps.list_for_workflow(workflow_id)
                    continue
                await self._fail(workflow, step.error_information or "step_failed")
                break
        else:
            if workflow.status == "executing":
                await self._fail(workflow, "maximum_steps_exceeded")
        await self._db.flush()
        return await self.get(workflow_id)

    async def statistics(self) -> dict[str, Any]:
        rows = await self._db.execute(
            select(AutonomousWorkflow.status, func.count())
            .where(AutonomousWorkflow.tenant_id == self._tenant_id)
            .group_by(AutonomousWorkflow.status)
        )
        counts = {status: int(count) for status, count in rows.all()}
        total = sum(counts.values()) or 0
        completed = counts.get("completed", 0)
        failed = counts.get("failed", 0)
        human = await self._db.scalar(
            select(func.count())
            .select_from(AutonomousWorkflow)
            .where(AutonomousWorkflow.tenant_id == self._tenant_id, AutonomousWorkflow.human_intervened.is_(True))
        )
        recovered = await self._db.scalar(
            select(func.count())
            .select_from(AutonomousWorkflow)
            .where(AutonomousWorkflow.tenant_id == self._tenant_id, AutonomousWorkflow.recovered.is_(True))
        )
        actions = await self._db.execute(
            select(AutonomousWorkflowAction.verified, AutonomousWorkflowAction.status, func.count())
            .where(AutonomousWorkflowAction.tenant_id == self._tenant_id)
            .group_by(AutonomousWorkflowAction.verified, AutonomousWorkflowAction.status)
        )
        attempted = 0
        verified_ok = 0
        action_failed = 0
        for verified, status, count in actions.all():
            attempted += int(count)
            if verified and status in {"ok", "completed", "verified"}:
                verified_ok += int(count)
            if status not in {"ok", "completed", "verified"}:
                action_failed += int(count)
        durations = await self._db.execute(
            select(AutonomousWorkflow.started_at, AutonomousWorkflow.completed_at, AutonomousWorkflow.attempt_count)
            .where(AutonomousWorkflow.tenant_id == self._tenant_id, AutonomousWorkflow.status == "completed")
        )
        duration_samples = []
        retries = []
        for started, completed, attempts in durations.all():
            if started and completed:
                duration_samples.append((completed - started).total_seconds())
            retries.append(max(0, int(attempts or 1) - 1))
        step_counts = await self._db.execute(
            select(AutonomousWorkflowStep.workflow_id, func.count())
            .where(AutonomousWorkflowStep.tenant_id == self._tenant_id)
            .group_by(AutonomousWorkflowStep.workflow_id)
        )
        per_workflow_steps = [int(count) for _, count in step_counts.all()]
        failed_reasons = await self._db.execute(
            select(AutonomousWorkflow.error_information, func.count())
            .where(AutonomousWorkflow.tenant_id == self._tenant_id, AutonomousWorkflow.status == "failed")
            .group_by(AutonomousWorkflow.error_information)
            .order_by(func.count().desc())
            .limit(8)
        )
        return {
            "counts": {
                "active": counts.get("executing", 0) + counts.get("planning", 0),
                "waiting": counts.get("waiting", 0),
                "retrying": counts.get("retrying", 0),
                "completed": completed,
                "failed": failed,
                "cancelled": counts.get("cancelled", 0),
                "total": total,
            },
            "autonomous_resolution_rate": completed / total if total else 0,
            "autonomous_execution_rate": (completed - int(human or 0)) / total if total else 0,
            "action_success_rate": verified_ok / attempted if attempted else 0,
            "recovery_rate": int(recovered or 0) / failed if failed else 0,
            "human_dependency_rate": int(human or 0) / total if total else 0,
            "average_duration_seconds": sum(duration_samples) / len(duration_samples) if duration_samples else 0,
            "average_steps": sum(per_workflow_steps) / len(per_workflow_steps) if per_workflow_steps else 0,
            "average_retries": sum(retries) / len(retries) if retries else 0,
            "common_failures": [
                {"reason": reason or "unknown", "count": int(count)} for reason, count in failed_reasons.all()
            ],
        }

    async def _execute_step(self, workflow: AutonomousWorkflow, step: AutonomousWorkflowStep) -> str:
        now = datetime.now(UTC)
        if step.status in {"completed", "verified", "skipped"}:
            return "ok"
        if step.status == "running":
            # Crash recovery: re-run with the same idempotency key.
            pass
        step.status = "running"
        step.started_at = step.started_at or now
        await self._emit(workflow, "workflow.step.started", step_id=step.id, payload={"tool_id": step.tool_id})
        if step.step_type == "wait":
            await self._set_status(workflow, "waiting")
            workflow.next_run_at = now + timedelta(seconds=int((step.input or {}).get("delay_seconds") or 30))
            step.status = "waiting"
            return "waiting"
        tool_id = step.tool_id
        if not tool_id or tool_id not in TOOL_IDS:
            step.status = "failed"
            step.error_information = "unknown_or_invented_tool"
            await self._emit(workflow, "workflow.step.failed", step_id=step.id)
            return "failed"
        if tool_id in HUMAN_TOOLS:
            policy = (workflow.extra or {}).get("allow_human_escalation")
            if not policy:
                step.status = "failed"
                step.error_information = "human_escalation_not_enabled"
                return "failed"
            workflow.human_intervened = True
        arguments = dict(step.input or {})
        action_key = f"{step.idempotency_key or _hash_key(str(workflow.id), tool_id)}:{step.retry_count}"
        prior = await self._actions.get_by_idempotency(action_key)
        if prior and prior.status in {"ok", "completed"}:
            step.output = prior.result
            step.status = "verified" if prior.verified else "completed"
            step.verification_status = "verified" if prior.verified else "unverified"
            step.completed_at = now
            return "ok"
        allowlist = (workflow.extra or {}).get("authorized_tools")
        if allowlist is None:
            allowlist = [
                item.get("tool_id")
                for item in (workflow.plan or {}).get("steps", [])
                if item.get("tool_id")
            ]
        payload = await self._tools.execute(
            tool_id=tool_id,
            arguments=arguments,
            agent_id=workflow.agent_id,
            campaign_id=workflow.campaign_id,
            call_id=workflow.call_id,
            extra_allowlist=allowlist,
        )
        action = AutonomousWorkflowAction(
            id=uuid.uuid4(),
            tenant_id=self._tenant_id,
            workflow_id=workflow.id,
            step_id=step.id,
            tool_id=tool_id,
            status=str(payload.get("status") or "unknown"),
            verified=False,
            idempotency_key=action_key,
            arguments=arguments,
            result=payload,
            error_information=payload.get("error"),
        )
        try:
            await self._actions.create(action)
        except Exception:
            await self._db.flush()
            existing = await self._actions.get_by_idempotency(action_key)
            if existing:
                action = existing
                payload = existing.result or payload
        success = bool(payload.get("success")) and payload.get("status") == "ok"
        step.output = payload
        if not success:
            step.status = "failed"
            step.error_information = payload.get("error") or payload.get("status")
            if payload.get("configuration_required"):
                step.error_information = "configuration_required"
            await self._emit(
                workflow,
                "workflow.step.failed",
                step_id=step.id,
                payload={"status": payload.get("status"), "configuration_required": payload.get("configuration_required")},
            )
            self._remember(workflow, failure={"tool_id": tool_id, "error": step.error_information})
            return "failed"

        verified = await self._verify_step(workflow, step, payload)
        action.verified = verified
        action.status = "verified" if verified else "verification_failed"
        if not verified:
            step.status = "failed"
            step.verification_status = "verification_failed"
            step.error_information = "verification_failed"
            await self._emit(workflow, "workflow.step.failed", step_id=step.id, payload={"reason": "verification_failed"})
            return "failed"
        step.status = "verified"
        step.verification_status = "verified"
        step.completed_at = now
        await self._emit(workflow, "workflow.step.completed", step_id=step.id, payload={"tool_id": tool_id})
        await self._emit(workflow, "workflow.step.verified", step_id=step.id, payload={"tool_id": tool_id})
        message = customer_safe_message({"tool_id": tool_id, "status": "ok"}, verified=True)
        self._remember(workflow, completed={"tool_id": tool_id, "message": message})
        return "ok"

    async def _verify_step(
        self,
        workflow: AutonomousWorkflow,
        step: AutonomousWorkflowStep,
        payload: dict[str, Any],
    ) -> bool:
        if not step.verify_tool_id:
            return bool(payload.get("verified", True) and payload.get("success"))
        await self._set_status(workflow, "verifying")
        verify_args = dict(step.input or {})
        if isinstance(payload.get("result"), dict):
            verify_args = {**verify_args, **{k: v for k, v in payload["result"].items() if k in {"id", "booking_id", "appointment_id", "query"}}}
        allowlist = (workflow.extra or {}).get("authorized_tools")
        if allowlist is None:
            allowlist = [
                item.get("tool_id")
                for item in (workflow.plan or {}).get("steps", [])
                if item.get("tool_id")
            ]
        check = await self._tools.execute(
            tool_id=step.verify_tool_id,
            arguments=verify_args,
            agent_id=workflow.agent_id,
            campaign_id=workflow.campaign_id,
            call_id=workflow.call_id,
            extra_allowlist=allowlist,
        )
        ok = bool(check.get("success")) and check.get("status") == "ok"
        await self._set_status(workflow, "executing")
        step.output = {"execution": payload, "verification": check}
        return ok

    async def _recover(self, workflow: AutonomousWorkflow, step: AutonomousWorkflowStep) -> bool:
        if step.retry_count >= workflow.maximum_retries:
            return False
        tool_id = step.tool_id or ""
        error = step.error_information or ""
        if error == "configuration_required":
            return False
        if tool_id in DANGEROUS_TOOLS and error != "verification_failed":
            alternate = dict(step.input or {})
            if "alternate_slot" not in alternate and any(token in workflow.customer_request.lower() for token in ("wednesday", "thursday", "friday")):
                alternate["alternate_slot"] = "next_authorized_slot"
                step.input = alternate
                step.retry_count += 1
                step.status = "pending"
                step.error_information = None
                await self._set_status(workflow, "retrying")
                await self._emit(workflow, "workflow.step.retrying", step_id=step.id, payload={"strategy": "alternate_slot"})
                await self._set_status(workflow, "executing")
                return True
            return False
        if tool_id in RETRYABLE_TOOLS or error in {"execution_error", "timeout", "verification_failed"}:
            step.retry_count += 1
            step.status = "pending"
            step.error_information = None
            await self._set_status(workflow, "retrying")
            await self._emit(workflow, "workflow.step.retrying", step_id=step.id, payload={"attempt": step.retry_count})
            await self._set_status(workflow, "executing")
            return True
        return False

    async def _should_wait_for_call(self, workflow: AutonomousWorkflow, step: AutonomousWorkflowStep) -> bool:
        if not step.defer_until_call_end or not workflow.call_id:
            return False
        call = await self._calls.get_by_id(workflow.call_id)
        if call is None:
            return False
        return call.status not in TERMINAL_STATUSES

    def _next_step(self, steps: list[AutonomousWorkflowStep]) -> AutonomousWorkflowStep | None:
        for step in steps:
            if step.status in {"pending", "retrying", "running", "waiting"}:
                return step
        return None

    async def _complete(self, workflow: AutonomousWorkflow, outcome: str) -> None:
        workflow.outcome = outcome
        workflow.completed_at = datetime.now(UTC)
        await self._set_status(workflow, "completed")
        await self._emit(workflow, "workflow.completed", payload={"outcome": outcome})
        await self._notify_customer(workflow, "customer.workflow_completed", outcome)

    async def _fail(self, workflow: AutonomousWorkflow, reason: str) -> None:
        workflow.error_information = reason
        workflow.failed_at = datetime.now(UTC)
        workflow.outcome = "failed"
        policy = (workflow.extra or {}).get("allow_human_escalation")
        if policy:
            workflow.human_intervened = True
        await self._set_status(workflow, "failed")
        await self._emit(workflow, "workflow.failed", payload={"reason": reason})
        await self._notify_customer(workflow, "customer.workflow_failed", reason)

    async def _notify_customer(self, workflow: AutonomousWorkflow, event_type: str, outcome: str) -> None:
        extra = workflow.extra or {}
        customer_id = extra.get("customer_id")
        if not customer_id:
            return
        from uuid import UUID as _UUID
        from app.modules.customers.events import emit_customer_event
        from app.modules.customers.service import CustomerService

        cid = _UUID(str(customer_id))
        await emit_customer_event(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=cid,
            event_type=event_type,
            workflow_id=workflow.id,
            journey_id=_UUID(str(extra["journey_id"])) if extra.get("journey_id") else None,
            source="system",
            outcome=outcome,
            payload={"workflow_id": str(workflow.id), "status": workflow.status},
            dedup_key=f"{event_type}:{workflow.id}",
        )
        if extra.get("journey_id") and event_type == "customer.workflow_completed":
            try:
                await CustomerService(self._db, self._tenant_id).advance_journey(_UUID(str(extra["journey_id"])))
            except Exception:
                logger.exception("Failed to advance journey after workflow %s", workflow.id)

    async def _set_status(self, workflow: AutonomousWorkflow, target: str) -> None:
        try:
            workflow.status = apply_transition(workflow.status, target)
        except InvalidWorkflowTransition:
            if workflow.status == target:
                return
            raise
        workflow.current_state = workflow.status
        workflow.updated_at = datetime.now(UTC)
        await self._db.flush()
        try:
            from app.core.observability.metrics import increment, observe_ms

            if target == "completed":
                await increment("workflows_completed")
                if workflow.created_at:
                    elapsed = datetime.now(UTC) - workflow.created_at
                    await observe_ms(
                        "workflow_duration_ms_sum",
                        "workflow_duration_count",
                        int(elapsed.total_seconds() * 1000),
                    )
            elif target == "failed":
                await increment("workflows_failed")
        except Exception:
            pass

    async def _require(self, workflow_id: UUID) -> AutonomousWorkflow:
        workflow = await self._workflows.get_by_id(workflow_id)
        if workflow is None:
            raise NotFoundError("AutonomousWorkflow", str(workflow_id))
        return workflow

    async def _emit(
        self,
        workflow: AutonomousWorkflow,
        event_type: str,
        *,
        step_id: UUID | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await emit_execution_event(
            self._db,
            tenant_id=self._tenant_id,
            workflow_id=workflow.id,
            event_type=event_type,
            call_id=workflow.call_id,
            step_id=step_id,
            payload=payload,
        )

    def _remember(self, workflow: AutonomousWorkflow, **updates: Any) -> None:
        memory = dict(workflow.memory or {})
        for key, value in updates.items():
            bucket = list(memory.get(key) or [])
            bucket.append(value)
            memory[key] = bucket[-20:]
        workflow.memory = memory

    def _to_response(self, workflow: AutonomousWorkflow, steps: list[AutonomousWorkflowStep]) -> WorkflowResponse:
        return WorkflowResponse(
            id=workflow.id,
            tenant_id=workflow.tenant_id,
            call_id=workflow.call_id,
            contact_id=workflow.contact_id,
            campaign_id=workflow.campaign_id,
            agent_id=workflow.agent_id,
            workflow_type=workflow.workflow_type,
            channel=workflow.channel,
            customer_request=workflow.customer_request,
            current_state=workflow.current_state,
            status=workflow.status,
            priority=workflow.priority,
            attempt_count=workflow.attempt_count,
            maximum_steps=workflow.maximum_steps,
            maximum_retries=workflow.maximum_retries,
            current_step=workflow.current_step,
            human_intervened=workflow.human_intervened,
            recovered=workflow.recovered,
            continue_after_call=workflow.continue_after_call,
            plan=workflow.plan,
            memory=workflow.memory,
            error_information=workflow.error_information,
            outcome=workflow.outcome,
            started_at=workflow.started_at,
            completed_at=workflow.completed_at,
            failed_at=workflow.failed_at,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
            steps=[WorkflowStepResponse.model_validate(step) for step in steps],
        )


def request_is_executable(text: str | None) -> bool:
    return should_create_workflow(text)
