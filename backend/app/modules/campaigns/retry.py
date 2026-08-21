"""Retry policy evaluation for campaign contacts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.modules.campaigns.dispositions import (
    DEFAULT_NON_RETRYABLE,
    DEFAULT_RETRYABLE,
    normalize_disposition,
)

DEFAULT_RETRY_CONFIG = {
    "max_attempts": 3,
    "retry_delay_seconds": 300,
    "retryable_outcomes": list(DEFAULT_RETRYABLE),
    "non_retryable_outcomes": list(DEFAULT_NON_RETRYABLE),
}


def retry_config(raw: dict | None) -> dict:
    merged = dict(DEFAULT_RETRY_CONFIG)
    if raw:
        merged.update({k: v for k, v in raw.items() if v is not None})
    return merged


def should_retry(*, disposition: str | None, attempt_count: int, config: dict | None) -> bool:
    policy = retry_config(config)
    max_attempts = int(policy.get("max_attempts") or 3)
    if attempt_count >= max_attempts:
        return False
    code = normalize_disposition(disposition)
    non_retryable = {normalize_disposition(item) for item in policy.get("non_retryable_outcomes") or []}
    retryable = {normalize_disposition(item) for item in policy.get("retryable_outcomes") or []}
    if code in non_retryable:
        return False
    if retryable and code not in retryable:
        return False
    return True


def next_retry_at(*, config: dict | None, now: datetime | None = None) -> datetime:
    policy = retry_config(config)
    delay = int(policy.get("retry_delay_seconds") or 300)
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return current + timedelta(seconds=max(0, delay))
