"""Deterministic workforce routing. LLM suggestions are validated, never trusted blindly."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.modules.workforce.capabilities import (
    capability_profile,
    detect_intent,
    normalize_capabilities,
    normalize_domains,
    normalize_languages,
)

CALLABLE_AGENT_STATUSES = frozenset({"published", "deployed", "active", "testing"})


@dataclass
class AgentCandidate:
    agent_id: UUID
    name: str
    capabilities: list[str]
    languages: list[str]
    knowledge_domains: list[str]
    authorized_tools: list[str]
    availability: str
    is_active: bool
    status: str
    priority: int
    max_concurrency: int
    active_calls: int
    campaign_ids: list[str] = field(default_factory=list)
    quality_score: float | None = None
    failure_rate: float | None = None


@dataclass
class RoutingRequest:
    intent: str | None = None
    utterance: str | None = None
    required_capabilities: list[str] = field(default_factory=list)
    language: str | None = None
    required_knowledge: list[str] = field(default_factory=list)
    required_tools: list[str] = field(default_factory=list)
    campaign_id: UUID | None = None
    phone_number: str | None = None
    customer_priority: int = 40
    suggested_agent_id: UUID | None = None
    exclude_agent_ids: list[UUID] = field(default_factory=list)
    experiment_allocation: dict[str, Any] | None = None


@dataclass
class RoutingResult:
    selected_agent_id: UUID | None
    candidate_agents: list[dict[str, Any]]
    intent: str | None
    required_capabilities: list[str]
    language: str | None
    routing_reason: str
    routing_rule_id: UUID | None
    confidence: float | None
    outcome: str
    rejected_suggestion: bool = False


def _rule_matches(rule_match: dict[str, Any], request: RoutingRequest) -> bool:
    if not rule_match:
        return False
    intent = rule_match.get("intent")
    if intent and str(intent).lower() != str(request.intent or "").lower():
        return False
    language = rule_match.get("language")
    if language and str(language).lower().split("-")[0] != str(request.language or "").lower().split("-")[0]:
        return False
    campaign = rule_match.get("campaign_id")
    if campaign and str(campaign) != str(request.campaign_id or ""):
        return False
    phone = rule_match.get("phone_number")
    if phone and str(phone) != str(request.phone_number or ""):
        return False
    needed = normalize_capabilities(rule_match.get("capabilities") or rule_match.get("capability"))
    if needed and not set(needed).issubset(set(request.required_capabilities)):
        # Rule can also match if the utterance capabilities intersect the rule capabilities.
        if not set(needed) & set(request.required_capabilities):
            return False
    domain = rule_match.get("knowledge_domain") or rule_match.get("knowledge_domains")
    domains = normalize_domains(domain if not isinstance(domain, str) else [domain])
    if domains and not set(domains) & set(request.required_knowledge):
        return False
    min_priority = rule_match.get("min_priority")
    if min_priority is not None and int(request.customer_priority) < int(min_priority):
        return False
    return True


def _eligible(candidate: AgentCandidate, request: RoutingRequest) -> tuple[bool, str]:
    if candidate.agent_id in request.exclude_agent_ids:
        return False, "excluded"
    if not candidate.is_active or candidate.status not in CALLABLE_AGENT_STATUSES:
        return False, "inactive"
    if candidate.availability in {"unavailable", "offline", "paused"}:
        return False, "unavailable"
    if request.required_capabilities:
        if not set(request.required_capabilities) & set(candidate.capabilities):
            return False, "missing_capability"
    if request.language:
        lang = request.language.lower().split("-")[0]
        if lang not in {item.lower().split("-")[0] for item in candidate.languages}:
            return False, "language_mismatch"
    if request.required_knowledge:
        agent_domains = {item.lower() for item in candidate.knowledge_domains}
        needed = {item.lower() for item in request.required_knowledge}
        if needed and agent_domains and not (needed & agent_domains):
            return False, "knowledge_mismatch"
    if request.required_tools:
        authorized = set(candidate.authorized_tools)
        if authorized and not set(request.required_tools).issubset(authorized):
            # Prefer agents that have the tools, but do not require every hinted tool.
            if not set(request.required_tools) & authorized:
                return False, "missing_tools"
    if request.campaign_id and candidate.campaign_ids:
        if str(request.campaign_id) not in {str(item) for item in candidate.campaign_ids}:
            return False, "campaign_incompatible"
    return True, "ok"


def _capacity_ok(candidate: AgentCandidate) -> bool:
    return candidate.active_calls < max(candidate.max_concurrency, 1)


def _score(candidate: AgentCandidate, request: RoutingRequest) -> float:
    score = float(candidate.priority) + float(request.customer_priority) * 0.15
    if request.required_capabilities:
        overlap = len(set(request.required_capabilities) & set(candidate.capabilities))
        score += overlap * 25
    if request.language and request.language.lower().split("-")[0] in {
        item.lower().split("-")[0] for item in candidate.languages
    }:
        score += 12
    if request.required_knowledge:
        score += 10 * len(set(request.required_knowledge) & set(candidate.knowledge_domains))
    if request.required_tools:
        score += 8 * len(set(request.required_tools) & set(candidate.authorized_tools))
    utilization = candidate.active_calls / max(candidate.max_concurrency, 1)
    score -= utilization * 20
    if candidate.quality_score is not None:
        score += float(candidate.quality_score) * 0.15
    if candidate.failure_rate is not None:
        score -= float(candidate.failure_rate) * 30
    return score


def _apply_experiment(
    candidates: list[AgentCandidate],
    allocation: dict[str, Any] | None,
    seed: str,
) -> list[AgentCandidate]:
    if not allocation:
        return candidates
    weights = allocation.get("agent_weights") or allocation
    if not isinstance(weights, dict) or not weights:
        return candidates
    allowed = {str(key) for key, value in weights.items() if float(value or 0) > 0}
    filtered = [item for item in candidates if str(item.agent_id) in allowed]
    return filtered or candidates


def route_conversation(
    *,
    candidates: list[AgentCandidate],
    request: RoutingRequest,
    rules: list[dict[str, Any]] | None = None,
    experiment_seed: str = "",
) -> RoutingResult:
    detected = detect_intent(request.utterance, required_capabilities=request.required_capabilities)
    intent = request.intent or detected.get("intent")
    required = normalize_capabilities(request.required_capabilities or detected.get("required_capabilities"))
    language = request.language or detected.get("language")
    if request.required_knowledge:
        knowledge = normalize_domains(request.required_knowledge)
    elif request.required_capabilities:
        knowledge = []
    else:
        knowledge = normalize_domains(detected.get("knowledge_domains"))
    tools = list(request.required_tools or [])
    if not tools and not request.required_capabilities:
        tools = list(detected.get("required_tools") or [])
    effective = RoutingRequest(
        intent=intent,
        utterance=request.utterance,
        required_capabilities=required,
        language=language,
        required_knowledge=knowledge,
        required_tools=tools,
        campaign_id=request.campaign_id,
        phone_number=request.phone_number,
        customer_priority=request.customer_priority,
        suggested_agent_id=request.suggested_agent_id,
        exclude_agent_ids=request.exclude_agent_ids,
        experiment_allocation=request.experiment_allocation,
    )

    scored: list[tuple[float, AgentCandidate, str]] = []
    rejected_suggestion = False
    for candidate in candidates:
        ok, reason = _eligible(candidate, effective)
        if not ok:
            continue
        scored.append((_score(candidate, effective), candidate, reason))

    eligible = [item[1] for item in scored]
    under_capacity = [item for item in eligible if _capacity_ok(item)]
    pool = under_capacity or eligible
    pool = _apply_experiment(pool, effective.experiment_allocation, experiment_seed)

    candidate_payload = [
        {
            "agent_id": str(item.agent_id),
            "name": item.name,
            "score": round(_score(item, effective), 2),
            "capabilities": item.capabilities,
            "at_capacity": not _capacity_ok(item),
        }
        for item in pool
    ]

    ordered_rules = sorted(
        [rule for rule in (rules or []) if rule.get("enabled", True)],
        key=lambda item: int(item.get("priority") or 0),
        reverse=True,
    )
    for rule in ordered_rules:
        if not _rule_matches(rule.get("match") or {}, effective):
            continue
        target_id = rule.get("target_agent_id")
        target_cap = str(rule.get("target_capability") or "")
        chosen = None
        if target_id:
            chosen = next((item for item in pool if str(item.agent_id) == str(target_id)), None)
        if chosen is None and target_cap:
            chosen = next((item for item in pool if target_cap in item.capabilities), None)
        if chosen is None:
            continue
        return RoutingResult(
            selected_agent_id=chosen.agent_id,
            candidate_agents=candidate_payload,
            intent=intent,
            required_capabilities=required,
            language=language,
            routing_reason="explicit_rule",
            routing_rule_id=rule.get("id"),
            confidence=1.0,
            outcome="selected",
        )

    if effective.suggested_agent_id:
        suggested = next((item for item in pool if item.agent_id == effective.suggested_agent_id), None)
        if suggested is not None:
            return RoutingResult(
                selected_agent_id=suggested.agent_id,
                candidate_agents=candidate_payload,
                intent=intent,
                required_capabilities=required,
                language=language,
                routing_reason="validated_suggestion",
                routing_rule_id=None,
                confidence=0.7,
                outcome="selected",
            )
        rejected_suggestion = True

    if not pool:
        return RoutingResult(
            selected_agent_id=None,
            candidate_agents=candidate_payload,
            intent=intent,
            required_capabilities=required,
            language=language,
            routing_reason="no_qualified_agent",
            routing_rule_id=None,
            confidence=0.0,
            outcome="failed",
            rejected_suggestion=rejected_suggestion,
        )

    ranked = sorted(pool, key=lambda item: (_score(item, effective), item.priority), reverse=True)
    selected = ranked[0]
    reason = "least_loaded_at_capacity" if under_capacity != eligible and selected not in under_capacity else "best_qualified"
    if rejected_suggestion:
        reason = "suggestion_rejected_not_capable"
    return RoutingResult(
        selected_agent_id=selected.agent_id,
        candidate_agents=candidate_payload,
        intent=intent,
        required_capabilities=required,
        language=language,
        routing_reason=reason,
        routing_rule_id=None,
        confidence=0.85 if required else 0.6,
        outcome="selected",
        rejected_suggestion=rejected_suggestion,
    )


def candidate_from_agent(
    agent: Any,
    *,
    authorized_tools: list[str],
    active_calls: int,
    campaign_ids: list[str] | None = None,
    membership_priority: int | None = None,
    membership_concurrency: int | None = None,
    membership_availability: str | None = None,
    quality_score: float | None = None,
) -> AgentCandidate:
    profile = capability_profile(agent)
    return AgentCandidate(
        agent_id=agent.id,
        name=agent.name,
        capabilities=profile["capabilities"],
        languages=profile["languages"],
        knowledge_domains=profile["knowledge_domains"],
        authorized_tools=authorized_tools,
        availability=membership_availability or profile["availability"],
        is_active=profile["is_active"],
        status=profile["status"],
        priority=membership_priority if membership_priority is not None else profile["priority"],
        max_concurrency=membership_concurrency or profile["max_concurrency"],
        active_calls=active_calls,
        campaign_ids=campaign_ids or [],
        quality_score=quality_score,
    )
