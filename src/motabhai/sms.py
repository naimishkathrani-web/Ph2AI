"""Independent SMS assistance with US-region Gemini and an Exotel adapter.

The handler requires stored explicit Google-processing consent and remains
disabled until account-level inbound SMS, DLT and webhook security are verified.
"""
from __future__ import annotations

import os
import re
import secrets
from base64 import b64decode
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from motabhai.profiles import normalize_e164, profile_store_from_env


router = APIRouter()
_E164 = re.compile(r"\+[1-9][0-9]{7,14}\Z")
_MAX_BODY = 2000
_MAX_REPLY_CHARS = 30  # Exotel DLT scrubbing limits each {#var#} value to 30 chars.
_REPLY_PREFIX = "Ph2AI service reply: "


def _configured(name: str) -> str:
    return os.getenv(name, "").strip()


async def _reply_to_text(text: str) -> str:
    """Generate one concise answer using the configured Mumbai Vertex model."""
    project = _configured("GOOGLE_CLOUD_PROJECT")
    location = _configured("GOOGLE_CLOUD_LOCATION") or "us"
    if location != "us":
        raise RuntimeError("SMS AI endpoint must use the US multi-region")
    model = _configured("GOOGLE_TEXT_MODEL") or "gemini-3.5-flash"
    if not project:
        raise RuntimeError("Google AI is not configured")

    from google import genai
    from google.genai import types

    client = genai.Client(enterprise=True, project=project, location=location)
    result = await client.aio.models.generate_content(
        model=model,
        contents=(
            "You are Ph2AI, a helpful assistant for everyday questions. "
            "Answer in the language used by the sender, in at most 240 characters. "
            "Do not invent live facts, prices, phone numbers, or schedules. "
            "If unsure, say briefly that you are unsure. Never request OTP, PIN, "
            "Aadhaar, or bank details. Message: " + text[:_MAX_BODY]
        ),
        config=types.GenerateContentConfig(max_output_tokens=120),
    )
    answer = (result.text or "").strip()
    if not answer:
        raise RuntimeError("Google AI returned an empty answer")
    answer = " ".join(answer.split())
    if len(answer) > _MAX_REPLY_CHARS:
        answer = answer[:_MAX_REPLY_CHARS].rsplit(" ", 1)[0] or answer[:_MAX_REPLY_CHARS]
    return answer


async def _send_exotel_sms(to: str, body: str, template_kind: str) -> None:
    sid = _configured("EXOTEL_ACCOUNT_SID")
    api_key = _configured("EXOTEL_API_KEY")
    api_token = _configured("EXOTEL_API_TOKEN")
    sender = _configured("EXOTEL_SMS_FROM")
    dlt_entity = _configured("EXOTEL_DLT_ENTITY_ID")
    if template_kind not in {"CONSENT", "OPTIN", "STOP", "REPLY"}:
        raise RuntimeError("SMS template type is invalid")
    template = _configured(f"EXOTEL_DLT_TEMPLATE_{template_kind}_ID")
    if not all((sid, api_key, api_token, sender, dlt_entity, template)):
        raise RuntimeError("Exotel SMS and DLT configuration is incomplete")

    host = _configured("EXOTEL_API_HOST") or "api.in.exotel.com"
    if host not in {"api.in.exotel.com", "api.exotel.com"}:
        raise RuntimeError("Exotel host is not on the allowed list")
    data = {"From": sender, "To": to, "Body": body, "DltEntityId": dlt_entity}
    data["DltTemplateId"] = template

    url = f"https://{host}/v1/Accounts/{quote(sid, safe='')}/Sms/send"
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, data=data, auth=(api_key, api_token))
    response.raise_for_status()


@router.post("/webhooks/exotel/sms", include_in_schema=False)
async def inbound_sms(
    request: Request,
    x_motabhai_webhook_token: str = Header(default=""),
):
    expected = _configured("MOTABHAI_SMS_WEBHOOK_TOKEN")
    expected_user = _configured("MOTABHAI_SMS_WEBHOOK_USER")
    expected_password = _configured("MOTABHAI_SMS_WEBHOOK_PASSWORD")
    enabled = _configured("MOTABHAI_SMS_ENABLED") == "1"
    if not enabled:
        raise HTTPException(503, "SMS route is not enabled")
    header_ok = bool(expected and secrets.compare_digest(expected, x_motabhai_webhook_token))
    basic_ok = False
    authorization = request.headers.get("authorization", "")
    if expected_user and expected_password and authorization.startswith("Basic "):
        try:
            supplied = b64decode(authorization[6:], validate=True).decode("utf-8")
            supplied_user, separator, supplied_password = supplied.partition(":")
            basic_ok = bool(
                separator
                and secrets.compare_digest(expected_user, supplied_user)
                and secrets.compare_digest(expected_password, supplied_password)
            )
        except (ValueError, UnicodeDecodeError):
            basic_ok = False
    if not (header_ok or basic_ok):
        raise HTTPException(401, "Webhook authentication required")

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = await request.json()
    else:
        payload = dict(await request.form())
    if not isinstance(payload, dict):
        raise HTTPException(400, "Invalid message payload")

    sender = normalize_e164(payload.get("From") or payload.get("from"))
    text = str(payload.get("Body") or payload.get("body") or "").strip()
    provider_id = next((
        str(payload.get(key)).strip()
        for key in ("SmsSid", "MessageSid", "MessageId", "message_id", "id")
        if payload.get(key) is not None and str(payload.get(key)).strip()
    ), "")
    if not sender or not text or len(text) > _MAX_BODY:
        raise HTTPException(400, "Invalid sender or message")
    if not provider_id or len(provider_id) > 256:
        raise HTTPException(400, "Provider message ID is required")
    store = None
    claimed = False
    try:
        store = profile_store_from_env()
        if store is None:
            raise RuntimeError("SMS processing consent store is not configured")
        claimed = await store.claim_sms_webhook(provider_id)
        if not claimed:
            return {"accepted": True, "duplicate": True}
        command = text.strip().upper()
        if command == "STOP":
            await store.set_sms_consent(sender, False)
            await _send_exotel_sms(
                sender, "Ph2AI SMS replies are paused. Reply YES to opt in again.", "STOP"
            )
            result = {"accepted": True, "consent": "revoked"}
        elif not await store.sms_consent(sender):
            if command == "YES":
                await store.set_sms_consent(sender, True)
                await _send_exotel_sms(
                    sender,
                    "Thanks. Your SMS questions will be processed by Google in the United States. Send your question to continue.",
                    "OPTIN",
                )
                result = {"accepted": True, "consent": "granted"}
            else:
                await _send_exotel_sms(
                    sender,
                    "Ph2AI can answer SMS using Google AI processed in the United States. Reply YES to agree; reply STOP to opt out. Your message was not sent to AI.",
                    "CONSENT",
                )
                result = {"accepted": True, "consent": "pending"}
        else:
            answer = await _reply_to_text(text)
            await _send_exotel_sms(sender, _REPLY_PREFIX + answer, "REPLY")
            result = {"accepted": True}
        await store.complete_sms_webhook(provider_id)
    except Exception:
        if claimed and store is not None:
            try:
                await store.release_sms_webhook(provider_id)
            except Exception:
                pass
        # Do not log personal text, phone numbers, or provider response bodies.
        raise HTTPException(503, "Message could not be processed") from None
    return result
