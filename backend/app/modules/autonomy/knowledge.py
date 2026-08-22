"""Knowledge intelligence over recorded gaps. Never invents company facts."""

from __future__ import annotations

import re
from typing import Any

_NORMALIZE = re.compile(r"[^a-z0-9\s]+")


def normalize_question(text: str) -> str:
    cleaned = _NORMALIZE.sub(" ", (text or "").lower())
    return " ".join(cleaned.split())[:180]


def suggest_knowledge_action(gap: dict[str, Any]) -> dict[str, Any]:
    """Suggest a human-reviewed knowledge improvement. Does not write documents."""
    reason = str(gap.get("reason") or "")
    count = int(gap.get("occurrence_count") or gap.get("frequency") or 1)
    pattern = gap.get("question_pattern") or normalize_question(str(gap.get("query") or ""))
    if reason in {"unanswered", "empty", "low_confidence"}:
        action = "Add a tenant-approved document that answers this repeated question."
    elif reason == "conflict":
        action = "Review conflicting documents; do not auto-merge facts."
    elif reason == "stale":
        action = "Review the source document for outdated content. Do not auto-rewrite it."
    else:
        action = "Review retrieval logs and confirm whether a source exists."
    return {
        "question_pattern": pattern,
        "suggested_action": action,
        "invents_facts": False,
        "requires_human_content": True,
        "frequency": count,
        "status": gap.get("status") or "open",
    }
