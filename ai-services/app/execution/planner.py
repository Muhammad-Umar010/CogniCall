"""AI-side planning helpers. Backend remains the execution authority."""

from __future__ import annotations

from typing import Any

KNOWN_TOOLS = frozenset(
    {
        "knowledge_search",
        "crm_lookup",
        "crm_create_contact",
        "crm_add_note",
        "record_call_outcome",
        "create_support_request",
        "check_operating_hours",
        "http_business_action",
        "appointment_lookup",
        "appointment_book",
        "order_lookup",
        "send_notification",
        "exceptional_fallback",
        "transfer_call",
    }
)

_BUSINESS = (
    "appointment",
    "reschedule",
    "schedule",
    "booking",
    "confirmation",
    "update my account",
    "follow up",
    "follow-up",
    "send me",
    "move my",
    "change my",
)


def should_create_workflow(request: str | None) -> bool:
    text = str(request or "").lower()
    return len(text.strip()) >= 8 and any(token in text for token in _BUSINESS)


def validate_suggested_tools(steps: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    validated: list[dict[str, Any]] = []
    for item in steps or []:
        tool_id = str(item.get("tool_id") or item.get("action") or "")
        if item.get("step_type") == "complete":
            validated.append(item)
            continue
        if tool_id not in KNOWN_TOOLS:
            continue
        validated.append({**item, "tool_id": tool_id, "action": tool_id})
    return validated


def compact_workflow_context(workflow: dict[str, Any]) -> str:
    """Bounded, tenant-safe progress for the receiving turn. Confirmed outcomes only."""
    lines = ["Workflow context (confirmed outcomes only):"]
    lines.append(f"status={workflow.get('status')} type={workflow.get('workflow_type')}")
    for step in (workflow.get("steps") or [])[:12]:
        status = step.get("status")
        if status in {"verified", "completed"} and step.get("verification_status") != "verification_failed":
            lines.append(f"- {step.get('tool_id')}: confirmed")
        elif status == "failed" and step.get("error_information") == "configuration_required":
            lines.append(f"- {step.get('tool_id')}: configuration required; do not claim success")
        elif status == "failed":
            lines.append(f"- {step.get('tool_id')}: not completed")
    return "\n".join(lines[:16])


def customer_safe_progress(workflow: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    mapping = {
        "appointment_lookup": "I found the appointment details.",
        "appointment_book": "Your appointment has been successfully moved.",
        "crm_add_note": "I've also updated your account.",
        "create_support_request": "I've recorded the follow-up request.",
        "send_notification": "I've sent the confirmation.",
    }
    for step in workflow.get("steps") or []:
        if step.get("status") in {"verified", "completed"} and step.get("verification_status") != "verification_failed":
            text = mapping.get(str(step.get("tool_id")))
            if text:
                messages.append(text)
        elif step.get("error_information") == "configuration_required":
            messages.append("I cannot complete that action until the required business system is configured.")
    if workflow.get("status") == "waiting":
        messages.append("I'll finish the remaining steps after this call.")
    return messages[:6]
