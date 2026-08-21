"""Subscription lifecycle helpers — status evaluation without provider trust."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum

from app.modules.billing.plans import add_calendar_months


class SubscriptionStatus(StrEnum):
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    PAYMENT_FAILED = "payment_failed"
    CONFIGURATION_REQUIRED = "configuration_required"


ACTIVE_ACCESS_STATUSES = {
    SubscriptionStatus.TRIALING.value,
    SubscriptionStatus.ACTIVE.value,
    SubscriptionStatus.PAST_DUE.value,
}

TERMINAL_STATUSES = {
    SubscriptionStatus.CANCELLED.value,
    SubscriptionStatus.EXPIRED.value,
}

GRACE_PERIOD_DAYS = 7
TRIAL_MONTHS = 1


def utcnow() -> datetime:
    return datetime.now(UTC)


def add_months(dt: datetime, months: int) -> datetime:
    year, month, day = add_calendar_months(dt.year, dt.month, dt.day, months)
    return dt.replace(year=year, month=month, day=day)


def trial_window(start: datetime | None = None) -> tuple[datetime, datetime]:
    start_at = start or utcnow()
    return start_at, add_months(start_at, TRIAL_MONTHS)


def grace_deadline(failed_at: datetime | None = None) -> datetime:
    return (failed_at or utcnow()) + timedelta(days=GRACE_PERIOD_DAYS)


def evaluate_status(
    *,
    status: str,
    now: datetime,
    trial_end: datetime | None = None,
    current_period_end: datetime | None = None,
    cancel_at_period_end: bool = False,
    grace_period_end: datetime | None = None,
) -> str:
    """Derive the effective status from stored fields and server time.

    Does not extend trials. Provider-reported success is applied by webhook
    handling before this function runs.
    """
    if status == SubscriptionStatus.TRIALING.value:
        if trial_end is not None and now >= trial_end:
            return SubscriptionStatus.EXPIRED.value
        return SubscriptionStatus.TRIALING.value

    if status == SubscriptionStatus.PAYMENT_FAILED.value:
        if grace_period_end is not None and now >= grace_period_end:
            return SubscriptionStatus.EXPIRED.value
        return SubscriptionStatus.PAYMENT_FAILED.value

    if status == SubscriptionStatus.PAST_DUE.value:
        if grace_period_end is not None and now >= grace_period_end:
            return SubscriptionStatus.EXPIRED.value
        return SubscriptionStatus.PAST_DUE.value

    if status == SubscriptionStatus.ACTIVE.value and cancel_at_period_end:
        if current_period_end is not None and now >= current_period_end:
            return SubscriptionStatus.CANCELLED.value
        return SubscriptionStatus.ACTIVE.value

    if status == SubscriptionStatus.CANCELLED.value:
        if current_period_end is not None and now < current_period_end:
            return SubscriptionStatus.CANCELLED.value
        if current_period_end is not None and now >= current_period_end:
            return SubscriptionStatus.EXPIRED.value
        return SubscriptionStatus.CANCELLED.value

    return status


def map_provider_status(provider_status: str) -> str:
    normalized = (provider_status or "").strip().lower().replace("-", "_")
    mapping = {
        "trialing": SubscriptionStatus.TRIALING.value,
        "active": SubscriptionStatus.ACTIVE.value,
        "past_due": SubscriptionStatus.PAST_DUE.value,
        "canceled": SubscriptionStatus.CANCELLED.value,
        "cancelled": SubscriptionStatus.CANCELLED.value,
        "unpaid": SubscriptionStatus.PAYMENT_FAILED.value,
        "incomplete": SubscriptionStatus.PAYMENT_FAILED.value,
        "incomplete_expired": SubscriptionStatus.EXPIRED.value,
        "paused": SubscriptionStatus.PAST_DUE.value,
        "expired": SubscriptionStatus.EXPIRED.value,
        "payment_failed": SubscriptionStatus.PAYMENT_FAILED.value,
        "configuration_required": SubscriptionStatus.CONFIGURATION_REQUIRED.value,
    }
    return mapping.get(normalized, SubscriptionStatus.CONFIGURATION_REQUIRED.value)
