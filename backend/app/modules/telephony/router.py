"""Telephony webhook routes — provider callbacks (signature verified)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Form, Header, Request, Response

from app.api.deps import CurrentUser, DbSession
from app.modules.telephony.exceptions import TelephonyError, TelephonyWebhookError
from app.modules.telephony.service import TelephonyService

logger = logging.getLogger(__name__)

router = APIRouter()


def _form_params(form: dict[str, str]) -> dict[str, str]:
    return {k: str(v) for k, v in form.items()}


@router.post("/twilio/voice")
async def twilio_voice_webhook(
    request: Request,
    db: DbSession,
    x_twilio_signature: str | None = Header(default=None, alias="X-Twilio-Signature"),
) -> Response:
    form = await request.form()
    params = _form_params(dict(form))
    service = TelephonyService(db)
    try:
        # Outbound calls hit this URL after answer; inbound calls also use it.
        if params.get("Direction", "").startswith("outbound"):
            twiml = await service.resolve_outbound_twiml(
                params=params,
                signature=x_twilio_signature,
                request_url=str(request.url),
            )
        else:
            twiml = await service.handle_inbound_voice(
                params=params,
                signature=x_twilio_signature,
                request_url=str(request.url),
            )
    except TelephonyWebhookError as exc:
        logger.warning("Twilio voice webhook rejected: %s", exc.message)
        return Response(status_code=403, content="Forbidden")
    except TelephonyError as exc:
        logger.error("Twilio voice webhook error: %s", exc.message)
        twiml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response><Say>An error occurred.</Say><Hangup/></Response>"
        )
    return Response(content=twiml, media_type="application/xml")


@router.post("/twilio/status")
async def twilio_status_webhook(
    request: Request,
    db: DbSession,
    x_twilio_signature: str | None = Header(default=None, alias="X-Twilio-Signature"),
) -> Response:
    form = await request.form()
    params = _form_params(dict(form))
    service = TelephonyService(db)
    try:
        await service.handle_status_webhook(
            params=params,
            signature=x_twilio_signature,
            request_url=str(request.url),
        )
    except TelephonyWebhookError:
        return Response(status_code=403, content="Forbidden")
    return Response(status_code=204)


@router.post("/twilio/recording")
async def twilio_recording_webhook(
    request: Request,
    db: DbSession,
    x_twilio_signature: str | None = Header(default=None, alias="X-Twilio-Signature"),
) -> Response:
    form = await request.form()
    params = _form_params(dict(form))
    service = TelephonyService(db)
    try:
        await service.handle_recording_webhook(
            params=params,
            signature=x_twilio_signature,
            request_url=str(request.url),
        )
    except TelephonyWebhookError:
        return Response(status_code=403, content="Forbidden")
    return Response(status_code=204)


@router.get("/status")
async def telephony_configuration_status(user: CurrentUser, db: DbSession) -> dict:
    return await TelephonyService(db, user.tenant_id).get_configuration_status()
