"""Structured AI task planner — catalog tools only, never invented actions."""

from __future__ import annotations

from typing import Any

from app.modules.campaigns.catalog import TOOL_IDS, get_tool_definition
from app.modules.campaigns.tools import DANGEROUS_TOOLS

VERIFY_TOOLS = {
    "appointment_book": "appointment_lookup",
    "crm_create_contact": "crm_lookup",
    "crm_add_note": "crm_lookup",
    "http_business_action": "http_business_action",
    "send_notification": "send_notification",
}

MUTATING_TOOLS = frozenset(DANGEROUS_TOOLS) | {"send_notification"}

_APPOINTMENT = ("appointment", "reschedule", "schedule", "booking", "book me", "move my")
_CRM = ("update my account", "update account", "customer record", "crm")
_NOTIFY = ("confirmation", "confirm", "email me", "text me", "sms", "send me")
_SUPPORT = ("ticket", "support request", "follow up", "follow-up", "reminder")
_BUSINESS = _APPOINTMENT + _CRM + _NOTIFY + _SUPPORT + ("change my", "move my")


def should_create_workflow(request: str | None) -> bool:
    text = str(request or "").lower()
    if len(text.strip()) < 8:
        return False
    return any(token in text for token in _BUSINESS)


def _allowed_tools(authorized: list[str] | None) -> set[str]:
    if authorized is None:
        return set(TOOL_IDS)
    return {item for item in authorized if item in TOOL_IDS}


def _step(
    sequence: int,
    tool_id: str,
    *,
    arguments: dict[str, Any],
    verify: bool = False,
    defer: bool = False,
    step_type: str = "tool",
) -> dict[str, Any]:
    definition = get_tool_definition(tool_id)
    verify_tool = VERIFY_TOOLS.get(tool_id) if verify else None
    return {
        "sequence": sequence,
        "step_type": step_type,
        "action": tool_id,
        "tool_id": tool_id,
        "input": arguments,
        "requires_verification": bool(verify and verify_tool),
        "verify_tool_id": verify_tool,
        "defer_until_call_end": defer,
        "tool_name": (definition or {}).get("name") or tool_id,
        "risk": "high" if tool_id in MUTATING_TOOLS else "low",
    }


def validate_plan_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop unknown tools. Never invent catalog entries."""
    validated: list[dict[str, Any]] = []
    sequence = 1
    for raw in steps:
        tool_id = str(raw.get("tool_id") or raw.get("action") or "")
        step_type = str(raw.get("step_type") or "tool")
        if step_type == "complete":
            validated.append({**raw, "sequence": sequence, "step_type": "complete", "tool_id": None})
            sequence += 1
            continue
        if tool_id not in TOOL_IDS:
            continue
        item = dict(raw)
        item["sequence"] = sequence
        item["tool_id"] = tool_id
        item["action"] = tool_id
        if item.get("requires_verification") and not item.get("verify_tool_id"):
            item["verify_tool_id"] = VERIFY_TOOLS.get(tool_id)
        if item.get("verify_tool_id") and item["verify_tool_id"] not in TOOL_IDS:
            item["verify_tool_id"] = None
            item["requires_verification"] = False
        validated.append(item)
        sequence += 1
    return validated


def plan_request(
    customer_request: str,
    *,
    authorized_tools: list[str] | None = None,
    suggested_steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    text = str(customer_request or "").strip()
    allowed = _allowed_tools(authorized_tools)
    if suggested_steps:
        steps = validate_plan_steps(
            [item for item in suggested_steps if str(item.get("tool_id") or item.get("action") or "") in allowed or item.get("step_type") == "complete"]
        )
        workflow_type = "suggested"
    else:
        steps = []
        sequence = 1
        wants_appointment = any(token in text.lower() for token in _APPOINTMENT)
        wants_crm = any(token in text.lower() for token in _CRM) or wants_appointment
        wants_notify = any(token in text.lower() for token in _NOTIFY) or wants_appointment
        wants_support = any(token in text.lower() for token in _SUPPORT) and not wants_appointment

        def add(tool_id: str, arguments: dict[str, Any], **kwargs: Any) -> None:
            nonlocal sequence
            if tool_id not in allowed:
                return
            steps.append(_step(sequence, tool_id, arguments=arguments, **kwargs))
            sequence += 1

        if wants_appointment:
            add("appointment_lookup", {"query": text})
            add("appointment_book", {"query": text, "requested_change": text}, verify=True)
        if wants_crm:
            add("crm_lookup", {"query": text})
            add("crm_add_note", {"note": text[:500]}, verify=True)
        if wants_notify:
            add("send_notification", {"message": text, "channel": "email"}, verify=False, defer=True)
        if wants_support or not steps:
            add("create_support_request", {"summary": text[:255], "details": text})
        workflow_type = (
            "appointment_reschedule"
            if wants_appointment
            else "crm_update"
            if wants_crm
            else "notification"
            if wants_notify
            else "support_followup"
        )

    steps.append({"sequence": len(steps) + 1, "step_type": "complete", "action": "complete", "tool_id": None, "input": {}})
    return {
        "workflow_type": workflow_type,
        "customer_request": text,
        "steps": steps,
        "rejected_unknown_tools": bool(suggested_steps)
        and any(
            str(item.get("tool_id") or item.get("action") or "") not in TOOL_IDS
            and item.get("step_type") != "complete"
            for item in suggested_steps
        ),
    }


def customer_safe_message(step: dict[str, Any], *, verified: bool) -> str | None:
    """Only speak confirmed outcomes. Never claim success from an unverified tool call."""
    tool_id = step.get("tool_id")
    if not verified:
        if step.get("status") == "configuration_required":
            return "I cannot complete that action until the required business system is configured."
        return "Let me check that for you."
    mapping = {
        "appointment_lookup": "I found the appointment details.",
        "appointment_book": "Your appointment has been successfully moved.",
        "crm_lookup": "I found your account.",
        "crm_add_note": "I've also updated your account.",
        "create_support_request": "I've recorded the follow-up request.",
        "send_notification": "I've sent the confirmation.",
        "record_call_outcome": None,
    }
    return mapping.get(str(tool_id))
