"""Shared utility functions."""

import re
from uuid import UUID


def slugify(text: str) -> str:
    """Convert text to URL-safe slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def mask_phone_number(phone: str) -> str:
    """Mask phone number for display (e.g., +1***-***-1234)."""
    if len(phone) < 4:
        return "***"
    return phone[:2] + "*" * (len(phone) - 6) + phone[-4:]


def is_valid_uuid(value: str) -> bool:
    """Check if string is a valid UUID."""
    try:
        UUID(value)
        return True
    except ValueError:
        return False
