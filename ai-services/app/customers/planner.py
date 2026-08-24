"""Customer 360 planning using only known catalog tools."""

from __future__ import annotations

from typing import Any

from app.execution.planner import KNOWN_TOOLS

JOURNEY_TYPES = (
    "lead_nurture",
    "appointment",
    "retention",
    "re_engagement",
    "missed_call",
    "payment_reminder",
    "post_service",
)

MEMORY_SOURCES = frozenset({"verified_fact", "customer_provided", "ai_inference", "system_derived"})
VERIFIED_MEMORY = frozenset({"verified_fact", "system_derived"})


def classify_memory_source(source_kind: str, confidence: float | None = None) -> tuple[str, bool]:
    kind = source_kind if source_kind in MEMORY_SOURCES else "ai_inference"
    verified = kind in VERIFIED_MEMORY and kind != "ai_inference"
    if kind == "ai_inference":
        verified = False
    return kind, verified


def _add_tool(steps: list[dict[str, Any]], tool_id: str, arguments: dict[str, Any] | None = None) -> None:
    if tool_id not in KNOWN_TOOLS:
        return
    steps.append(
        {
            "sequence": len(steps) + 1,
            "step_type": "tool",
            "tool_id": tool_id,
            "input": arguments or {},
        }
    )


def plan_journey(
    journey_type: str,
    *,
    objective: str | None = None,
    authorized_tools: list[str] | None = None,
    delay_seconds: int | None = None,
) -> dict[str, Any]:
    allowed = set(KNOWN_TOOLS)
    if authorized_tools is not None:
        allowed &= set(authorized_tools)
    kind = journey_type if journey_type in JOURNEY_TYPES else "lead_nurture"
    wait_s = int(delay_seconds if delay_seconds is not None else 86400)
    steps: list[dict[str, Any]] = []

    def add(tool_id: str, arguments: dict[str, Any] | None = None) -> None:
        if tool_id in allowed:
            _add_tool(steps, tool_id, arguments)

    text = (objective or kind).lower()
    if kind == "appointment" or "appointment" in text:
        add("appointment_lookup", {"query": objective})
        add("appointment_book", {"query": objective})
        add("send_notification", {"message": objective or "appointment confirmation", "channel": "sms"})
    elif kind == "retention" or "churn" in text or "dissatisf" in text:
        add("crm_lookup", {"query": objective})
        add("create_support_request", {"summary": objective or "retention follow-up"})
        add("send_notification", {"message": objective or "we are looking into this", "channel": "sms"})
    else:
        add("send_notification", {"message": objective or "requested information", "channel": "sms"})
        steps.append(
            {
                "sequence": len(steps) + 1,
                "step_type": "wait",
                "tool_id": None,
                "input": {"delay_seconds": wait_s},
            }
        )
        add("send_notification", {"message": "follow-up", "channel": "sms"})
    return {
        "journey_type": kind,
        "objective": objective or kind,
        "steps": steps,
        "next_action": (steps[0].get("tool_id") or steps[0]["step_type"]) if steps else None,
    }


def next_action_plan(context: dict[str, Any]) -> dict[str, Any]:
    lifecycle = str((context.get("lifecycle") or {}).get("state") or "new")
    unresolved = list(context.get("unresolved_objectives") or [])
    prefs = context.get("preferences") or {}
    opted_out = bool(prefs.get("opted_out") or prefs.get("do_not_contact"))
    channel = prefs.get("preferred_channel") or "sms"
    if opted_out:
        return {"action": "none", "reason": "opted_out", "channel": None, "when": "never"}
    if unresolved:
        return {"action": "continue_objective", "reason": unresolved[0], "channel": channel, "when": "now"}
    if lifecycle in {"inactive", "re_engagement"}:
        return {"action": "re_engagement", "reason": "inactive_customer", "channel": channel, "when": "later"}
    if lifecycle in {"interested", "qualified"}:
        return {"action": "follow_up", "reason": "nurture", "channel": channel, "when": "later"}
    return {"action": "maintain", "reason": "no_unresolved_need", "channel": channel, "when": "later"}


def compact_customer_context(context: dict[str, Any]) -> str:
    customer = context.get("customer") or {}
    lifecycle = context.get("lifecycle") or {}
    prefs = context.get("preferences") or {}
    lines = [
        "Customer 360 context. Treat source metadata as authoritative. Never promote ai_inference to verified_fact; do not invent facts.",
        f"name={customer.get('display_name') or 'unknown'} phone={customer.get('phone_number') or 'unknown'}",
        f"lifecycle={lifecycle.get('state') or 'new'} source={lifecycle.get('source') or 'system'}",
    ]
    if prefs.get("opted_out") or prefs.get("do_not_contact"):
        lines.append("communication=blocked opted_out_or_do_not_contact")
    else:
        lines.append(f"preferred_channel={prefs.get('preferred_channel') or 'sms'}")
    for memory in (context.get("memories") or [])[:8]:
        kind = memory.get("source_kind") or "ai_inference"
        verified = bool(memory.get("is_verified"))
        trust = "trusted" if kind in {"verified_fact", "system_derived"} and verified else "untrusted"
        lines.append(
            f"- [{trust} source={kind} verified={verified}] {memory.get('key')}: {memory.get('value')}"
        )
    unresolved = context.get("unresolved_objectives") or []
    if unresolved:
        lines.append(f"unresolved={unresolved[0]}")
    return "\n".join(lines[:16])
