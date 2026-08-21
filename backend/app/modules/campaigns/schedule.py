"""Calling-window and campaign schedule helpers."""

from __future__ import annotations

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


DEFAULT_SCHEDULE = {
    "days": ["mon", "tue", "wed", "thu", "fri"],
    "windows": [{"start": "09:00", "end": "17:00"}],
}


def _tz(name: str | None):
    try:
        return ZoneInfo(name or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")[:2]
    return time(int(hour), int(minute))


def is_within_calling_window(
    *,
    timezone: str | None,
    schedule_config: dict | None,
    operating_hours: dict | None = None,
    now: datetime | None = None,
) -> bool:
    """Return True when outbound dialing is allowed at `now`."""
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    local = current.astimezone(_tz(timezone))

    schedule = schedule_config or {}
    start_at = schedule.get("start_at") or schedule.get("start_time")
    end_at = schedule.get("end_at") or schedule.get("end_time")
    if start_at:
        start_dt = datetime.fromisoformat(str(start_at).replace("Z", "+00:00"))
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=UTC)
        if current < start_dt:
            return False
    if end_at:
        end_dt = datetime.fromisoformat(str(end_at).replace("Z", "+00:00"))
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=UTC)
        if current > end_dt:
            return False

    hours = schedule or operating_hours or DEFAULT_SCHEDULE
    days = [str(item).lower()[:3] for item in hours.get("days") or DEFAULT_SCHEDULE["days"]]
    weekday = WEEKDAY_KEYS[local.weekday()]
    if days and weekday not in days:
        return False

    windows = hours.get("windows") or hours.get("calling_windows") or DEFAULT_SCHEDULE["windows"]
    if not windows:
        return True
    local_time = local.timetz().replace(tzinfo=None)
    for window in windows:
        start = _parse_hhmm(str(window.get("start") or "00:00"))
        end = _parse_hhmm(str(window.get("end") or "23:59"))
        if start <= local_time <= end:
            return True
    return False
