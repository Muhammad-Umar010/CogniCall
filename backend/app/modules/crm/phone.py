"""Phone number normalization for CRM matching."""

from __future__ import annotations


def normalize_phone(raw: str | None) -> str:
    if not raw:
        return ""
    stripped = raw.strip()
    digits = "".join(ch for ch in stripped if ch.isdigit())
    if not digits:
        return ""
    if stripped.startswith("+"):
        return f"+{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    if len(digits) == 10:
        return f"+1{digits}"
    return f"+{digits}"


def phone_search_values(normalized: str) -> list[str]:
    digits = "".join(ch for ch in normalized if ch.isdigit())
    values: list[str] = []
    for candidate in (normalized, digits, digits[-10:] if len(digits) >= 10 else ""):
        if candidate and candidate not in values:
            values.append(candidate)
    return values


def caller_phone(
    *,
    direction: str | None,
    phone_number: str | None,
    from_number: str | None,
    to_number: str | None,
) -> str:
    if (direction or "").lower() == "inbound":
        return normalize_phone(from_number or phone_number)
    return normalize_phone(to_number or phone_number)
