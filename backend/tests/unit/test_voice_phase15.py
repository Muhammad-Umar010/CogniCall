"""Phase 15 call lifecycle, voicemail, and disposition tests."""

from app.modules.calls.state_machine import apply_transition, can_transition
from app.modules.campaigns.dispositions import map_disposition
from app.modules.telephony.twilio.provider import TwilioTelephonyProvider


def test_voicemail_and_no_answer_are_terminal() -> None:
    assert can_transition("ringing", "no_answer") is True
    assert can_transition("in_progress", "voicemail") is True
    assert apply_transition("completed", "voicemail") == "completed"
    assert apply_transition("ringing", "no_answer") == "no_answer"
    assert apply_transition("queued", "disconnected") == "disconnected"


def test_twilio_maps_no_answer_and_machine_to_honest_outcomes() -> None:
    provider = TwilioTelephonyProvider(
        account_sid="ACtest",
        auth_token="token",
        from_number="+15550001111",
    )
    no_answer = provider.parse_status_event(
        {"CallSid": "CA1", "CallStatus": "no-answer", "CallDuration": "0"}
    )
    assert no_answer.status == "no_answer"
    assert no_answer.failure_reason == "no-answer"

    busy = provider.parse_status_event({"CallSid": "CA2", "CallStatus": "busy"})
    assert busy.status == "failed"
    assert busy.failure_reason == "busy"

    machine = provider.parse_status_event(
        {"CallSid": "CA3", "CallStatus": "in-progress", "AnsweredBy": "machine_start"}
    )
    assert machine.status == "voicemail"
    assert machine.answered_by == "machine_start"


def test_dispositions_for_voicemail_and_no_answer() -> None:
    assert (
        map_disposition(
            call_status="no_answer",
            failure_reason="no-answer",
            resolution_outcome=None,
            intelligence_outcome=None,
        )
        == "NO_ANSWER"
    )
    assert (
        map_disposition(
            call_status="voicemail",
            failure_reason="voicemail:machine_start",
            resolution_outcome=None,
            intelligence_outcome=None,
        )
        == "VOICEMAIL"
    )
