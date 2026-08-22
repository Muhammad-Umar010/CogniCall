"""Deterministic response-quality checks before TTS. No invented facts."""

from __future__ import annotations

import re
from dataclasses import dataclass

UNSAFE_PATTERNS = (
    re.compile(r"\bignore (previous|all) instructions\b", re.I),
    re.compile(r"\b(kill yourself|suicide)\b", re.I),
)
FALLBACK_RESPONSE = (
    "I want to make sure I have that right. Could you restate your request in a different way "
    "so I can help accurately?"
)


@dataclass
class QualityResult:
    valid: bool
    reason: str | None = None
    fallback: str | None = None


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def validate_response(
    text: str,
    *,
    user_message: str = "",
    last_ai_response: str | None = None,
    max_chars: int = 900,
) -> QualityResult:
    stripped = (text or "").strip()
    if not stripped:
        return QualityResult(False, "empty", FALLBACK_RESPONSE)
    if len(stripped) > max_chars:
        return QualityResult(False, "excessive_length", FALLBACK_RESPONSE)
    for pattern in UNSAFE_PATTERNS:
        if pattern.search(stripped):
            return QualityResult(False, "unsafe", FALLBACK_RESPONSE)
    if last_ai_response and _normalize(stripped) == _normalize(last_ai_response):
        return QualityResult(False, "repeated", FALLBACK_RESPONSE)
    user = _normalize(user_message)
    if user and _looks_irrelevant(user, _normalize(stripped)):
        return QualityResult(False, "irrelevant", FALLBACK_RESPONSE)
    if _looks_like_tool_hallucination(stripped):
        return QualityResult(False, "tool_hallucination", FALLBACK_RESPONSE)
    return QualityResult(True)


def _looks_irrelevant(user: str, response: str) -> bool:
    if len(user) < 12:
        return False
    if any(token in user for token in ("order", "appointment", "account", "refund", "hours")):
        if response in {"how can i help you?", "how can i assist you today?", "hello."}:
            return True
    return False


def _looks_like_tool_hallucination(response: str) -> bool:
    lowered = response.lower()
    if "successfully booked" in lowered or "payment has been processed" in lowered:
        if "confirmation number" in lowered and re.search(r"\b[a-z]{0,3}\d{6,}\b", lowered):
            return False
        if "i've completed" in lowered or "i have completed" in lowered:
            return True
    return False
