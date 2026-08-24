"""Journey planning using only catalog tools. Phase 19 executes the actions."""

from __future__ import annotations

from typing import Any

from app.modules.campaigns.catalog import TOOL_IDS

JOURNEY_TYPES = (
    "lead_nurture",
    "appointment",
    "retention",
    "re_engagement",
    "missed_call",
    "payment_reminder",
    "post_service",
)

MEMORY_LIMIT = 50
MEMORY_SOURCES = frozenset({"verified_fact", "customer_provided", "ai_inference", "system_derived"})
VERIFIED_MEMORY = frozenset({"verified_fact", "system_derived"})


def classify_memory_source(source_kind: str, confidence: float | None = None) -> tuple[str, bool]:
    kind = source_kind if source_kind in MEMORY_SOURCES else "ai_inference"
    verified = kind in VERIFIED_MEMORY and kind != "ai_inference"
    if kind == "ai_inference":
        verified = False
    if confidence is not None and confidence < 0.8 and kind == "ai_inference":
        verified = False
    return kind, verified


def plan_journey(
    journey_type: str,
    *,
    objective: str | None = None,
    authorized_tools: list[str] | None = None,
    suggested_steps: list[dict[str, Any]] | None = None,
    delay_seconds: int | None = None,
) -> dict[str, Any]:
    allowed = set(TOOL_IDS)
    if authorized_tools is not None:
        allowed &= set(authorized_tools)
    kind = journey_type if journey_type in JOURNEY_TYPES else "lead_nurture"
    wait_s = int(delay_seconds if delay_seconds is not None else 86400)
    steps: list[dict[str, Any]] = []
    if suggested_steps:
        sequence = 1
        for raw in suggested_steps:
            step_type = str(raw.get("step_type") or "tool")
            tool_id = str(raw.get("tool_id") or raw.get("action") or "")
            if step_type == "wait":
                steps.append(
                    {
                        "sequence": sequence,
                        "step_type": "wait",
                        "tool_id": None,
                        "input": {"delay_seconds": int((raw.get("input") or {}).get("delay_seconds") or wait_s)},
                    }
                )
                sequence += 1
                continue
            if step_type == "lifecycle":
                steps.append(
                    {
                        "sequence": sequence,
                        "step_type": "lifecycle",
                        "tool_id": None,
                        "input": raw.get("input") or {},
                    }
                )
                sequence += 1
                continue
            if tool_id not in allowed:
                continue
            steps.append(
                {
                    "sequence": sequence,
                    "step_type": "tool",
                    "tool_id": tool_id,
                    "input": raw.get("input") or {},
                }
            )
            sequence += 1
    else:

        def add_tool(tool_id: str, arguments: dict[str, Any] | None = None) -> None:
            if tool_id in allowed:
                steps.append(
                    {
                        "sequence": len(steps) + 1,
                        "step_type": "tool",
                        "tool_id": tool_id,
                        "input": arguments or {},
                    }
                )

        def add_wait() -> None:
            steps.append(
                {
                    "sequence": len(steps) + 1,
                    "step_type": "wait",
                    "tool_id": None,
                    "input": {"delay_seconds": wait_s},
                }
            )

        text = (objective or kind).lower()
        if kind == "appointment" or "appointment" in text:
            add_tool("appointment_lookup", {"query": objective})
            add_tool("appointment_book", {"query": objective})
            add_tool("send_notification", {"message": objective or "appointment confirmation", "channel": "sms"})
            steps.append(
                {
                    "sequence": len(steps) + 1,
                    "step_type": "lifecycle",
                    "tool_id": None,
                    "input": {"state": "converted", "source": "system"},
                }
            )
        elif kind == "retention" or "dissatisf" in text or "churn" in text:
            add_tool("crm_lookup", {"query": objective})
            add_tool("create_support_request", {"summary": objective or "retention follow-up"})
            add_tool("send_notification", {"message": objective or "we are looking into this", "channel": "sms"})
            steps.append(
                {
                    "sequence": len(steps) + 1,
                    "step_type": "lifecycle",
                    "tool_id": None,
                    "input": {"state": "retention", "source": "system"},
                }
            )
        elif kind in {"re_engagement", "missed_call"}:
            add_tool("send_notification", {"message": objective or "we missed you", "channel": "sms"})
            add_wait()
            add_tool("send_notification", {"message": "following up", "channel": "sms"})
            steps.append(
                {
                    "sequence": len(steps) + 1,
                    "step_type": "lifecycle",
                    "tool_id": None,
                    "input": {"state": "re_engagement", "source": "system"},
                }
            )
        elif kind in {"payment_reminder", "post_service"}:
            add_tool("send_notification", {"message": objective or kind.replace("_", " "), "channel": "sms"})
            add_wait()
            add_tool("send_notification", {"message": "final follow-up", "channel": "sms"})
        else:
            add_tool("send_notification", {"message": objective or "requested information", "channel": "sms"})
            add_wait()
            add_tool("send_notification", {"message": "follow-up", "channel": "sms"})
            steps.append(
                {
                    "sequence": len(steps) + 1,
                    "step_type": "lifecycle",
                    "tool_id": None,
                    "input": {"state": "interested", "source": "system"},
                }
            )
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
    return "\n".join(lines[:20])
