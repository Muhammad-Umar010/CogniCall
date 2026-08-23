"""Outbound consent and quiet-hour policy."""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.modules.customers.policy import evaluate_outbound, in_quiet_hours, preferred_channel


def _prefs(**overrides):
    base = dict(
        do_not_contact=False,
        opted_out=False,
        sms_enabled=True,
        email_enabled=True,
        voice_enabled=True,
        quiet_hours_start=None,
        quiet_hours_end=None,
        timezone="UTC",
        frequency_limit_per_day=3,
        preferred_channel="sms",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_opt_out_and_do_not_contact():
    blocked = evaluate_outbound(_prefs(opted_out=True), channel="sms")
    assert blocked.allowed is False
    assert blocked.reason == "opted_out"
    blocked = evaluate_outbound(_prefs(do_not_contact=True), channel="voice")
    assert blocked.allowed is False
    assert blocked.reason == "do_not_contact"


def test_channel_and_frequency_limits():
    blocked = evaluate_outbound(_prefs(sms_enabled=False), channel="sms")
    assert blocked.reason == "sms_opt_out"
    blocked = evaluate_outbound(_prefs(frequency_limit_per_day=0), channel="sms", recent_count=0)
    assert blocked.reason == "frequency_limit"
    allowed = evaluate_outbound(_prefs(), channel="email", recent_count=1)
    assert allowed.allowed is True


def test_quiet_hours_and_preferred_channel():
    noon = datetime(2026, 8, 23, 12, 0, tzinfo=UTC)
    assert in_quiet_hours(start="00:00", end="23:59", timezone_name="UTC", now=noon) is True
    blocked = evaluate_outbound(
        _prefs(quiet_hours_start="00:00", quiet_hours_end="23:59"),
        channel="sms",
        now=noon,
    )
    assert blocked.reason == "quiet_hours"
    assert preferred_channel(_prefs(preferred_channel="email")) == "email"
