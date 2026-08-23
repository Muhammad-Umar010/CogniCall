"""Tenant-scoped AI workforce orchestration service."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, ForbiddenError, NotFoundError
from app.models import (
    Agent,
    AgentHandoff,
    Call,
    CallCostRecord,
    CallQualityRecord,
    OptimizationRecommendation,
    RoutingDecision,
    RoutingRule,
    Workforce,
    WorkforceAgent,
    WorkforceExperiment,
    WorkforceStatistics,
    WorkforceWorkflow,
    WorkflowExecution,
    WorkflowVersion,
)
from app.modules.autonomy.safety import classify_change
from app.modules.campaigns.catalog import DEFAULT_ENABLED_TOOLS, get_tool_definition
from app.modules.workforce.capabilities import (
    KNOWN_CAPABILITIES,
    capability_profile,
    detect_intent,
    normalize_capabilities,
    normalize_domains,
    normalize_languages,
)
from app.modules.workforce.context import ConversationContextBuilder
from app.modules.workforce.events import emit_workforce_event
from app.modules.workforce.routing import RoutingRequest, candidate_from_agent, route_conversation
from app.modules.workforce.schemas import (
    AgentCapabilityUpdateRequest,
    ExperimentCreateRequest,
    HandoffRequest,
    HandoffResponse,
    RouteRequest,
    RoutingDecisionResponse,
    RoutingRuleCreateRequest,
    RoutingRuleResponse,
    WorkforceAgentAssignRequest,
    WorkforceAgentResponse,
    WorkforceCreateRequest,
    WorkforceResponse,
    WorkforceUpdateRequest,
    WorkflowCreateRequest,
    WorkflowExecuteRequest,
    WorkflowExecutionResponse,
    WorkflowResponse,
    WorkflowUpdateRequest,
)
from app.repositories.agent import AgentRepository
from app.repositories.call import CallRepository
from app.repositories.campaign import AgentToolRepository, CampaignAssignmentRepository, CampaignRepository
from app.repositories.workforce import (
    AgentCapabilityRepository,
    AgentHandoffRepository,
    ConversationContextRepository,
    RoutingDecisionRepository,
    RoutingRuleRepository,
    WorkforceAgentRepository,
    WorkforceEventRepository,
    WorkforceExperimentRepository,
    WorkforceRepository,
    WorkforceStatisticsRepository,
    WorkforceWorkflowRepository,
    WorkflowExecutionRepository,
    WorkflowVersionRepository,
)
from app.utils.pagination import build_paginated_response

LIFECYCLE = {
    "draft": {"active", "archived"},
    "active": {"paused", "archived"},
    "paused": {"active", "archived"},
    "archived": set(),
}
HANDOFF_OPEN = {"requested", "validated", "accepted", "transferring"}
MIN_EXPERIMENT_SAMPLES = 10
QUALITY_WIN_DELTA = 12.0


class WorkforceService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._workforces = WorkforceRepository(db, tenant_id)
        self._members = WorkforceAgentRepository(db, tenant_id)
        self._caps = AgentCapabilityRepository(db, tenant_id)
        self._rules = RoutingRuleRepository(db, tenant_id)
        self._decisions = RoutingDecisionRepository(db, tenant_id)
        self._handoffs = AgentHandoffRepository(db, tenant_id)
        self._contexts = ConversationContextRepository(db, tenant_id)
        self._workflows = WorkforceWorkflowRepository(db, tenant_id)
        self._versions = WorkflowVersionRepository(db, tenant_id)
        self._executions = WorkflowExecutionRepository(db, tenant_id)
        self._stats = WorkforceStatisticsRepository(db, tenant_id)
        self._experiments = WorkforceExperimentRepository(db, tenant_id)
        self._events = WorkforceEventRepository(db, tenant_id)
        self._agents = AgentRepository(db, tenant_id)
        self._calls = CallRepository(db, tenant_id)
        self._campaigns = CampaignRepository(db, tenant_id)
        self._tools = AgentToolRepository(db, tenant_id)
        self._assignments = CampaignAssignmentRepository(db, tenant_id)
        self._context_builder = ConversationContextBuilder(db, tenant_id)

    def _to_workforce(self, row: Workforce) -> WorkforceResponse:
        return WorkforceResponse.model_validate(row)

    async def _get_workforce(self, workforce_id: UUID) -> Workforce:
        row = await self._workforces.get_by_id(workforce_id)
        if row is None:
            raise NotFoundError("Workforce", str(workforce_id))
        return row

    async def _emit(self, event_type: str, workforce_id: UUID | None = None, call_id: UUID | None = None, payload: dict | None = None, dedup_key: str | None = None) -> None:
        await emit_workforce_event(
            self._db,
            tenant_id=self._tenant_id,
            event_type=event_type,
            workforce_id=workforce_id,
            call_id=call_id,
            payload=payload,
            dedup_key=dedup_key,
        )

    async def _ensure_stats(self, workforce_id: UUID) -> WorkforceStatistics:
        row = await self._stats.get_for_workforce(workforce_id)
        if row is None:
            row = await self._stats.create(
                WorkforceStatistics(tenant_id=self._tenant_id, workforce_id=workforce_id)
            )
        return row

    async def create_workforce(self, data: WorkforceCreateRequest) -> WorkforceResponse:
        existing = await self._workforces.get_by_name(data.name)
        if existing is not None:
            raise ConflictError("A workforce with this name already exists")
        fallback = data.fallback_policy or {"allow_human_escalation": False}
        created = await self._workforces.create(
            Workforce(
                tenant_id=self._tenant_id,
                name=data.name,
                description=data.description,
                status="draft",
                routing_config=data.routing_config or {},
                performance_config=data.performance_config or {},
                fallback_policy=fallback,
            )
        )
        await self._ensure_stats(created.id)
        await self._emit("workforce.created", created.id, payload={"name": created.name, "status": created.status})
        return self._to_workforce(created)

    async def list_workforces(self, page: int = 1, page_size: int = 20) -> dict:
        total = await self._workforces.count()
        rows = await self._workforces.list_all(offset=(page - 1) * page_size, limit=page_size)
        return build_paginated_response([self._to_workforce(row) for row in rows], total, page, page_size)

    async def get_workforce(self, workforce_id: UUID) -> WorkforceResponse:
        return self._to_workforce(await self._get_workforce(workforce_id))

    async def update_workforce(self, workforce_id: UUID, data: WorkforceUpdateRequest) -> WorkforceResponse:
        row = await self._get_workforce(workforce_id)
        updates = data.model_dump(exclude_unset=True)
        if "name" in updates and updates["name"] != row.name:
            clash = await self._workforces.get_by_name(updates["name"])
            if clash is not None:
                raise ConflictError("A workforce with this name already exists")
        await self._workforces.update_fields(row, **updates)
        await self._emit("workforce.updated", row.id, payload={"status": row.status})
        return self._to_workforce(row)

    async def _transition(self, workforce_id: UUID, target: str) -> WorkforceResponse:
        row = await self._get_workforce(workforce_id)
        if row.status == target:
            return self._to_workforce(row)
        if target not in LIFECYCLE.get(row.status, set()):
            raise ConflictError(f"Cannot move workforce from {row.status} to {target}")
        row.status = target
        await self._db.flush()
        await self._db.refresh(row)
        await self._emit("workforce.updated", row.id, payload={"status": row.status})
        return self._to_workforce(row)

    async def activate(self, workforce_id: UUID) -> WorkforceResponse:
        return await self._transition(workforce_id, "active")

    async def pause(self, workforce_id: UUID) -> WorkforceResponse:
        return await self._transition(workforce_id, "paused")

    async def archive(self, workforce_id: UUID) -> WorkforceResponse:
        return await self._transition(workforce_id, "archived")

    async def assign_agent(self, workforce_id: UUID, data: WorkforceAgentAssignRequest) -> WorkforceAgentResponse:
        workforce = await self._get_workforce(workforce_id)
        agent = await self._agents.get_by_id(data.agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(data.agent_id))
        existing = await self._members.get_membership(workforce.id, agent.id)
        if existing is not None:
            existing.priority = data.priority
            existing.max_concurrency = data.max_concurrency
            existing.availability = data.availability
            existing.campaign_compatibility = [str(item) for item in data.campaign_compatibility or []]
            await self._db.flush()
            await self._db.refresh(existing)
            membership = existing
        else:
            membership = await self._members.create(
                WorkforceAgent(
                    tenant_id=self._tenant_id,
                    workforce_id=workforce.id,
                    agent_id=agent.id,
                    priority=data.priority,
                    max_concurrency=data.max_concurrency,
                    availability=data.availability,
                    campaign_compatibility=[str(item) for item in data.campaign_compatibility or []],
                )
            )
        await self._emit("agent.capacity.changed", workforce.id, payload={"agent_id": str(agent.id)})
        return await self._member_response(membership, agent)

    async def list_agents(self, workforce_id: UUID) -> list[WorkforceAgentResponse]:
        await self._get_workforce(workforce_id)
        rows = await self._members.list_for_workforce(workforce_id)
        results = []
        for row in rows:
            agent = await self._agents.get_by_id(row.agent_id)
            if agent is not None:
                results.append(await self._member_response(row, agent))
        return results

    async def _member_response(self, membership: WorkforceAgent, agent: Agent) -> WorkforceAgentResponse:
        profile = capability_profile(agent)
        tools = await self._tools.enabled_tool_ids(agent.id)
        active = await self._calls.count_active_for_agent(agent.id)
        return WorkforceAgentResponse(
            id=membership.id,
            workforce_id=membership.workforce_id,
            agent_id=agent.id,
            agent_name=agent.name,
            priority=membership.priority,
            max_concurrency=membership.max_concurrency,
            availability=membership.availability,
            capabilities=profile["capabilities"],
            languages=profile["languages"],
            knowledge_domains=profile["knowledge_domains"],
            authorized_tools=tools or list(DEFAULT_ENABLED_TOOLS),
            active_calls=active,
        )

    async def update_agent_capabilities(
        self, agent_id: UUID, data: AgentCapabilityUpdateRequest
    ) -> dict[str, Any]:
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        capabilities = normalize_capabilities(data.capabilities)
        unknown = [item for item in data.capabilities if item not in KNOWN_CAPABILITIES]
        if unknown:
            raise ConflictError(f"Unknown capabilities: {', '.join(unknown)}")
        agent.capabilities = capabilities
        if data.supported_languages is not None:
            agent.supported_languages = normalize_languages(data.supported_languages, fallback=agent.language)
        if data.knowledge_domains is not None:
            agent.knowledge_domains = normalize_domains(data.knowledge_domains)
        if data.max_concurrency is not None:
            agent.max_concurrency = data.max_concurrency
        if data.availability is not None:
            agent.availability = data.availability
        if data.routing_priority is not None:
            agent.routing_priority = data.routing_priority
        await self._caps.replace_for_agent(agent.id, capabilities)
        await self._db.flush()
        await self._db.refresh(agent)
        return {
            "agent_id": str(agent.id),
            **capability_profile(agent),
            "authorized_tools": await self._tools.enabled_tool_ids(agent.id),
        }

    async def get_agent_capabilities(self, agent_id: UUID) -> dict[str, Any]:
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        active = await self._calls.count_active_for_agent(agent.id)
        profile = capability_profile(agent)
        utilization = round(min(100.0, (active / max(profile["max_concurrency"], 1)) * 100), 2)
        return {
            "agent_id": str(agent.id),
            **profile,
            "authorized_tools": await self._tools.enabled_tool_ids(agent.id),
            "active_calls": active,
            "utilization": utilization,
        }

    async def create_rule(self, workforce_id: UUID, data: RoutingRuleCreateRequest) -> RoutingRuleResponse:
        await self._get_workforce(workforce_id)
        if data.target_agent_id is not None:
            agent = await self._agents.get_by_id(data.target_agent_id)
            if agent is None:
                raise NotFoundError("Agent", str(data.target_agent_id))
        row = await self._rules.create(
            RoutingRule(
                tenant_id=self._tenant_id,
                workforce_id=workforce_id,
                name=data.name,
                priority=data.priority,
                match=data.match,
                target_agent_id=data.target_agent_id,
                target_capability=data.target_capability,
                enabled=data.enabled,
            )
        )
        return RoutingRuleResponse.model_validate(row)

    async def list_rules(self, workforce_id: UUID) -> list[RoutingRuleResponse]:
        await self._get_workforce(workforce_id)
        return [RoutingRuleResponse.model_validate(row) for row in await self._rules.list_for_workforce(workforce_id)]

    async def _resolve_workforce(self, workforce_id: UUID | None, campaign_id: UUID | None, call: Call | None) -> Workforce | None:
        if workforce_id is not None:
            return await self._get_workforce(workforce_id)
        if call is not None and call.workforce_id is not None:
            return await self._workforces.get_by_id(call.workforce_id)
        if campaign_id is not None:
            campaign = await self._campaigns.get_by_id(campaign_id)
            if campaign and campaign.workforce_id:
                return await self._workforces.get_by_id(campaign.workforce_id)
        active = await self._workforces.list_by_status(("active",))
        return active[0] if active else None

    async def _candidates(self, workforce: Workforce) -> list:
        members = await self._members.list_for_workforce(workforce.id)
        candidates = []
        for member in members:
            agent = await self._agents.get_by_id(member.agent_id)
            if agent is None:
                continue
            tools = await self._tools.enabled_tool_ids(agent.id)
            if not tools:
                tools = list(DEFAULT_ENABLED_TOOLS)
            assignments = await self._assignments.list_for_agent(agent.id)
            campaign_ids = [str(item.campaign_id) for item in assignments]
            if member.campaign_compatibility:
                campaign_ids = [item for item in campaign_ids if item in {str(x) for x in member.campaign_compatibility}] or [
                    str(item) for item in member.campaign_compatibility
                ]
            active = await self._calls.count_active_for_agent(agent.id)
            quality = None
            score_row = (
                await self._db.execute(
                    select(func.avg(CallQualityRecord.quality_score)).where(
                        CallQualityRecord.tenant_id == self._tenant_id,
                        CallQualityRecord.agent_id == agent.id,
                    )
                )
            ).scalar_one_or_none()
            if score_row is not None:
                quality = float(score_row)
            candidates.append(
                candidate_from_agent(
                    agent,
                    authorized_tools=tools,
                    active_calls=active,
                    campaign_ids=campaign_ids,
                    membership_priority=member.priority,
                    membership_concurrency=member.max_concurrency,
                    membership_availability=member.availability,
                    quality_score=quality,
                )
            )
        return candidates

    async def _experiment_allocation(self, workforce: Workforce, seed: str) -> dict | None:
        experiment = await self._experiments.get_running(workforce.id)
        if experiment is None:
            return None
        control_pct = int((experiment.traffic_split or {}).get("control") or 50)
        digest = int(hashlib.sha256(f"{experiment.id}:{seed}".encode()).hexdigest()[:8], 16) % 100
        arm = "control" if digest < control_pct else "variant"
        allocation = experiment.control_allocation if arm == "control" else experiment.variant_allocation
        return {"arm": arm, "agent_weights": allocation.get("agent_weights") or allocation, "experiment_id": str(experiment.id)}

    async def route(self, workforce_id: UUID | None, data: RouteRequest) -> RoutingDecisionResponse:
        call = await self._calls.get_by_id(data.call_id) if data.call_id else None
        workforce = await self._resolve_workforce(workforce_id, data.campaign_id, call)
        if workforce is None:
            raise NotFoundError("Workforce", "active")
        if workforce.status not in {"active", "paused"} and data.call_id:
            # paused still routes existing conversations; new campaigns should be active
            pass
        candidates = await self._candidates(workforce)
        seed = str(data.call_id or data.conversation_id or workforce.id)
        experiment = await self._experiment_allocation(workforce, seed)
        rules = [
            {
                "id": row.id,
                "priority": row.priority,
                "match": row.match or {},
                "target_agent_id": row.target_agent_id,
                "target_capability": row.target_capability,
                "enabled": row.enabled,
            }
            for row in await self._rules.list_for_workforce(workforce.id)
        ]
        result = route_conversation(
            candidates=candidates,
            request=RoutingRequest(
                intent=data.intent,
                utterance=data.utterance,
                required_capabilities=data.required_capabilities or [],
                language=data.language,
                required_knowledge=data.required_knowledge or [],
                required_tools=data.required_tools or [],
                campaign_id=data.campaign_id or (call.campaign_id if call else None),
                phone_number=data.phone_number or (call.phone_number if call else None),
                customer_priority=data.customer_priority,
                suggested_agent_id=data.suggested_agent_id,
                exclude_agent_ids=data.exclude_agent_ids or [],
                experiment_allocation=experiment,
            ),
            rules=rules,
            experiment_seed=seed,
        )
        decision = await self._decisions.create(
            RoutingDecision(
                tenant_id=self._tenant_id,
                workforce_id=workforce.id,
                call_id=data.call_id,
                conversation_id=data.conversation_id,
                selected_agent_id=result.selected_agent_id,
                candidate_agents=result.candidate_agents,
                intent=result.intent,
                required_capabilities=result.required_capabilities,
                language=result.language,
                routing_reason=result.routing_reason,
                routing_rule_id=result.routing_rule_id,
                confidence=result.confidence,
                outcome=result.outcome,
            )
        )
        stats = await self._ensure_stats(workforce.id)
        stats.routing_volume += 1
        if result.outcome == "selected":
            stats.routing_successes += 1
            await self._emit(
                "workforce.call.routed",
                workforce.id,
                call_id=data.call_id,
                payload={
                    "agent_id": str(result.selected_agent_id) if result.selected_agent_id else None,
                    "reason": result.routing_reason,
                    "intent": result.intent,
                },
            )
        else:
            await self._emit(
                "workforce.routing.failed",
                workforce.id,
                call_id=data.call_id,
                payload={"reason": result.routing_reason, "intent": result.intent},
            )
        if call is not None:
            call.workforce_id = workforce.id
            if result.selected_agent_id is not None and call.status in {
                "queued",
                "initiating",
                "initiated",
                "ringing",
                "in_progress",
            }:
                # Initial routing may assign the agent; mid-call changes go through handoff.
                if call.status != "in_progress":
                    call.agent_id = result.selected_agent_id
            if experiment:
                call.experiment_variant = experiment.get("arm")
            await self._db.flush()
        return RoutingDecisionResponse.model_validate(decision)

    async def list_decisions(self, workforce_id: UUID, limit: int = 100) -> list[RoutingDecisionResponse]:
        await self._get_workforce(workforce_id)
        rows = await self._decisions.list_for_workforce(workforce_id, limit=limit)
        return [RoutingDecisionResponse.model_validate(row) for row in rows]

    async def routing_analytics(self, workforce_id: UUID) -> dict[str, Any]:
        await self._get_workforce(workforce_id)
        stats = await self._ensure_stats(workforce_id)
        decisions = await self._decisions.list_for_workforce(workforce_id, limit=500)
        reasons: dict[str, int] = {}
        for row in decisions:
            reasons[row.routing_reason] = reasons.get(row.routing_reason, 0) + 1
        return {
            "routing_volume": stats.routing_volume,
            "routing_successes": stats.routing_successes,
            "routing_success_rate": round((stats.routing_successes / stats.routing_volume) * 100, 2)
            if stats.routing_volume
            else 0.0,
            "handoff_count": stats.handoff_count,
            "handoff_successes": stats.handoff_successes,
            "reasons": reasons,
        }

    async def initiate_handoff(self, workforce_id: UUID | None, data: HandoffRequest) -> HandoffResponse:
        call = await self._calls.get_by_id(data.call_id)
        if call is None:
            raise NotFoundError("Call", str(data.call_id))
        if data.idempotency_key:
            existing = await self._handoffs.get_by_idempotency(data.idempotency_key)
            if existing is not None:
                return await self._handoff_response(existing)
        open_item = await self._handoffs.get_open_for_call(call.id)
        if open_item is not None:
            return await self._handoff_response(open_item)
        workforce = await self._resolve_workforce(workforce_id, call.campaign_id, call)
        source_id = call.agent_id
        handoff = await self._handoffs.create(
            AgentHandoff(
                tenant_id=self._tenant_id,
                workforce_id=workforce.id if workforce else None,
                call_id=call.id,
                source_agent_id=source_id,
                destination_agent_id=data.destination_agent_id,
                status="requested",
                reason=data.reason or data.intent or "intent_change",
                idempotency_key=data.idempotency_key,
            )
        )
        await self._emit(
            "agent.handoff.started",
            workforce.id if workforce else None,
            call_id=call.id,
            payload={"handoff_id": str(handoff.id), "source_agent_id": str(source_id)},
        )
        return await self._complete_handoff(handoff, call, workforce, data)

    async def _complete_handoff(self, handoff, call: Call, workforce: Workforce | None, data: HandoffRequest) -> HandoffResponse:
        exclude = [call.agent_id] if call.agent_id else []
        destination = data.destination_agent_id
        if destination is not None:
            dest_agent = await self._agents.get_by_id(destination)
            if dest_agent is None or dest_agent.tenant_id != self._tenant_id:
                destination = None
        if destination is None and workforce is not None:
            routed = await self.route(
                workforce.id,
                RouteRequest(
                    utterance=data.utterance,
                    intent=data.intent,
                    required_capabilities=data.required_capabilities,
                    call_id=call.id,
                    campaign_id=call.campaign_id,
                    suggested_agent_id=data.suggested_agent_id,
                    exclude_agent_ids=exclude,
                ),
            )
            destination = routed.selected_agent_id
        handoff.status = "validated"
        if destination is None:
            recovered = await self._recover_destination(workforce, call, exclude, data)
            destination = recovered
        if destination is None:
            handoff.status = "failed"
            handoff.failure_reason = "no_qualified_agent"
            await self._db.flush()
            policy = (workforce.fallback_policy if workforce else None) or {}
            if policy.get("allow_human_escalation"):
                from app.modules.handoff.schemas import HandoffRequest as HumanHandoffRequest
                from app.modules.handoff.service import HandoffService

                await HandoffService(self._db, self._tenant_id, None).escalate(
                    call.id, HumanHandoffRequest(reason="no_qualified_ai_agent")
                )
            return await self._handoff_response(handoff)

        dest_agent = await self._agents.get_by_id(destination)
        if dest_agent is None:
            handoff.status = "failed"
            handoff.failure_reason = "destination_missing"
            await self._db.flush()
            return await self._handoff_response(handoff)

        handoff.destination_agent_id = dest_agent.id
        handoff.status = "accepted"
        context = await self._context_builder.build_for_call(
            call,
            utterance=data.utterance,
            source_agent_id=handoff.source_agent_id,
            extra=data.extra_context,
        )
        handoff.context_id = context.id
        handoff.status = "transferring"
        previous_agent = call.agent_id
        call.agent_id = dest_agent.id
        if workforce is not None:
            call.workforce_id = workforce.id
        handoff.status = "completed"
        await self._db.flush()
        if workforce is not None:
            stats = await self._ensure_stats(workforce.id)
            stats.handoff_count += 1
            stats.handoff_successes += 1
        await self._emit(
            "agent.handoff.completed",
            workforce.id if workforce else None,
            call_id=call.id,
            payload={
                "handoff_id": str(handoff.id),
                "source_agent_id": str(previous_agent) if previous_agent else None,
                "destination_agent_id": str(dest_agent.id),
                "intent": data.intent,
            },
            dedup_key=f"handoff-complete:{handoff.id}",
        )
        return await self._handoff_response(handoff)

    async def _recover_destination(
        self,
        workforce: Workforce | None,
        call: Call,
        exclude: list[UUID],
        data: HandoffRequest,
    ) -> UUID | None:
        if workforce is None:
            return None
        members = await self._members.list_for_workforce(workforce.id)
        for member in members:
            if member.agent_id in exclude:
                continue
            agent = await self._agents.get_by_id(member.agent_id)
            if agent is None or not agent.is_active:
                continue
            return agent.id
        return None

    async def recover_call(self, call_id: UUID, *, reason: str, failed_agent_id: UUID | None = None) -> HandoffResponse:
        call = await self._calls.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        workforce = await self._resolve_workforce(None, call.campaign_id, call)
        exclude = [failed_agent_id or call.agent_id]
        if workforce is not None:
            stats = await self._ensure_stats(workforce.id)
            stats.recovery_count += 1
        return await self.initiate_handoff(
            workforce.id if workforce else None,
            HandoffRequest(
                call_id=call.id,
                reason=reason,
                exclude_agent_ids=None,
                utterance=reason,
                extra_context={"unresolved_issue": reason, "recovery": True},
                idempotency_key=f"recover:{call.id}:{failed_agent_id or call.agent_id}",
            ),
        )

    async def _handoff_response(self, handoff) -> HandoffResponse:
        context_payload = None
        tools: list[str] = []
        if handoff.context_id:
            context = await self._contexts.get_by_id(handoff.context_id)
            if context is not None:
                context_payload = self._context_builder.as_payload(context)
        if handoff.destination_agent_id:
            tools = await self._tools.enabled_tool_ids(handoff.destination_agent_id)
        await self._db.refresh(handoff)
        return HandoffResponse(
            id=handoff.id,
            tenant_id=handoff.tenant_id,
            workforce_id=handoff.workforce_id,
            call_id=handoff.call_id,
            source_agent_id=handoff.source_agent_id,
            destination_agent_id=handoff.destination_agent_id,
            status=handoff.status,
            reason=handoff.reason,
            context=context_payload,
            authorized_tools=tools,
            failure_reason=handoff.failure_reason,
            created_at=handoff.created_at,
            updated_at=handoff.updated_at,
        )

    async def get_handoff(self, handoff_id: UUID) -> HandoffResponse:
        row = await self._handoffs.get_by_id(handoff_id)
        if row is None:
            raise NotFoundError("AgentHandoff", str(handoff_id))
        return await self._handoff_response(row)

    async def list_handoffs(self, call_id: UUID) -> list[HandoffResponse]:
        rows = await self._handoffs.list_for_call(call_id)
        return [await self._handoff_response(row) for row in rows]

    async def customer_context(self, call_id: UUID) -> dict[str, Any]:
        call = await self._calls.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        latest = await self._contexts.latest_for_call(call.id)
        payload = self._context_builder.as_payload(latest) if latest else {}
        history = []
        if call.phone_number:
            previous = await self._calls.list_recent_by_phone(call.phone_number, limit=5)
            history = [
                {
                    "call_id": str(item.id),
                    "disposition": item.disposition,
                    "resolution_outcome": item.resolution_outcome,
                    "agent_id": str(item.agent_id),
                    "created_at": item.created_at.isoformat() if item.created_at else None,
                }
                for item in previous
                if item.id != call.id
            ]
        payload["previous_calls"] = history
        return payload

    async def create_workflow(self, workforce_id: UUID, data: WorkflowCreateRequest) -> WorkflowResponse:
        await self._get_workforce(workforce_id)
        self._validate_definition(data.definition)
        workflow = await self._workflows.create(
            WorkforceWorkflow(
                tenant_id=self._tenant_id,
                workforce_id=workforce_id,
                name=data.name,
                status="draft",
                current_version=1,
            )
        )
        version = await self._versions.create(
            WorkflowVersion(
                tenant_id=self._tenant_id,
                workflow_id=workflow.id,
                version=1,
                definition=data.definition,
                status="draft",
            )
        )
        return WorkflowResponse(
            id=workflow.id,
            workforce_id=workflow.workforce_id,
            name=workflow.name,
            status=workflow.status,
            current_version=workflow.current_version,
            definition=version.definition,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
        )

    def _validate_definition(self, definition: dict) -> list[dict]:
        steps = definition.get("steps") if isinstance(definition, dict) else None
        if not isinstance(steps, list) or not steps:
            raise ConflictError("Workflow definition must include a non-empty steps list")
        allowed = {"route", "handoff", "tool", "complete"}
        for index, step in enumerate(steps):
            if not isinstance(step, dict) or step.get("type") not in allowed:
                raise ConflictError(f"Unsupported workflow step at index {index}")
            if step["type"] == "tool" and not step.get("tool_id"):
                raise ConflictError("Tool steps require tool_id")
            if step["type"] == "tool" and get_tool_definition(str(step["tool_id"])) is None:
                raise ConflictError(f"Unknown tool {step['tool_id']}")
        return steps

    async def update_workflow(self, workflow_id: UUID, data: WorkflowUpdateRequest) -> WorkflowResponse:
        workflow = await self._workflows.get_by_id(workflow_id)
        if workflow is None:
            raise NotFoundError("WorkforceWorkflow", str(workflow_id))
        if data.name:
            workflow.name = data.name
        definition = data.definition
        if definition is not None:
            self._validate_definition(definition)
            next_version = workflow.current_version + 1
            await self._versions.create(
                WorkflowVersion(
                    tenant_id=self._tenant_id,
                    workflow_id=workflow.id,
                    version=next_version,
                    definition=definition,
                    status="draft",
                )
            )
            workflow.current_version = next_version
            workflow.status = "draft"
        await self._db.flush()
        await self._db.refresh(workflow)
        latest = (await self._versions.list_for_workflow(workflow.id))[0]
        return WorkflowResponse(
            id=workflow.id,
            workforce_id=workflow.workforce_id,
            name=workflow.name,
            status=workflow.status,
            current_version=workflow.current_version,
            definition=latest.definition,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
        )

    async def publish_workflow(self, workflow_id: UUID) -> WorkflowResponse:
        workflow = await self._workflows.get_by_id(workflow_id)
        if workflow is None:
            raise NotFoundError("WorkforceWorkflow", str(workflow_id))
        versions = await self._versions.list_for_workflow(workflow.id)
        if not versions:
            raise ConflictError("Workflow has no versions to publish")
        current = versions[0]
        for item in versions:
            if item.status == "published":
                item.status = "superseded"
        current.status = "published"
        workflow.status = "published"
        await self._db.flush()
        await self._db.refresh(workflow)
        await self._db.refresh(current)
        return WorkflowResponse(
            id=workflow.id,
            workforce_id=workflow.workforce_id,
            name=workflow.name,
            status=workflow.status,
            current_version=workflow.current_version,
            definition=current.definition,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
        )

    async def list_workflows(self, workforce_id: UUID) -> list[WorkflowResponse]:
        await self._get_workforce(workforce_id)
        results = []
        for workflow in await self._workflows.list_for_workforce(workforce_id):
            versions = await self._versions.list_for_workflow(workflow.id)
            definition = versions[0].definition if versions else {}
            results.append(
                WorkflowResponse(
                    id=workflow.id,
                    workforce_id=workflow.workforce_id,
                    name=workflow.name,
                    status=workflow.status,
                    current_version=workflow.current_version,
                    definition=definition,
                    created_at=workflow.created_at,
                    updated_at=workflow.updated_at,
                )
            )
        return results

    async def execute_workflow(self, workflow_id: UUID, data: WorkflowExecuteRequest) -> WorkflowExecutionResponse:
        workflow = await self._workflows.get_by_id(workflow_id)
        if workflow is None:
            raise NotFoundError("WorkforceWorkflow", str(workflow_id))
        version = await self._versions.get_published(workflow.id)
        if version is None:
            raise ConflictError("Workflow must be published before execution")
        call = await self._calls.get_by_id(data.call_id) if data.call_id else None
        execution = await self._executions.create(
            WorkflowExecution(
                tenant_id=self._tenant_id,
                workflow_id=workflow.id,
                version_id=version.id,
                call_id=data.call_id,
                status="running",
                current_step=0,
                state={"utterance": data.utterance},
            )
        )
        await self._emit("workflow.started", workflow.workforce_id, call_id=data.call_id, payload={"workflow_id": str(workflow.id)})
        try:
            await self._run_steps(execution, version.definition, call, data.utterance)
            if execution.status == "running":
                execution.status = "completed"
            await self._emit(
                "workflow.completed" if execution.status == "completed" else "workflow.failed",
                workflow.workforce_id,
                call_id=data.call_id,
                payload={"execution_id": str(execution.id), "status": execution.status},
            )
        except Exception as exc:
            execution.status = "failed"
            execution.error_message = str(exc)
            await self._emit(
                "workflow.failed",
                workflow.workforce_id,
                call_id=data.call_id,
                payload={"execution_id": str(execution.id), "error": str(exc)},
            )
        await self._db.flush()
        await self._db.refresh(execution)
        return WorkflowExecutionResponse.model_validate(execution)

    async def _run_steps(self, execution: WorkflowExecution, definition: dict, call: Call | None, utterance: str | None) -> None:
        steps = definition.get("steps") or []
        state = dict(execution.state or {})
        for index, step in enumerate(steps):
            execution.current_step = index
            step_type = step.get("type")
            if step_type == "route":
                if call is None:
                    raise ConflictError("Route steps require a call")
                routed = await self.route(
                    None,
                    RouteRequest(
                        call_id=call.id,
                        campaign_id=call.campaign_id,
                        utterance=utterance,
                        required_capabilities=step.get("capabilities") or [],
                    ),
                )
                if routed.selected_agent_id is None:
                    raise ConflictError("Workflow routing found no qualified agent")
                if call.status != "in_progress":
                    call.agent_id = routed.selected_agent_id
                state["agent_id"] = str(routed.selected_agent_id)
            elif step_type == "handoff":
                if call is None:
                    raise ConflictError("Handoff steps require a call")
                result = await self.initiate_handoff(
                    None,
                    HandoffRequest(
                        call_id=call.id,
                        utterance=utterance,
                        required_capabilities=step.get("capabilities") or [],
                        reason=step.get("reason") or "workflow_handoff",
                    ),
                )
                if result.status != "completed":
                    raise ConflictError(result.failure_reason or "handoff_failed")
                state["agent_id"] = str(result.destination_agent_id)
                state["handoff_id"] = str(result.id)
            elif step_type == "tool":
                if call is None:
                    raise ConflictError("Tool steps require a call")
                agent_id = UUID(state["agent_id"]) if state.get("agent_id") else call.agent_id
                authorized = await self._tools.enabled_tool_ids(agent_id)
                tool_id = str(step["tool_id"])
                if tool_id not in authorized and tool_id not in DEFAULT_ENABLED_TOOLS:
                    raise ForbiddenError("Agent is not authorized to execute this tool")
                from app.modules.campaigns.tools import ToolExecutor

                tool_result = await ToolExecutor(self._db, self._tenant_id).execute(
                    tool_id=tool_id,
                    arguments=step.get("arguments") or {},
                    agent_id=agent_id,
                    campaign_id=call.campaign_id,
                    call_id=call.id,
                    is_practice=False,
                )
                if not tool_result.get("success"):
                    raise ConflictError(str(tool_result.get("error") or "tool_failed"))
                state.setdefault("tool_results", []).append({"tool_id": tool_id, "status": "ok"})
            elif step_type == "complete":
                if call is not None and step.get("disposition"):
                    call.disposition = str(step["disposition"])
                    if step.get("resolution_outcome"):
                        call.resolution_outcome = str(step["resolution_outcome"])
            execution.state = state
            await self._db.flush()

    async def pause_execution(self, execution_id: UUID) -> WorkflowExecutionResponse:
        row = await self._executions.get_by_id(execution_id)
        if row is None:
            raise NotFoundError("WorkflowExecution", str(execution_id))
        if row.status == "paused":
            return WorkflowExecutionResponse.model_validate(row)
        if row.status != "running":
            raise ConflictError("Only running executions can be paused")
        row.status = "paused"
        await self._db.flush()
        await self._db.refresh(row)
        return WorkflowExecutionResponse.model_validate(row)

    async def resume_execution(self, execution_id: UUID) -> WorkflowExecutionResponse:
        row = await self._executions.get_by_id(execution_id)
        if row is None:
            raise NotFoundError("WorkflowExecution", str(execution_id))
        if row.status == "running":
            return WorkflowExecutionResponse.model_validate(row)
        if row.status != "paused":
            raise ConflictError("Only paused executions can be resumed")
        row.status = "running"
        await self._db.flush()
        version = await self._versions.get_by_id(row.version_id) if row.version_id else None
        call = await self._calls.get_by_id(row.call_id) if row.call_id else None
        if version is not None:
            remaining = {"steps": (version.definition.get("steps") or [])[row.current_step :]}
            await self._run_steps(row, remaining, call, (row.state or {}).get("utterance"))
            if row.status == "running":
                row.status = "completed"
        await self._db.flush()
        await self._db.refresh(row)
        return WorkflowExecutionResponse.model_validate(row)

    async def dashboard(self, workforce_id: UUID | None = None) -> dict[str, Any]:
        workforces = [await self._get_workforce(workforce_id)] if workforce_id else await self._workforces.list_all(limit=50)
        healthy = degraded = unavailable = 0
        active_calls = 0
        agent_rows = []
        edges = []
        for workforce in workforces:
            members = await self.list_agents(workforce.id)
            for member in members:
                util = (member.active_calls / max(member.max_concurrency or 1, 1)) * 100
                status = "healthy"
                if member.availability != "available" or member.active_calls >= (member.max_concurrency or 1):
                    status = "unavailable" if member.availability != "available" else "degraded"
                if status == "healthy":
                    healthy += 1
                elif status == "degraded":
                    degraded += 1
                else:
                    unavailable += 1
                active_calls += member.active_calls
                agent_rows.append(
                    {
                        "workforce_id": str(workforce.id),
                        "agent_id": str(member.agent_id),
                        "name": member.agent_name,
                        "capabilities": member.capabilities,
                        "status": status,
                        "utilization": round(util, 2),
                        "active_calls": member.active_calls,
                    }
                )
            for workflow in await self.list_workflows(workforce.id):
                steps = (workflow.definition or {}).get("steps") or []
                previous = None
                for step in steps:
                    label = step.get("capabilities") or step.get("tool_id") or step.get("type")
                    if previous:
                        edges.append({"from": previous, "to": label, "workflow": workflow.name})
                    previous = label
        queued = int(
            (
                await self._db.execute(
                    select(func.count())
                    .select_from(Call)
                    .where(
                        Call.tenant_id == self._tenant_id,
                        Call.status.in_(("queued", "initiating")),
                        Call.is_practice.is_(False),
                    )
                )
            ).scalar_one()
        )
        utilizations = [item["utilization"] for item in agent_rows]
        avg_util = round(sum(utilizations) / len(utilizations), 2) if utilizations else 0.0
        stats_rows = []
        for workforce in workforces:
            stats_rows.append(await self._ensure_stats(workforce.id))
        routing_volume = sum(row.routing_volume for row in stats_rows)
        routing_ok = sum(row.routing_successes for row in stats_rows)
        handoffs = sum(row.handoff_count for row in stats_rows)
        quality = (
            await self._db.execute(
                select(
                    func.avg(CallQualityRecord.quality_score),
                    func.avg(CallQualityRecord.resolution_score),
                    func.avg(CallQualityRecord.sentiment_score),
                ).where(CallQualityRecord.tenant_id == self._tenant_id)
            )
        ).one()
        costs = (
            await self._db.execute(
                select(
                    func.avg(CallCostRecord.estimated_cost),
                    func.avg(CallCostRecord.cost_per_resolution),
                ).where(CallCostRecord.tenant_id == self._tenant_id)
            )
        ).one()
        return {
            "health": {"healthy": healthy, "degraded": degraded, "unavailable": unavailable},
            "workload": {"active_calls": active_calls, "queued_calls": queued, "utilization": avg_util},
            "routing": {
                "volume": routing_volume,
                "success": routing_ok,
                "handoffs": handoffs,
            },
            "performance": {
                "quality": float(quality[0]) if quality[0] is not None else None,
                "resolution": float(quality[1]) if quality[1] is not None else None,
                "sentiment": float(quality[2]) if quality[2] is not None else None,
            },
            "cost": {
                "cost_per_call": float(costs[0]) if costs[0] is not None else None,
                "cost_per_resolution": float(costs[1]) if costs[1] is not None else None,
            },
            "agents": agent_rows,
            "network": edges,
        }

    async def network(self, workforce_id: UUID) -> dict[str, Any]:
        dashboard = await self.dashboard(workforce_id)
        return {"agents": dashboard["agents"], "edges": dashboard["network"]}

    async def generate_recommendations(self, workforce_id: UUID) -> list[dict[str, Any]]:
        workforce = await self._get_workforce(workforce_id)
        decisions = await self._decisions.list_for_workforce(workforce_id, limit=500)
        by_intent: dict[str, dict[str, list]] = {}
        for row in decisions:
            intent = row.intent or "unknown"
            agent_key = str(row.selected_agent_id or "none")
            by_intent.setdefault(intent, {}).setdefault(agent_key, []).append(row)
        recs: list[dict[str, Any]] = []
        for intent, agents in by_intent.items():
            if len(agents) < 2 or intent in {"unknown", None}:
                continue
            scored = []
            for agent_id, rows in agents.items():
                if agent_id == "none":
                    continue
                qualities = []
                for item in rows:
                    if item.call_id is None:
                        continue
                    q = (
                        await self._db.execute(
                            select(CallQualityRecord.resolution_score).where(
                                CallQualityRecord.tenant_id == self._tenant_id,
                                CallQualityRecord.call_id == item.call_id,
                            )
                        )
                    ).scalar_one_or_none()
                    if q is not None:
                        qualities.append(float(q))
                avg = sum(qualities) / len(qualities) if qualities else None
                scored.append((agent_id, len(rows), avg))
            scored = [item for item in scored if item[2] is not None and item[1] >= 3]
            if len(scored) < 2:
                continue
            scored.sort(key=lambda item: item[2] or 0, reverse=True)
            best, _, best_score = scored[0]
            worst, _, worst_score = scored[-1]
            if best_score is None or worst_score is None or best_score - worst_score < 8:
                continue
            proposed = {
                "action": "adjust_routing_rule",
                "intent": intent,
                "target_agent_id": best,
            }
            safety = classify_change(proposed)
            recs.append(
                {
                    "category": "workforce_routing",
                    "recommendation": (
                        f"{intent} intents are resolved more successfully by one specialized agent. "
                        "Consider routing those intents directly to that agent."
                    ),
                    "evidence": {
                        "intent": intent,
                        "best_agent_id": best,
                        "best_resolution": best_score,
                        "other_agent_id": worst,
                        "other_resolution": worst_score,
                    },
                    "proposed_change": proposed,
                    "expected_impact": "Higher first-contact resolution for specialized intents.",
                    "confidence": 0.64,
                    "safety_class": safety["safety_class"],
                    "safety_result": safety,
                    "workforce_id": str(workforce.id),
                    "current_configuration": workforce.routing_config,
                }
            )
        created = []
        for item in recs:
            row = OptimizationRecommendation(
                tenant_id=self._tenant_id,
                workforce_id=workforce.id,
                category=item["category"],
                recommendation=item["recommendation"],
                evidence=item["evidence"],
                proposed_change=item["proposed_change"],
                expected_impact=item["expected_impact"],
                confidence=item["confidence"],
                status="pending",
                safety_class=item["safety_class"],
                safety_result=item["safety_result"],
                current_configuration=item["current_configuration"],
            )
            self._db.add(row)
            created.append(item)
        await self._db.flush()
        if created:
            await self._emit(
                "workforce.optimization.recommended",
                workforce.id,
                payload={"count": len(created)},
            )
        return created

    async def apply_recommendation(self, recommendation_id: UUID) -> dict[str, Any]:
        row = (
            await self._db.execute(
                select(OptimizationRecommendation).where(
                    OptimizationRecommendation.id == recommendation_id,
                    OptimizationRecommendation.tenant_id == self._tenant_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("OptimizationRecommendation", str(recommendation_id))
        safety = classify_change(row.proposed_change)
        if not safety["allowed"] or safety.get("automatic_allowed"):
            # Routing changes are never automatic; still require an explicit apply with approval class.
            if safety["safety_class"] == "never_autonomous":
                raise ForbiddenError("This optimization cannot be applied autonomously")
        if safety["safety_class"] != "requires_approval" and not safety["allowed"]:
            raise ForbiddenError("Recommendation failed safety validation")
        workforce = await self._get_workforce(row.workforce_id) if row.workforce_id else None
        if workforce is None:
            raise NotFoundError("Workforce", str(row.workforce_id))
        snapshot = dict(workforce.routing_config or {})
        change = row.proposed_change or {}
        if change.get("action") == "adjust_routing_rule":
            await self.create_rule(
                workforce.id,
                RoutingRuleCreateRequest(
                    name=f"opt-{change.get('intent')}",
                    priority=200,
                    match={"intent": change.get("intent")},
                    target_agent_id=UUID(str(change["target_agent_id"])) if change.get("target_agent_id") else None,
                ),
            )
        row.status = "applied"
        row.applied_at = datetime.now(UTC)
        row.current_configuration = snapshot
        await self._db.flush()
        await self._emit("workforce.optimization.applied", workforce.id, payload={"recommendation_id": str(row.id)})
        return {"status": "applied", "safety": safety}

    async def rollback_recommendation(self, recommendation_id: UUID) -> dict[str, Any]:
        row = (
            await self._db.execute(
                select(OptimizationRecommendation).where(
                    OptimizationRecommendation.id == recommendation_id,
                    OptimizationRecommendation.tenant_id == self._tenant_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("OptimizationRecommendation", str(recommendation_id))
        workforce = await self._get_workforce(row.workforce_id) if row.workforce_id else None
        if workforce is None:
            raise NotFoundError("Workforce", str(row.workforce_id))
        workforce.routing_config = row.current_configuration or {}
        row.status = "rolled_back"
        await self._db.flush()
        await self._emit("workforce.optimization.rolled_back", workforce.id, payload={"recommendation_id": str(row.id)})
        return {"status": "rolled_back"}

    async def create_experiment(self, workforce_id: UUID, data: ExperimentCreateRequest) -> dict[str, Any]:
        workforce = await self._get_workforce(workforce_id)
        running = await self._experiments.get_running(workforce.id)
        if running is not None:
            raise ConflictError("A routing experiment is already running")
        created = await self._experiments.create(
            WorkforceExperiment(
                tenant_id=self._tenant_id,
                workforce_id=workforce.id,
                name=data.name,
                control_allocation=data.control_allocation,
                variant_allocation=data.variant_allocation,
                traffic_split=data.traffic_split,
                status="draft",
                previous_routing_config=workforce.routing_config,
            )
        )
        return {
            "id": str(created.id),
            "workforce_id": str(created.workforce_id),
            "name": created.name,
            "status": created.status,
            "sample_size": created.sample_size,
            "winner": created.winner,
        }

    async def start_experiment(self, experiment_id: UUID) -> dict[str, Any]:
        row = await self._experiments.get_by_id(experiment_id)
        if row is None:
            raise NotFoundError("WorkforceExperiment", str(experiment_id))
        if row.status == "running":
            return {"id": str(row.id), "status": row.status}
        row.status = "running"
        row.start_at = datetime.now(UTC)
        await self._db.flush()
        return {"id": str(row.id), "status": row.status}

    async def stop_experiment(self, experiment_id: UUID) -> dict[str, Any]:
        row = await self._experiments.get_by_id(experiment_id)
        if row is None:
            raise NotFoundError("WorkforceExperiment", str(experiment_id))
        metrics = await self._experiment_metrics(row)
        row.metrics = metrics
        row.sample_size = int(metrics.get("sample_size") or 0)
        control_n = int(metrics.get("control_samples") or 0)
        variant_n = int(metrics.get("variant_samples") or 0)
        if control_n < MIN_EXPERIMENT_SAMPLES or variant_n < MIN_EXPERIMENT_SAMPLES:
            row.winner = None
            row.confidence = None
        else:
            delta = float(metrics.get("variant_quality") or 0) - float(metrics.get("control_quality") or 0)
            if abs(delta) >= QUALITY_WIN_DELTA:
                row.winner = "variant" if delta > 0 else "control"
                row.confidence = min(0.9, abs(delta) / 40)
            else:
                row.winner = None
                row.confidence = None
        row.status = "stopped"
        row.end_at = datetime.now(UTC)
        await self._db.flush()
        return {"id": str(row.id), "status": row.status, "winner": row.winner, "metrics": row.metrics}

    async def rollback_experiment(self, experiment_id: UUID) -> dict[str, Any]:
        row = await self._experiments.get_by_id(experiment_id)
        if row is None:
            raise NotFoundError("WorkforceExperiment", str(experiment_id))
        workforce = await self._get_workforce(row.workforce_id)
        workforce.routing_config = row.previous_routing_config or {}
        row.status = "rolled_back"
        await self._db.flush()
        await self._emit("workforce.optimization.rolled_back", workforce.id, payload={"experiment_id": str(row.id)})
        return {"status": "rolled_back"}

    async def _experiment_metrics(self, experiment: WorkforceExperiment) -> dict[str, Any]:
        calls = (
            await self._db.execute(
                select(Call).where(
                    Call.tenant_id == self._tenant_id,
                    Call.workforce_id == experiment.workforce_id,
                    Call.experiment_variant.in_(("control", "variant")),
                )
            )
        ).scalars().all()
        async def arm_stats(name: str) -> dict[str, Any]:
            subset = [item for item in calls if item.experiment_variant == name]
            qualities = []
            resolutions = 0
            durations = []
            costs = []
            for item in subset:
                qrow = (
                    await self._db.execute(
                        select(CallQualityRecord).where(
                            CallQualityRecord.tenant_id == self._tenant_id,
                            CallQualityRecord.call_id == item.id,
                        )
                    )
                ).scalar_one_or_none()
                if qrow and qrow.quality_score is not None:
                    qualities.append(float(qrow.quality_score))
                if item.resolution_outcome == "autonomously_resolved":
                    resolutions += 1
                if item.duration_seconds:
                    durations.append(item.duration_seconds)
                crow = (
                    await self._db.execute(
                        select(CallCostRecord.estimated_cost).where(
                            CallCostRecord.tenant_id == self._tenant_id,
                            CallCostRecord.call_id == item.id,
                        )
                    )
                ).scalar_one_or_none()
                if crow is not None:
                    costs.append(float(crow))
            return {
                "samples": len(subset),
                "quality": round(sum(qualities) / len(qualities), 2) if qualities else None,
                "resolution_rate": round(resolutions / len(subset), 3) if subset else None,
                "avg_duration": round(sum(durations) / len(durations), 2) if durations else None,
                "avg_cost": round(sum(costs) / len(costs), 4) if costs else None,
            }

        control = await arm_stats("control")
        variant = await arm_stats("variant")
        return {
            "sample_size": control["samples"] + variant["samples"],
            "control_samples": control["samples"],
            "variant_samples": variant["samples"],
            "control_quality": control["quality"],
            "variant_quality": variant["quality"],
            "control": control,
            "variant": variant,
        }

    async def list_experiments(self, workforce_id: UUID) -> list[dict[str, Any]]:
        await self._get_workforce(workforce_id)
        rows = await self._experiments.list_for_workforce(workforce_id)
        return [
            {
                "id": str(row.id),
                "name": row.name,
                "status": row.status,
                "sample_size": row.sample_size,
                "winner": row.winner,
                "metrics": row.metrics,
            }
            for row in rows
        ]

    async def analytics(self, workforce_id: UUID) -> dict[str, Any]:
        dashboard = await self.dashboard(workforce_id)
        routing = await self.routing_analytics(workforce_id)
        return {**dashboard, "routing_analytics": routing}
