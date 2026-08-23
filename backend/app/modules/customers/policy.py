"""Server-side outbound communication policy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

OUTBOUND_TOOLS = frozenset({"send_notification"})
CHANNEL_ALIASES = {
    "sms": "sms",
    "text": "sms",
    "message": "sms",
    "email": "email",
    "voice": "voice",
    "call": "voice",
    "phone": "voice",
    "notification": "sms",
}


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str | None = None


def _parse_hour(value: str | None) -> time | None:
    if not value:
        return None
    text = value.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None


def in_quiet_hours(*, start: str | None, end: str | None, timezone_name: str | None, now: datetime | None = None) -> bool:
    start_t = _parse_hour(start)
    end_t = _parse_hour(end)
    if start_t is None or end_t is None:
        return False
    current = now or datetime.now(UTC)
    try:
        tz = ZoneInfo(timezone_name or "UTC")
    except Exception:
        tz = ZoneInfo("UTC")
    local = current.astimezone(tz).time()
    if start_t <= end_t:
        return start_t <= local < end_t
    return local >= start_t or local < end_t


def evaluate_outbound(
    preferences,
    *,
    channel: str,
    recent_count: int = 0,
    now: datetime | None = None,
) -> PolicyDecision:
    channel_key = CHANNEL_ALIASES.get((channel or "sms").lower(), (channel or "sms").lower())
    if getattr(preferences, "do_not_contact", False):
        return PolicyDecision(False, "do_not_contact")
    if getattr(preferences, "opted_out", False):
        return PolicyDecision(False, "opted_out")
    if channel_key == "sms" and not getattr(preferences, "sms_enabled", True):
        return PolicyDecision(False, "sms_opt_out")
    if channel_key == "email" and not getattr(preferences, "email_enabled", True):
        return PolicyDecision(False, "email_opt_out")
    if channel_key == "voice" and not getattr(preferences, "voice_enabled", True):
        return PolicyDecision(False, "voice_opt_out")
    if in_quiet_hours(
        start=getattr(preferences, "quiet_hours_start", None),
        end=getattr(preferences, "quiet_hours_end", None),
        timezone_name=getattr(preferences, "timezone", None),
        now=now,
    ):
        return PolicyDecision(False, "quiet_hours")
    raw_limit = getattr(preferences, "frequency_limit_per_day", 3)
    limit = 3 if raw_limit is None else int(raw_limit)
    if recent_count >= limit:
        return PolicyDecision(False, "frequency_limit")
    return PolicyDecision(True, None)


def preferred_channel(preferences) -> str:
    preferred = getattr(preferences, "preferred_channel", None)
    if preferred:
        return CHANNEL_ALIASES.get(preferred.lower(), preferred.lower())
    if getattr(preferences, "sms_enabled", True):
        return "sms"
    if getattr(preferences, "email_enabled", True):
        return "email"
    if getattr(preferences, "voice_enabled", True):
        return "voice"
    return "sms"
