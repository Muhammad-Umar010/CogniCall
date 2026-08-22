"""Extract important facts from conversation text. Never invent values."""

from __future__ import annotations

import re

from app.providers.protocols import LLMMessage

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("customer_name", re.compile(r"\b(?:my name is|this is|i am|i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", re.I)),
    ("order_number", re.compile(r"\b(?:order(?:\s+number)?|order\s*#)\s*[:#]?\s*([A-Z0-9-]{4,})\b", re.I)),
    ("account_id", re.compile(r"\b(?:account(?:\s+number)?|acct)\s*[:#]?\s*([A-Z0-9-]{4,})\b", re.I)),
    ("email", re.compile(r"\b([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})\b", re.I)),
    ("phone", re.compile(r"\b(\+?\d[\d\-\s]{8,}\d)\b")),
    ("appointment", re.compile(r"\b(?:appointment|book(?:ing)?)\s+(?:for|on)\s+([A-Za-z0-9 ,/-]{3,40})", re.I)),
]


def extract_facts(messages: list[LLMMessage], existing: dict[str, str] | None = None) -> dict[str, str]:
    facts = dict(existing or {})
    for message in messages:
        if message.role not in {"user", "tool"} or not message.content:
            continue
        for key, pattern in PATTERNS:
            if key in facts:
                continue
            match = pattern.search(message.content)
            if match:
                value = match.group(1).strip()
                if value:
                    facts[key] = value[:120]
    return facts
