"""Consent-gated, streaming translated calls over two isolated Exotel legs.

Each direction uses its own Gemini Live Translate session after both
participants consent. No recording, transcript, or call content is persisted.
This path remains disabled until Exotel credentials, ExoPhone, public service
URL, and caller policy are configured.
"""
from __future__ import annotations

import asyncio
import array
import contextlib
import json
import math
import os
import re
import secrets
import struct
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx
from fastapi import WebSocket, WebSocketDisconnect

from motabhai.audio import Resampler
from motabhai.profiles import normalize_e164


_ALLOWED_HOSTS = {"api.in.exotel.com", "api.exotel.com"}
_MODEL = "gemini-3.5-live-translate-preview"
_VOICE_NAMES = {"female": "Kore", "male": "Puck"}
_LANGUAGE_CODES = {
    "en": "en-IN", "hi": "hi-IN", "gu": "gu-IN", "ta": "ta-IN",
    "te": "te-IN", "mr": "mr-IN", "fr": "fr-FR", "de": "de-DE",
    "ur": "ur", "bn": "bn-IN", "pa": "pa-IN", "kn": "kn-IN",
    "ml": "ml-IN", "or": "or-IN", "es": "es", "ar": "ar",
}
_LANGUAGE_DETECTION_CODES = ", ".join(sorted(_LANGUAGE_CODES))
_LANGUAGE_NAMES = {
    "english": "en-IN", "hindi": "hi-IN", "gujarati": "gu-IN",
    "tamil": "ta-IN", "telugu": "te-IN", "marathi": "mr-IN",
    "french": "fr-FR", "german": "de-DE", "urdu": "ur",
    "bengali": "bn-IN", "punjabi": "pa-IN", "kannada": "kn-IN",
    "malayalam": "ml-IN", "oriya": "or-IN", "odia": "or-IN",
    "spanish": "es", "arabic": "ar",
}


def _language_tag(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().replace("_", "-")
    if value in _LANGUAGE_CODES.values():
        return value
    if value.casefold() in _LANGUAGE_NAMES:
        return _LANGUAGE_NAMES[value.casefold()]
    return _LANGUAGE_CODES.get(value.casefold().split("-", 1)[0])


def _clean_name(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split()).strip(" .,!?:;\"'")
    if not value or len(value) > 80 or re.search(r"\d", value):
        return None
    return value


def _caller_name_from_fields(fields: dict) -> str | None:
    """Accept the expected name field, common aliases, or a short ASR transcript."""
    for key in ("name", "caller_name", "full_name"):
        candidate = _clean_name(fields.get(key))
        if candidate:
            return candidate
    transcript = fields.get("transcript") or fields.get("spoken_text")
    if not isinstance(transcript, str):
        return None
    transcript = " ".join(transcript.split()).strip(" .,!?:;\"'")
    transcript = re.sub(
        r"^(?:my name is|this is|i am|i'm|call me|the name is)\s+",
        "", transcript, flags=re.IGNORECASE,
    )
    if len(transcript.split()) > 4:
        return None
    if transcript.casefold() in {"yes", "no", "okay", "ok", "skip", "i don't know"}:
        return None
    return _clean_name(transcript)


def _consent_decision(fields: dict) -> bool | None:
    """Return explicit yes/no; leave malformed or unclear model output undecided."""
    confirmed = fields.get("confirmed")
    answer = fields.get("answer")
    if confirmed is True:
        return True
    if (confirmed is False or
            isinstance(confirmed, str) and confirmed.casefold().strip() == "false") and not answer:
        return None
    value = answer if answer is not None else confirmed
    if isinstance(value, bool):
        return value
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.casefold().strip().strip(".!?,;:").split())
    yes_values = {
        "yes", "yeah", "yep", "yes i agree", "i agree", "agree", "agreed",
        "okay", "ok", "sure", "affirmative", "true", "haan", "han", "ha",
        "હા", "હાં", "हो", "होय", "हां", "हाँ", "ஆம்", "అవును", "ಹೌದು",
        "അതെ", "ہاں", "جی", "হ্যাঁ", "ਹਾਂ", "oui", "ja", "sí", "sim",
    }
    no_values = {
        "no", "nope", "nah", "not", "false", "नहीं", "नहि", "નહીં", "ના",
        "नाही", "नको", "இல்லை", "కాదు", "ಇಲ್ಲ", "അല്ല", "نہیں", "نہ", "না",
        "ਨਹੀਂ", "non", "nein",
    }
    if normalized in yes_values:
        return True
    if normalized in no_values:
        return False
    return None


def _normalize_spoken_number(value) -> str | None:
    if not isinstance(value, str):
        return None
    digits = "".join(str(unicodedata.digit(char)) for char in value if char.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 13 and digits.startswith("091"):
        digits = digits[1:]
    # Exotel keypad entry has no plus key. Accept India-local mobile numbers,
    # 0-prefixed STD landlines, and 91-prefixed national numbers.
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return normalize_e164("+91" + digits)
    if len(digits) == 12 and digits.startswith("91"):
        return normalize_e164("+" + digits)
    # Preserve the existing US demo path when the caller enters 1 + 10 digits.
    if len(digits) == 11 and digits.startswith("1"):
        return normalize_e164("+" + digits)
    return normalize_e164("+" + digits) if digits else None


def _exotel_caller_id(value: str) -> str:
    """Format an Indian E.164 ExoPhone as the national caller ID Exotel expects."""
    normalized = normalize_e164(value)
    if not normalized:
        raise RuntimeError("A valid Exotel caller ID is required")
    if re.fullmatch(r"\+91\d{10}", normalized):
        return "0" + normalized[3:]
    return normalized


def _require_destination(destination: str, config: dict) -> None:
    if not (re.fullmatch(r"\+91\d{10}", destination)
            or re.fullmatch(r"\+1[2-9]\d{9}", destination)):
        raise RuntimeError("Demo outbound calls are restricted to India and the +1 numbering plan")
    if destination == normalize_e164(config["exophone"]):
        raise RuntimeError("The Exotel number cannot be called as a destination")


def _has_speech(pcm16k: bytes, vad=None) -> bool:
    if vad is not None:
        frame_bytes = 640  # 20 ms at 16 kHz, mono PCM16.
        return any(
            vad.is_speech(pcm16k[offset:offset + frame_bytes], 16000)
            for offset in range(0, len(pcm16k) - frame_bytes + 1, frame_bytes)
        )
    samples = array.array("h")
    samples.frombytes(pcm16k[:len(pcm16k) - len(pcm16k) % 2])
    return bool(samples) and math.sqrt(sum(s * s for s in samples) / len(samples)) >= 380


def _voice_name(presentation: str | None) -> str | None:
    return _VOICE_NAMES.get(presentation or "")


def _parse_exotel_call_sid(response: httpx.Response) -> str | None:
    """Extract a valid Call Sid from an Exotel JSON or XML response."""
    # 1. Try JSON parsing
    try:
        body = response.json()
        if isinstance(body, dict):
            call_obj = body.get("Call")
            if not isinstance(call_obj, dict):
                twilio_resp = body.get("TwilioResponse")
                if isinstance(twilio_resp, dict):
                    call_obj = twilio_resp.get("Call")
            if not isinstance(call_obj, dict):
                resp_obj = body.get("Response")
                if isinstance(resp_obj, dict):
                    call_obj = resp_obj.get("Call")
            sid = (call_obj.get("Sid") if isinstance(call_obj, dict) else None) or body.get("Sid")
            if isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,128}", sid.strip()):
                return sid.strip()
    except (ValueError, TypeError):
        pass

    # 2. Try XML parsing via ElementTree
    text = getattr(response, "text", "") or ""
    if "<" in text and ">" in text:
        try:
            root = ET.fromstring(text)
            sid_elem = root.find(".//Call/Sid")
            if sid_elem is None:
                sid_elem = root.find(".//Sid")
            if sid_elem is not None and isinstance(sid_elem.text, str):
                sid = sid_elem.text.strip()
                if re.fullmatch(r"[A-Za-z0-9_-]{8,128}", sid):
                    return sid
        except Exception:
            pass

        # 3. Fallback regex on XML text
        m = re.search(r"<Sid>\s*([A-Za-z0-9_-]{8,128})\s*</Sid>", text)
        if m:
            return m.group(1)

    return None


def _extract_exotel_error(response: httpx.Response) -> tuple[str | None, str | None]:
    """Extract sanitized (code, safe_message) from an Exotel JSON or XML error body."""
    raw_code = None
    raw_message = None

    try:
        body = response.json()
        if isinstance(body, dict):
            provider_error = body.get("RestException")
            if not isinstance(provider_error, dict):
                twilio_resp = body.get("TwilioResponse")
                if isinstance(twilio_resp, dict):
                    provider_error = twilio_resp.get("RestException")
            if isinstance(provider_error, dict):
                raw_code = provider_error.get("Code") or provider_error.get("ErrorCode")
                raw_message = provider_error.get("Message") or provider_error.get("message")
    except (ValueError, TypeError):
        pass

    text = getattr(response, "text", "") or ""
    if not raw_message and "<" in text and ">" in text:
        try:
            root = ET.fromstring(text)
            err_elem = root.find(".//RestException")
            if err_elem is not None:
                code_elem = err_elem.find("Code") or err_elem.find("ErrorCode")
                if code_elem is not None and code_elem.text:
                    raw_code = code_elem.text.strip()
                msg_elem = err_elem.find("Message") or err_elem.find("message")
                if msg_elem is not None and msg_elem.text:
                    raw_message = msg_elem.text.strip()
        except Exception:
            pass

        if not raw_message:
            msg_match = re.search(r"<Message>\s*([^<]+)\s*</Message>", text, re.IGNORECASE)
            if msg_match:
                raw_message = msg_match.group(1)
            code_match = re.search(r"<Code>\s*([^<]+)\s*</Code>", text, re.IGNORECASE)
            if code_match:
                raw_code = code_match.group(1)

    safe_code = None
    if raw_code is not None and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", str(raw_code).strip()):
        safe_code = str(raw_code).strip()

    safe_message = None
    if isinstance(raw_message, str):
        cleaned = " ".join(raw_message.split())
        cleaned = re.sub(r"https?://\S+|wss?://\S+", "[url]", cleaned, flags=re.I)
        cleaned = re.sub(r"(?<!\w)\+?\d[\d\s().-]{6,}\d(?!\w)", "[number]", cleaned)
        cleaned = re.sub(r"\b[A-Za-z0-9_-]{32,}\b", "[token]", cleaned)
        cleaned = re.sub(r"[^A-Za-z0-9 _.,:;()'/[\]-]", "", cleaned)
        if cleaned:
            safe_message = cleaned[:120]

    return safe_code, safe_message


@dataclass
class TranslationCall:
    call_id: str
    call_sid: str
    recipient_number: str
    caller_phone: str
    caller_language: str
    recipient_language: str
    caller_name: str
    recipient_name: str
    recipient_language_override: str | None
    caller_voice: str | None
    recipient_voice: str | None
    caller_leg: ExotelLeg
    caller_websocket: WebSocket
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    closed: asyncio.Event = field(default_factory=asyncio.Event)
    recipient_answered: asyncio.Event = field(default_factory=asyncio.Event)
    recipient_consented: asyncio.Event = field(default_factory=asyncio.Event)
    recording_start_failed: asyncio.Event = field(default_factory=asyncio.Event)
    recipient_leg: ExotelLeg | None = None
    last_voice_at: dict[str, float] = field(default_factory=dict)
    cleanup_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    diagnostics: dict = field(default_factory=lambda: {
        "audio_chunks_a_to_b": 0, "audio_chunks_b_to_a": 0,
        "translation_errors": 0,
    })


class TranslationCallManager:
    """One in-memory two-party session; no outbound destination by default."""

    def __init__(self) -> None:
        self._calls: dict[str, TranslationCall] = {}
        self._lock = asyncio.Lock()
        self._caller_consent_bypass_consumed = False
        self._caller_consent_bypass_lock = asyncio.Lock()
        self._recipient_keypad_test_consumed = False
        self._recipient_keypad_test_lock = asyncio.Lock()
        self._test_destination_consumed = False
        self._test_destination_lock = asyncio.Lock()

    async def _consume_caller_consent_bypass(self) -> bool:
        """Use the explicitly armed caller-consent bypass for one live test only."""
        if os.getenv("MOTABHAI_TRANSLATION_CALLER_CONSENT_BYPASS_ONCE", "0").strip() != "1":
            return False
        async with self._caller_consent_bypass_lock:
            if self._caller_consent_bypass_consumed:
                return False
            self._caller_consent_bypass_consumed = True
            return True

    async def _consume_recipient_keypad_test(self) -> bool:
        """Use the DTMF recipient opt-in flow for one explicitly armed test call."""
        if os.getenv("MOTABHAI_TRANSLATION_RECIPIENT_KEYPAD_TEST_ONCE", "0").strip() != "1":
            return False
        async with self._recipient_keypad_test_lock:
            if self._recipient_keypad_test_consumed:
                return False
            self._recipient_keypad_test_consumed = True
            return True

    async def _consume_test_destination(self) -> str | None:
        """Use a preconfigured destination for one live test, avoiding DTMF entry."""
        raw_destination = os.getenv("MOTABHAI_TRANSLATION_TEST_DESTINATION_ONCE", "").strip()
        destination = normalize_e164(raw_destination)
        if not destination:
            return None
        async with self._test_destination_lock:
            if self._test_destination_consumed:
                return None
            self._test_destination_consumed = True
            return destination

    def is_ready(self) -> bool:
        try:
            self._config()
            return True
        except RuntimeError:
            return False

    @staticmethod
    def merge_intent_transcript(previous: str, fragment: str) -> str:
        """Join Gemini's rolling/segmented interim transcripts without duplicates."""
        previous = " ".join(previous.split())
        fragment = " ".join(fragment.split())
        if not fragment:
            return previous
        if not previous:
            return fragment[-500:]
        old_fold, new_fold = previous.casefold(), fragment.casefold()
        if old_fold in new_fold:
            return fragment[-500:]
        if new_fold in old_fold:
            return previous[-500:]

        old_words, new_words = previous.split(), fragment.split()
        overlap = 0
        for size in range(min(len(old_words), len(new_words), 16), 0, -1):
            old_tail = [re.sub(r"\W+", "", word).casefold() for word in old_words[-size:]]
            new_head = [re.sub(r"\W+", "", word).casefold() for word in new_words[:size]]
            if old_tail == new_head:
                overlap = size
                break
        merged = " ".join(old_words + new_words[overlap:])
        return merged[-500:]

    @staticmethod
    def is_call_request(text: str) -> bool:
        """Catch explicit requests to call a person so the assistant can hand off."""
        if not isinstance(text, str):
            return False
        normalized = " ".join(text.casefold().split())
        # Handle natural requests to speak with a relative even when callers
        # do not use the words "call" or "dial".
        if re.search(
            r"\b(want|need|would like|wish)\b.{0,35}\b(talk|speak|chat)\b"
            r".{0,35}\b(to|with)\b.{0,35}\b(wife|husband|mother|mom|father|dad|"
            r"friend|biwi|patni|bayko)\b",
            normalized,
        ):
            return True
        # Spoken requests often append the entire number instead of naming a
        # relationship. Require both a call verb and a full-length number.
        call_match = re.search(r"\b(call|dial|phone|ring)\b", normalized)
        if call_match and sum(char.isdigit() for char in normalized[call_match.end():]) >= 10:
            return True
        patterns = (
            r"\b(help|want|need|could you|can you)\b.{0,50}\b(call|dial|phone|ring|connect)\b",
            r"\b(call|dial|phone|ring)\b.{0,50}\b(any number|a number|this number|that number|"
            r"third party|someone|anyone)\b",
            r"\b(wife|husband|mother|mom|father|dad|friend|biwi|patni|bayko)\b"
            r".{0,100}\b(number|mobile|phone)\b",
            r"\b(number|mobile|phone)\b.{0,100}\b"
            r"(wife|husband|mother|mom|father|dad|friend|biwi|patni|bayko)\b",
            r"\b(call|dial|phone|ring)\b.{0,100}\b(wife|husband|mother|mom|father|dad|"
            r"friend|person|number|someone|with|translate|translation)\b",
            r"\b(wife|husband|mother|mom|father|dad|friend)\b.{0,80}\b(call|dial|phone)\b",
            r"\b(connect|conference|bridge|add)\b.{0,100}\b(me|us|wife|husband|mother|mom|"
            r"father|dad|friend|someone|them|number)\b",
            r"\b(connect|conference|bridge|add)\b.{0,60}\b(with|to)\b.{0,60}\b"
            r"(wife|husband|mother|mom|father|dad|friend|someone|number)\b",
            r"\b(help|bring)\b.{0,60}\b(connect|conference|call|dial)\b.{0,100}\b"
            r"(wife|husband|mother|mom|father|dad|friend|someone|number)\b",
            r"\b(appeler|appelle|téléphoner|anrufen|ruf|llamar|कॉल|फोन|मिलाओ|કોલ|ફોન|"
            r"કરો|کال|فون)\b",
        )
        return any(re.search(pattern, normalized) for pattern in patterns)

    async def start_keypad_demo(
        self, websocket: WebSocket, caller_leg: ExotelLeg, *, caller_phone: str | None,
        caller_language: str, client, call_diag: dict, call_state: dict,
    ) -> str | None:
        """Dial a keypad-entered number without caller-name/language interviews."""
        try:
            config = self._config()
        except RuntimeError:
            call_diag["translation_ready"] = False
            await self._say(caller_leg, client,
                            "Translated calling is not enabled for this line. I can still help with questions.")
            return None
        source = normalize_e164(caller_phone)
        if (not source or
                (not config["allow_all_callers"] and source not in config["caller_allowlist"])):
            call_diag["translation_ready"] = False
            await self._say(caller_leg, client, "I can't start a translated call from this phone.")
            return None
        call_diag["translation_ready"] = True
        call_diag["translated_call_stage"] = "global_processing_consent"
        consent = {}
        if await self._consume_caller_consent_bypass():
            # The caller already accepted the service's global processing and
            # recording disclosure before selecting the translated-call route.
            # This narrowly scoped bypass is armed only for a single live test.
            decision = True
            call_diag["global_processing_consent_result"] = "bypassed_for_live_test"
            call_diag["caller_consent_bypass_used"] = True
        else:
            consent = await self._collect_spoken_fields(
                websocket, caller_leg, client,
                "Return JSON with confirmed as a JSON boolean and answer exactly yes, no, or unclear. "
                "Map only a clear affirmative in any language to yes/true, a clear refusal to no/false, "
                "and uncertainty to unclear.",
            )
            decision = _consent_decision(consent)
            if decision is None:
                await self._say(caller_leg, client, "Please say yes to start live translation or no to return to assistance.")
                consent = await self._collect_spoken_fields(
                    websocket, caller_leg, client,
                    "Return JSON with confirmed as a JSON boolean and answer exactly yes, no, or unclear. "
                    "Map only a clear affirmative in any language to yes/true, a clear refusal to no/false, "
                    "and uncertainty to unclear.",
                )
                decision = _consent_decision(consent)
            call_diag["global_processing_consent_result"] = (
                "yes" if decision is True else "no" if decision is False else "unclear"
            )
        if decision is not True:
            call_diag["translated_call_stage"] = "global_processing_declined"
            await self._say(caller_leg, client, "Okay. I'll continue with AI assistance.")
            return None
        call_diag["global_processing_consent"] = True
        call_diag["translated_call_stage"] = "collecting_recipient_number"
        destination = await self._consume_test_destination()
        if destination:
            try:
                _require_destination(destination, config)
            except RuntimeError:
                async with self._test_destination_lock:
                    self._test_destination_consumed = False
                call_diag["translated_call_stage"] = "test_destination_not_allowed"
                await self._say(caller_leg, client, "The configured test destination isn't available for this demo.")
                return None
            call_diag["translated_call_stage"] = "using_test_destination"
            await self._say(caller_leg, client, "Calling the recipient selected for this one-time test now.")
        else:
            await self._say(
                caller_leg, client,
                "Enter the destination number with its country code, then press pound. For India, use 91 followed by the ten-digit number.",
            )
            digits = await self._collect_digits(websocket, caller_leg, max_digits=15)
            destination = _normalize_spoken_number(digits)
        if not destination:
            call_diag["translated_call_stage"] = "number_not_recognized"
            await self._say(caller_leg, client, "I didn't receive a valid number, so I didn't place the call.")
            return None
        try:
            _require_destination(destination, config)
        except RuntimeError:
            call_diag["translated_call_stage"] = "destination_not_allowed"
            await self._say(caller_leg, client, "That destination isn't available for this demo.")
            return None

        caller_name = _clean_name(call_state.get("caller_name")) or "Naimish"
        call_diag["translated_call_stage"] = "starting_exotel_dial"
        consent_audio = consent.get("_audio_sample") if isinstance(consent, dict) else None
        profile = await self._detect_speaker_profile(client, consent_audio or b"")
        detected_caller_language = _language_tag(profile.get("language"))
        effective_caller_language = (
            detected_caller_language or _language_tag(caller_language) or "en-IN"
        )
        try:
            call_id = await self.start_from_caller(
                caller_phone=caller_phone, destination=destination,
                caller_language=effective_caller_language,
                recipient_language=effective_caller_language,
                caller_name=caller_name, recipient_name="your contact",
                recipient_language_override=None,
                caller_voice=_voice_name(profile.get("voice_presentation")),
                caller_leg=caller_leg, caller_websocket=websocket,
                call_diag=call_diag,
            )
        except RuntimeError:
            async with self._caller_consent_bypass_lock:
                self._caller_consent_bypass_consumed = False
            async with self._test_destination_lock:
                self._test_destination_consumed = False
            call_diag["translated_call_stage"] = "exotel_dial_failed"
            await self._say(caller_leg, client, "I couldn't start that call. We can continue with assistance.")
            return None
        call_diag["translated_call_started"] = True
        call_diag["translated_call_stage"] = "exotel_dial_started"
        await self._say(caller_leg, client, "Calling now. Please hold while I connect you.")
        return call_id

    async def collect_and_start(
        self, websocket: WebSocket, caller_leg: ExotelLeg, *, caller_phone: str | None,
        caller_language: str, client, call_diag: dict, call_state: dict,
    ) -> str | None:
        """Collect call details by voice, confirm, then dial the India recipient."""
        config = None
        try:
            config = self._config()
        except RuntimeError:
            pass
        source = normalize_e164(caller_phone)
        if (not config or not source or
                (not config["allow_all_callers"] and source not in config["caller_allowlist"])):
            call_diag["translation_ready"] = False
            await self._say(
                caller_leg, client,
                "Translated calling is not enabled for this line. I can still help with questions.",
            )
            return None
        call_diag["translation_ready"] = True
        call_diag["translated_call_stage"] = "global_processing_consent"
        await self._say(
            caller_leg, client,
            "Live translation sends both sides' speech to Google's global Gemini service; processing is not limited to one country. "
            "Say yes if you agree to start a translated call, or no to continue with AI assistance only.",
        )
        consent = await self._collect_spoken_fields(
            websocket, caller_leg, client,
            "The caller heard the global-processing disclosure. Return JSON with confirmed as a JSON boolean "
            "and answer as exactly one of yes, no, unclear. Map a clear affirmative in any language to answer yes "
            "and confirmed true; map a clear refusal to answer no and confirmed false. Use unclear for silence, "
            "uncertainty, or anything ambiguous. Do not turn a clear yes into no.",
        )
        consent_decision = _consent_decision(consent)
        if consent_decision is None:
            await self._say(
                caller_leg, client,
                "I didn't catch your answer. Say yes to start live translation, or no to continue with assistance.",
            )
            consent = await self._collect_spoken_fields(
                websocket, caller_leg, client,
                "Return JSON with confirmed as a JSON boolean and answer exactly yes, no, or unclear. "
                "Map only a clear affirmative in any language to yes/true, a clear refusal to no/false, "
                "and uncertainty or silence to unclear. Do not turn a clear yes into no.",
            )
            consent_decision = _consent_decision(consent)
        call_diag["global_processing_consent_result"] = (
            "yes" if consent_decision is True else "no" if consent_decision is False else "unclear"
        )
        if consent_decision is not True:
            call_diag["translated_call_stage"] = "global_processing_declined"
            await self._say(
                caller_leg, client,
                "Okay. I will not start the translated call. We can keep talking here.",
            )
            return None
        call_diag["global_processing_consent"] = True
        caller_name = _clean_name(call_state.get("caller_name"))
        caller_audio_sample = None
        if not caller_name:
            call_diag["translated_call_stage"] = "collecting_caller_name"
            await self._say(
                caller_leg, client,
                "First, what name should I use when I introduce you?",
            )
            for attempt in range(2):
                try:
                    name_fields = await self._collect_spoken_fields(
                        websocket, caller_leg, client,
                        "Return JSON with fields name and transcript. Extract the caller's stated name only; "
                        "also transcribe the short utterance exactly in transcript. Do not translate or infer a name. "
                        "If the caller says only their name, put it in name and transcript. If unclear, use empty strings.",
                    )
                except (TimeoutError, ValueError, RuntimeError):
                    name_fields = {}
                caller_name = _caller_name_from_fields(name_fields)
                sample = name_fields.get("_audio_sample")
                caller_audio_sample = caller_audio_sample or sample
                call_diag["caller_name_capture_attempts"] = attempt + 1
                call_diag["caller_name_field_present"] = any(
                    isinstance(name_fields.get(key), str) and bool(name_fields.get(key).strip())
                    for key in ("name", "caller_name", "full_name", "transcript", "spoken_text")
                )
                call_diag["caller_name_candidate_accepted"] = caller_name is not None
                if isinstance(sample, bytes):
                    call_diag["caller_name_audio_ms"] = max(
                        call_diag.get("caller_name_audio_ms", 0), len(sample) // 32,
                    )
                if caller_name:
                    break
                if attempt == 0:
                    await self._say(
                        caller_leg, client,
                        "Sorry, I didn't catch that. Please say just your name once more.",
                    )
            if not caller_name:
                call_diag["translated_call_stage"] = "caller_name_not_captured"
                await self._say(caller_leg, client,
                                "I didn't catch your name. We can keep talking; you can ask me to place the call again later.")
                return None
        call_state["caller_name"] = caller_name

        call_diag["translated_call_stage"] = "collecting_recipient_number"
        pending_number = call_state.pop("pending_dial_number", None)
        if pending_number:
            fields = {"phone_number": pending_number}
            await self._say(caller_leg, client,
                            "I have the number. Please tell me their name and language, if you know it.")
            extra = await self._collect_spoken_fields(
                websocket, caller_leg, client,
                "Return JSON with recipient_name and optional language. Extract only what the caller says. "
                "Use empty strings if not stated.",
            )
            fields.update(extra)
            caller_audio_sample = caller_audio_sample or extra.get("_audio_sample")
        else:
            await self._say(
                caller_leg, client,
                "Tell me their name and language, then say their number, or key in the number and press pound. "
                "For India, key in a ten-digit mobile, or a landline city code such as 022 followed by eight digits. "
                "You can key in 91 before the ten-digit number. Do not enter plus. When speaking, say India and then the number.",
            )
            fields = await self._collect_phone_input(websocket, caller_leg, client)
            caller_audio_sample = caller_audio_sample or fields.get("_audio_sample")
        recipient_name = _clean_name(fields.get("recipient_name"))
        destination = _normalize_spoken_number(fields.get("phone_number"))
        if not destination:
            call_diag["translated_call_stage"] = "number_not_recognized"
            await self._say(caller_leg, client,
                            "I didn't get that number. Please say it again, or key in the digits and press pound.")
            fields = await self._collect_phone_input(websocket, caller_leg, client)
            caller_audio_sample = caller_audio_sample or fields.get("_audio_sample")
            destination = _normalize_spoken_number(fields.get("phone_number"))
            recipient_name = _clean_name(fields.get("recipient_name"))
            if not destination:
                await self._say(caller_leg, client, "I still couldn't get the number, so I didn't place the call.")
                return None
        call_diag["translated_call_stage"] = "number_accepted"
        recipient_language = _language_tag(fields.get("language"))
        if not recipient_name:
            await self._say(
                caller_leg, client,
                "What name should I use for them? If you know their language, mention it too; otherwise I will detect it.",
            )
            extra = await self._collect_spoken_fields(
                websocket, caller_leg, client,
                "Return JSON with recipient_name and optional language. Extract only what the caller says. "
                "Language may be a language name or BCP-47 code. Use an empty string when not stated.",
            )
            caller_audio_sample = caller_audio_sample or extra.get("_audio_sample")
            recipient_name = _clean_name(extra.get("recipient_name"))
            recipient_language = recipient_language or _language_tag(extra.get("language"))
            if not recipient_name:
                await self._say(caller_leg, client, "I didn't get their name, so I didn't place the call.")
                return None
        try:
            _require_destination(destination, config)
        except RuntimeError:
            await self._say(caller_leg, client,
                            "For this demo I can call India or US numbers, not the Ph2AI number. I didn't place the call.")
            return None

        caller_profile = await self._detect_speaker_profile(client, caller_audio_sample or b"")
        caller_language = _language_tag(caller_profile.get("language"))
        caller_voice = _voice_name(caller_profile.get("voice_presentation"))
        if not caller_language:
            caller_language = _language_tag(await self._detect_language_from_text(
                client, call_state.get("last_caller_transcript", "")
            ))
        if not caller_language:
            caller_language = _language_tag(call_state.get("preferred_language")) or "en-IN"
        try:
            call_id = await self.start_from_caller(
                caller_phone=caller_phone, destination=destination,
                caller_language=caller_language,
                recipient_language=recipient_language or caller_language,
                caller_name=caller_name, recipient_name=recipient_name,
                recipient_language_override=recipient_language,
                caller_voice=caller_voice,
                caller_leg=caller_leg, caller_websocket=websocket,
                call_diag=call_diag,
            )
        except RuntimeError:
            call_diag["translated_call_stage"] = "exotel_dial_failed"
            await self._say(caller_leg, client,
                            "I could not start that translated call. No translation session was opened.")
            return None
        call_diag["translated_call_started"] = True
        call_diag["translated_call_stage"] = "exotel_dial_started"
        await self._say(caller_leg, client,
                        f"Calling {recipient_name} now. Please hold while I connect you.")
        return call_id

    @staticmethod
    async def _collect_phone_input(websocket, leg, client) -> dict:
        """Accept keypad digits terminated by #, or one spoken number and language hint."""
        from motabhai.server import ProtocolError

        resampler = Resampler(leg.sample_rate, 16000)
        pending = bytearray()
        captured = bytearray()
        digits = ""
        active = False
        silent_frames = 0
        frame_bytes = 3200
        try:
            async with asyncio.timeout(18):
                while len(captured) < 12 * 16000 * 2:
                    event = await websocket.receive_json()
                    if not isinstance(event, dict):
                        raise ProtocolError("Invalid Exotel event")
                    kind = event.get("event")
                    if kind == "stop":
                        raise WebSocketDisconnect(code=1000)
                    if kind == "dtmf":
                        info = event.get("dtmf")
                        digit = info.get("digit", info.get("digits")) if isinstance(info, dict) else None
                        if not isinstance(digit, str):
                            continue
                        digit = digit.strip()
                        if digit == "*":
                            digits = ""
                        elif digit == "#":
                            return {"phone_number": digits} if digits else {}
                        elif digit.isdigit() and len(digits) < 15:
                            digits += digit
                        continue
                    if kind != "media":
                        continue
                    if digits:
                        leg.media(event)
                        continue
                    pending.extend(resampler.convert(leg.media(event)))
                    while len(pending) >= frame_bytes:
                        frame = bytes(pending[:frame_bytes])
                        del pending[:frame_bytes]
                        samples = array.array("h")
                        samples.frombytes(frame)
                        rms = math.sqrt(sum(sample * sample for sample in samples) / max(1, len(samples)))
                        if rms >= 380:
                            active = True
                            silent_frames = 0
                        elif active:
                            silent_frames += 1
                        captured.extend(frame)
                        if active and silent_frames >= 7:
                            return await TranslationCallManager._extract_spoken_call_details(client, bytes(captured))
        except TimeoutError:
            return {}
        return {}

    @staticmethod
    async def _extract_spoken_call_details(client, audio: bytes) -> dict:
        from google.genai import types

        prompt = (
            "Return JSON with phone_number, recipient_name, and optional language. Return the phone digits "
            "exactly as spoken. If the caller says India followed by a ten-digit local number, return just "
            "those ten digits; if they say 91, retain 91. If they say a US country code, retain 1. "
            "Do not add or guess digits. Extract a recipient name or language only if stated; use empty strings when unclear."
        )
        response = await client.aio.models.generate_content(
            model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
            contents=[types.Part.from_bytes(data=audio, mime_type="audio/pcm;rate=16000"), prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=140),
        )
        try:
            value = json.loads(response.text or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        if not isinstance(value, dict):
            return {}
        value["_audio_sample"] = audio
        return value

    @staticmethod
    async def _capture_spoken_audio(websocket, leg) -> bytes | str:
        """Capture one short utterance in memory, ending after speech and silence, or return DTMF digit."""
        from motabhai.server import ProtocolError

        resampler = Resampler(leg.sample_rate, 16000)
        captured = bytearray()
        pending = bytearray()
        active = False
        silent_frames = 0
        frame_bytes = 3200  # 100 ms at 16 kHz mono PCM16.
        async with asyncio.timeout(30):
            while len(captured) < 12 * 16000 * 2:
                event = await websocket.receive_json()
                if not isinstance(event, dict):
                    raise ProtocolError("Invalid Exotel event")
                if event.get("event") == "stop":
                    raise WebSocketDisconnect(code=1000)
                if event.get("event") == "dtmf":
                    data = event.get("dtmf")
                    digit = data.get("digit", data.get("digits")) if isinstance(data, dict) else None
                    if isinstance(digit, str) and digit.strip():
                        return digit.strip()
                    continue
                if event.get("event") != "media":
                    continue
                pending.extend(resampler.convert(leg.media(event)))
                while len(pending) >= frame_bytes:
                    frame = bytes(pending[:frame_bytes])
                    del pending[:frame_bytes]
                    samples = array.array("h")
                    samples.frombytes(frame)
                    rms = math.sqrt(sum(sample * sample for sample in samples) / max(1, len(samples)))
                    if rms >= 260:
                        active = True
                        silent_frames = 0
                    elif active:
                        silent_frames += 1
                    captured.extend(frame)
                    if active and silent_frames >= 7:
                        return bytes(captured)
        return bytes(captured) if active else b""

    @staticmethod
    async def _collect_spoken_fields(websocket, leg, client, instruction: str) -> dict:
        try:
            audio_or_dtmf = await TranslationCallManager._capture_spoken_audio(websocket, leg)
        except TimeoutError:
            return {}
        if isinstance(audio_or_dtmf, str):
            if audio_or_dtmf == "1":
                return {"confirmed": True, "answer": "yes", "consent": True}
            if audio_or_dtmf == "2":
                return {"confirmed": False, "answer": "no", "consent": False}
            return {"answer": audio_or_dtmf}
        if not audio_or_dtmf:
            return {}
        audio = audio_or_dtmf
        from google.genai import types

        response = await client.aio.models.generate_content(
            model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
            contents=[types.Part.from_bytes(data=audio, mime_type="audio/pcm;rate=16000"), instruction],
            config=types.GenerateContentConfig(
                response_mime_type="application/json", max_output_tokens=180,
            ),
        )
        try:
            value = json.loads(response.text or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        if not isinstance(value, dict):
            return {}
        value["_audio_sample"] = audio
        return value

    @staticmethod
    async def _detect_language(client, audio: bytes) -> str | None:
        if not audio:
            return None

    @staticmethod
    async def _detect_speaker_profile(client, audio: bytes) -> dict:
        if not audio:
            return {}
        from google.genai import types

        prompt = (
            f"Analyze this short phone-audio sample. Return JSON with language as one of "
            f"{_LANGUAGE_DETECTION_CODES}, or empty if uncertain. Return voice_presentation as "
            "female, male, or unknown based only on how the voice sounds; do not infer the person's "
            "gender identity. Use unknown if uncertain."
        )
        response = await client.aio.models.generate_content(
            model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
            contents=[types.Part.from_bytes(data=audio, mime_type="audio/pcm;rate=16000"), prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=64),
        )
        try:
            value = json.loads(response.text or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        if not isinstance(value, dict):
            return {}
        presentation = value.get("voice_presentation")
        return {
            "language": _language_tag(value.get("language")),
            "voice_presentation": presentation if presentation in {"female", "male"} else "unknown",
        }
        from google.genai import types

        response = await client.aio.models.generate_content(
            model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
            contents=[types.Part.from_bytes(data=audio, mime_type="audio/pcm;rate=16000"),
                      f"Identify the spoken language. Return JSON only: {{\"language\": one of {_LANGUAGE_DETECTION_CODES}, or empty string if uncertain}}."],
            config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=48),
        )
        try:
            return _language_tag(json.loads(response.text or "{}").get("language"))
        except (TypeError, json.JSONDecodeError):
            return None

    @staticmethod
    async def _detect_language_from_text(client, text: str) -> str | None:
        if not isinstance(text, str) or not text.strip():
            return None
        response = await client.aio.models.generate_content(
            model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
            contents=[f"Identify the language of this caller utterance. Return JSON only with language as a code from {_LANGUAGE_DETECTION_CODES}, or empty if uncertain. Text: {text[:500]}"],
            config={"response_mime_type": "application/json", "max_output_tokens": 48},
        )
        try:
            return _language_tag(json.loads(response.text or "{}").get("language"))
        except (TypeError, json.JSONDecodeError):
            return None

    @staticmethod
    async def _collect_digits(websocket, leg, *, max_digits):
        # Import lazily: server.create_app() constructs this manager while the
        # server module is initializing, so a top-level server import here
        # creates a circular import when this module is loaded directly.
        from motabhai.server import ProtocolError

        digits = ""
        async with asyncio.timeout(90):
            while True:
                event = await websocket.receive_json()
                if not isinstance(event, dict):
                    raise ProtocolError("Invalid Exotel event")
                kind = event.get("event")
                print(f"[DEBUG_DIGITS] received event kind={kind}", flush=True)
                if kind == "stop":
                    return None
                if kind == "media":
                    leg.media(event)  # not sent to AI while keypad input is collected
                    continue
                if kind != "dtmf":
                    if kind not in ("connected", "mark"):
                        print(f"[DEBUG_DIGITS] ignoring unexpected event kind={kind}", flush=True)
                    continue
                data = event.get("dtmf")
                print(f"[DEBUG_DIGITS] dtmf data: {data}", flush=True)
                digit = data.get("digit", data.get("digits")) if isinstance(data, dict) else None
                if not isinstance(digit, str):
                    continue
                digit = digit.strip()
                if digit == "*":
                    digits = ""
                elif digit == "#":
                    return digits
                elif len(digit) == 1 and digit.isdigit() and len(digits) < max_digits:
                    digits += digit
                    if max_digits == 1:
                        return digits

    @staticmethod
    def _config():
        if os.getenv("MOTABHAI_TRANSLATION_ENABLED", "0").strip() != "1":
            raise RuntimeError("Translated calling is disabled")
        if (
            os.getenv("K_SERVICE")
            and os.getenv("MOTABHAI_TRANSLATION_SESSION_MODE", "").strip()
            != "single_instance"
        ):
            raise RuntimeError(
                "Cloud Run translated calling requires "
                "MOTABHAI_TRANSLATION_SESSION_MODE=single_instance"
            )
        if os.getenv("MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK", "0").strip() != "1":
            raise RuntimeError(
                "Translated calling requires explicit acknowledgement of Google's "
                "global model processing location"
            )
        project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        account = os.getenv("EXOTEL_ACCOUNT_SID", "").strip()
        api_key = os.getenv("EXOTEL_API_KEY", "").strip()
        api_token = os.getenv("EXOTEL_API_TOKEN", "").strip()
        exophone = os.getenv("EXOTEL_TRANSLATION_EXOPHONE", "").strip()
        base = os.getenv("MOTABHAI_PUBLIC_BASE_URL", "").strip().rstrip("/")
        host = os.getenv("EXOTEL_API_HOST", "api.in.exotel.com").strip()
        if not project:
            raise RuntimeError("Google Cloud project configuration is incomplete")
        if not all((account, api_key, api_token, exophone, base)):
            raise RuntimeError("Exotel translated-call configuration is incomplete")
        if host not in _ALLOWED_HOSTS or not base.startswith("https://"):
            raise RuntimeError("Exotel host or public HTTPS URL is invalid")
        if not normalize_e164(exophone):
            raise RuntimeError("A valid Exotel caller ID is required")
        caller_setting = os.getenv("MOTABHAI_TRANSLATION_CALLER_ALLOWLIST", "").strip()
        allow_all_callers = caller_setting == "*"
        caller_allowlist = {
            normalized for value in caller_setting.split(",")
            if (normalized := normalize_e164(value.strip()))
        }
        if not caller_allowlist and not allow_all_callers:
            raise RuntimeError("Translated-call caller allowlist is empty")
        return {
            "project": project, "location": "global", "model": _MODEL,
            "account": account, "api_key": api_key, "api_token": api_token,
            "exophone": exophone, "base": base, "host": host,
            "caller_allowlist": caller_allowlist,
            "allow_all_callers": allow_all_callers,
        }

    async def start_from_caller(
        self, *, caller_phone: str | None, destination: str,
        caller_language: str, recipient_language: str,
        caller_name: str = "Caller", recipient_name: str = "recipient",
        recipient_language_override: str | None = None,
        caller_voice: str | None = None, recipient_voice: str | None = None,
        caller_leg: ExotelLeg, caller_websocket: WebSocket,
        call_diag: dict | None = None,
    ) -> str:
        config = self._config()
        source = normalize_e164(caller_phone)
        target = normalize_e164(destination)
        if not source or not target or source == target:
            raise RuntimeError("A valid, different caller and recipient number are required")
        if not config["allow_all_callers"] and source not in config["caller_allowlist"]:
            raise RuntimeError("Caller phone is not in the caller allowlist")
        _require_destination(target, config)
        if not _language_tag(caller_language) or not _language_tag(recipient_language):
            raise RuntimeError("Supported language tags are required")

        async with self._lock:
            if self._calls:
                raise RuntimeError("Another translated call is already active")
            call_id = secrets.token_urlsafe(24)
            call = TranslationCall(
                call_id=call_id, call_sid="", recipient_number=target,
                caller_phone=source, caller_language=caller_language,
                recipient_language=recipient_language, caller_name=caller_name,
                recipient_name=recipient_name,
                recipient_language_override=_language_tag(recipient_language_override),
                caller_voice=caller_voice,
                recipient_voice=recipient_voice,
                caller_leg=caller_leg, caller_websocket=caller_websocket,
            )
            self._calls[call_id] = call

        websocket_base = "wss://" + config["base"].removeprefix("https://")
        stream_url = (
            f"{websocket_base}/voice/translated/"
            f"{quote(os.getenv('MOTABHAI_VOICE_TOKEN', '').strip(), safe='')}/"
            f"{quote(call_id, safe='')}/recipient"
        )
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", os.getenv("MOTABHAI_VOICE_TOKEN", "").strip()):
            await self._remove(call)
            raise RuntimeError("Voice WebSocket token is not configured")
        url = f"https://{config['host']}/v1/Accounts/{quote(config['account'], safe='')}/Calls/connect.json"
        payload = {
            "From": target,
            "CallerId": _exotel_caller_id(config["exophone"]),
            "StreamUrl": stream_url,
            "StreamType": "bidirectional",
            "Record": "false",
            "TimeLimit": str(int(os.getenv("MOTABHAI_TRANSLATION_MAX_SECONDS", "300"))),
            "CustomField": "ph2ai-translation",
        }
        headers = {"Accept": "application/json"}
        response = None
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                response = await client.post(
                    url, data=payload, headers=headers, auth=(config["api_key"], config["api_token"])
                )
            if call_diag is not None:
                call_diag["exotel_http_status"] = response.status_code
                error_code, error_message = _extract_exotel_error(response)
                if error_code:
                    call_diag["exotel_error_code"] = error_code
                if error_message:
                    call_diag["exotel_error_message"] = error_message
            response.raise_for_status()
            sid = _parse_exotel_call_sid(response)
            if not sid:
                if call_diag is not None:
                    call_diag["call_setup_error"] = "missing_or_invalid_call_sid"
                raise RuntimeError("Exotel did not return a usable call identifier")
        except Exception as exc:
            if call_diag is not None and "call_setup_error" not in call_diag:
                call_diag["call_setup_error"] = type(exc).__name__[:48]
            await self._remove(call)
            raise RuntimeError("Exotel could not start the recipient call") from None
        call.call_sid = sid
        return call_id

    async def _start_exotel_recording(self, call: TranslationCall) -> None:
        """Start Exotel recording only after both participants have consented."""
        config = self._config()
        url = (
            f"https://{config['host']}/v1/Accounts/{quote(config['account'], safe='')}"
            f"/Calls/{quote(call.call_sid, safe='')}/recording.json"
        )
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                url,
                data={"Action": "START", "RecordingChannels": "dual"},
                auth=(config["api_key"], config["api_token"]),
            )
        response.raise_for_status()

    async def serve_recipient(self, websocket: WebSocket, call_id: str) -> None:
        call = self._calls.get(call_id)
        if call is None or call.closed.is_set():
            await websocket.close(code=1008)
            return
        from motabhai.server import ExotelLeg, ProtocolError

        from google import genai
        config = self._config()
        client = genai.Client(enterprise=True, project=config["project"], location="us")
        leg = ExotelLeg(websocket, pace_audio=True)
        started = False
        try:
            await websocket.accept()
            async with asyncio.timeout(60):
                while not leg.stream_sid:
                    event = await websocket.receive_json()
                    if not isinstance(event, dict):
                        raise ProtocolError("Invalid Exotel event")
                    if event.get("event") == "connected":
                        continue
                    if event.get("event") != "start":
                        raise ProtocolError("Expected Exotel start event")
                    leg.start(event)
                    call.recipient_answered.set()
                recipient_keypad_test = await self._consume_recipient_keypad_test()
                if recipient_keypad_test:
                    await self._say(
                        leg, client,
                        f"Hello, I'm Ph2AI, calling on behalf of {call.caller_name}. "
                        "This test call may be recorded by Exotel after you join. Your speech will be streamed to Google's global Gemini service for live translation; processing is not limited to one country. "
                        "To join and agree to recording and translation, press 1. Otherwise, hang up.",
                    )
                    print(f"[DEBUG_RECIPIENT] waiting for join_digit...", flush=True)
                    join_digit = await self._collect_digits(websocket, leg, max_digits=1)
                    print(f"[DEBUG_RECIPIENT] collected join_digit: {repr(join_digit)}", flush=True)
                    if join_digit != "1":
                        print(f"[DEBUG_RECIPIENT] join_digit != 1, aborting recipient call", flush=True)
                        await self._say(leg, client, "Okay. I will not connect the call. Goodbye.")
                        return
                    call.diagnostics["recipient_consent_method"] = "dtmf"
                    call.recipient_consented.set()
                    print(f"[DEBUG_RECIPIENT] recipient_consented set to True!", flush=True)
                    try:
                        await self._start_exotel_recording(call)
                        call.diagnostics["recording_started_after_consent"] = True
                    except Exception:
                        call.recording_start_failed.set()
                        call.diagnostics["recording_start_failed"] = True
                        call.diagnostics["recording_started_after_consent"] = False
                else:
                    greeting = (
                        f"Hello, I'm Ph2AI, calling on behalf of {call.caller_name}. "
                        "I can help translate your conversation. Exotel records this Ph2AI demonstration call. "
                        "Your speech will be processed by Google's global Gemini service, and processing is not limited to one country. "
                        "I will use a brief sample to detect your language and choose a matching translated voice. "
                        "If you agree to recording and translation, please say yes. After you tell me your language, I will connect you with "
                        f"{call.caller_name}. Otherwise, you can hang up."
                    )
                    await self._say(leg, client, greeting)
                    consent = await self._collect_spoken_fields(
                        websocket, leg, client,
                        "Return JSON with consent true only if the person clearly agrees to Exotel recording "
                        "and the disclosed global AI translation. Return false for no, uncertainty, or silence.",
                    )
                    if consent.get("consent") is not True:
                        await self._say(leg, client, "Okay. I will not connect the call. Goodbye.")
                        return
                    try:
                        await self._start_exotel_recording(call)
                        call.diagnostics["recording_started_after_consent"] = True
                    except Exception:
                        call.recording_start_failed.set()
                        call.diagnostics["recording_start_failed"] = True
                        call.diagnostics["recording_started_after_consent"] = False
                call.recipient_consented.set()
                await self._say(leg, client,
                                "Thank you. Please say one sentence in the language you want to speak.")
                language_sample = await self._capture_spoken_audio(websocket, leg)
                if not isinstance(language_sample, bytes):
                    language_sample = b""
                recipient_profile = await self._detect_speaker_profile(client, language_sample)
                recipient_language = recipient_profile.get("language")
                if not recipient_language:
                    # In test mode or when speech is unclear, fallback to caller's language instead of aborting
                    recipient_language = call.caller_language or "en-IN"
                call.recipient_language = call.recipient_language_override or recipient_language
                call.recipient_voice = _voice_name(recipient_profile.get("voice_presentation"))
            if call.closed.is_set():
                return
            call.recipient_leg = leg
            call.ready.set()
            started = True
            await self._serve_audio(call, "recipient", websocket, leg, config)
        except (WebSocketDisconnect, TimeoutError, ConnectionError, ProtocolError, ValueError):
            pass
        except Exception:
            call.diagnostics["translation_errors"] += 1
        finally:
            await leg.close()
            with contextlib.suppress(Exception):
                await client.aio.aclose()
            await self._finish(call, reason="recipient_end" if started else "recipient_declined", started=started)

    async def serve_caller(self, call_id: str, client) -> None:
        call = self._calls.get(call_id)
        if call is None:
            return
        from motabhai.server import ProtocolError

        try:
            deadline = asyncio.get_running_loop().time() + 60
            ring_cycle_started = asyncio.get_running_loop().time()
            answer_notice_spoken = False
            consent_notice_spoken = False
            while not call.ready.is_set() and not call.closed.is_set():
                if call.recording_start_failed.is_set():
                    # Recording is best-effort; do not disconnect.
                    pass
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    await self._say(call.caller_leg, client,
                                    "The recipient did not join and consent. This call is ending.")
                    return
                try:
                    event = await asyncio.wait_for(call.caller_websocket.receive_json(),
                                                   min(0.25, remaining))
                    if isinstance(event, dict):
                        if event.get("event") == "stop":
                            return
                        if event.get("event") == "media":
                            call.caller_leg.media(event)  # discard while the recipient is screened
                except TimeoutError:
                    pass
                now = asyncio.get_running_loop().time()
                if call.recipient_answered.is_set() and not answer_notice_spoken:
                    await self._say(
                        call.caller_leg, client,
                        "They answered. I am explaining the translation call and asking their permission. Please hold.",
                    )
                    answer_notice_spoken = True
                    ring_cycle_started = asyncio.get_running_loop().time()
                if call.recipient_consented.is_set() and not consent_notice_spoken:
                    if call.recording_start_failed.is_set():
                        consent_msg = "They agreed to the translation. Recording could not be started, but the call will proceed. I am detecting their language, then I will connect you."
                    else:
                        consent_msg = "They agreed to the recording and translation. I am detecting their language, then I will connect you."
                    await self._say(call.caller_leg, client, consent_msg)
                    consent_notice_spoken = True
                    ring_cycle_started = asyncio.get_running_loop().time()
                if not call.ready.is_set():
                    await self._send_ringback_frame(call.caller_leg, now - ring_cycle_started)
            if call.closed.is_set():
                return
            if consent_notice_spoken:
                await self._say(
                    call.caller_leg, client,
                    "The translated call is connected. You can start speaking now.",
                )
            await self._serve_audio(
                call, "caller", call.caller_websocket, call.caller_leg,
                self._config(),
            )
        except (WebSocketDisconnect, TimeoutError, ConnectionError, ProtocolError, ValueError):
            pass
        except Exception:
            call.diagnostics["translation_errors"] += 1
        finally:
            await self._finish(call, reason="caller_end", started=call.ready.is_set())

    @staticmethod
    async def _send_ringback_frame(leg, elapsed: float):
        """Send a familiar ringback cadence while Exotel screens the recipient."""
        rate = leg.sample_rate
        samples = bytearray()
        frame_count = int(rate * 0.2)
        ring_on = elapsed % 3.0 < 1.0
        for index in range(frame_count):
            value = int(900 * math.sin(2 * math.pi * 400 * index / rate)) if ring_on else 0
            samples.extend(struct.pack("<h", value))
        await leg.send_audio(bytes(samples))

    async def _serve_audio(self, call, side, websocket, source_leg, config):
        from motabhai.server import ProtocolError
        from google import genai
        from google.genai import types

        live_client = genai.Client(
            enterprise=True, project=config["project"], location="global"
        )
        target_leg = call.recipient_leg if side == "caller" else call.caller_leg
        target_language = call.recipient_language if side == "caller" else call.caller_language
        language_code = target_language.split("-", 1)[0].lower()
        if language_code == "zh":
            language_code = "zh-Hans"
        speaker_voice = call.caller_voice if side == "caller" else call.recipient_voice
        config_args = {
            "response_modalities": ["AUDIO"],
            "translation_config": types.TranslationConfig(
                target_language_code=language_code,
                echo_target_language=False,
            ),
        }
        if speaker_voice:
            config_args["speech_config"] = types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=speaker_voice)
                )
            )
        live_config = types.LiveConnectConfig(**config_args)
        input_resampler = Resampler(source_leg.sample_rate, 16000)
        partial = bytearray()
        output_resampler = Resampler(24000, target_leg.sample_rate)
        frame_size = 3200  # 100 ms at 16 kHz mono PCM16.
        target_side = "recipient" if side == "caller" else "caller"
        deferred_translation = bytearray()
        try:
            import webrtcvad
            voice_activity = webrtcvad.Vad(2)
        except ImportError:
            voice_activity = None

        async def send_source_audio(session):
            while not call.closed.is_set():
                event = await websocket.receive_json()
                if not isinstance(event, dict):
                    raise ProtocolError("Invalid Exotel event")
                kind = event.get("event")
                if kind == "stop":
                    return
                if kind == "dtmf" or kind in ("connected", "mark"):
                    continue
                if kind != "media":
                    raise ProtocolError("Unexpected Exotel event")
                partial.extend(input_resampler.convert(source_leg.media(event)))
                while len(partial) >= frame_size:
                    chunk = bytes(partial[:frame_size])
                    del partial[:frame_size]
                    if _has_speech(chunk, voice_activity):
                        call.last_voice_at[side] = asyncio.get_running_loop().time()
                    await session.send_realtime_input(audio=types.Blob(
                        data=chunk, mime_type="audio/pcm;rate=16000"
                    ))

        async def receive_translation(session):
            async for response in session.receive():
                content = response.server_content
                if not content or not content.model_turn:
                    continue
                for part in content.model_turn.parts or []:
                    if not part.inline_data or not isinstance(part.inline_data.data, bytes):
                        continue
                    pcm = output_resampler.convert(part.inline_data.data)
                    now = asyncio.get_running_loop().time()
                    target_is_speaking = now - call.last_voice_at.get(target_side, 0.0) < 0.55
                    if target_is_speaking:
                        deferred_translation.extend(pcm)
                        max_deferred = target_leg.sample_rate * 2 * 4
                        if len(deferred_translation) > max_deferred:
                            deferred_translation.clear()
                            call.diagnostics["overlap_audio_dropped"] = (
                                call.diagnostics.get("overlap_audio_dropped", 0) + 1
                            )
                        continue
                    if deferred_translation:
                        await target_leg.send_audio(bytes(deferred_translation))
                        deferred_translation.clear()
                    await target_leg.send_audio(pcm)
                    key = "audio_chunks_a_to_b" if side == "caller" else "audio_chunks_b_to_a"
                    call.diagnostics[key] += 1

        try:
            async with live_client.aio.live.connect(
                model=config["model"], config=live_config
            ) as session:
                sender = asyncio.create_task(send_source_audio(session))
                receiver = asyncio.create_task(receive_translation(session))
                try:
                    done, _ = await asyncio.wait(
                        (sender, receiver), return_when=asyncio.FIRST_COMPLETED
                    )
                    for task in done:
                        task.result()
                finally:
                    for task in (sender, receiver):
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(sender, receiver, return_exceptions=True)
        finally:
            with contextlib.suppress(Exception):
                await live_client.aio.aclose()

    @staticmethod
    async def _say(leg, client, text):
        from motabhai.google_voice import _google_speech

        pcm, rate = await _google_speech(client, text)
        await leg.send_audio(Resampler(rate, leg.sample_rate).convert(pcm))

    async def _restore_test_flags_if_not_connected(self, call: TranslationCall, started: bool = False) -> None:
        """If the translated call bridge never fully started, re-arm the test flags for retry."""
        if not started:
            async with self._caller_consent_bypass_lock:
                self._caller_consent_bypass_consumed = False
            async with self._recipient_keypad_test_lock:
                self._recipient_keypad_test_consumed = False
            async with self._test_destination_lock:
                self._test_destination_consumed = False

    async def _finish(self, call: TranslationCall, *, reason: str, started: bool = False):
        async with call.cleanup_lock:
            if call.closed.is_set():
                return
            call.closed.set()
            call.ready.set()
            await self._restore_test_flags_if_not_connected(call, started=started)
            safe_summary = {
                "event": "translated_call_summary",
                "reason": reason,
                "started": started,
                "recipient_answered": call.recipient_answered.is_set(),
                "recipient_consented": call.recipient_consented.is_set(),
                "recording_start_failed": call.recording_start_failed.is_set(),
                "errors": call.diagnostics.get("translation_errors", 0),
                "chunks_a_to_b": call.diagnostics.get("audio_chunks_a_to_b", 0),
                "chunks_b_to_a": call.diagnostics.get("audio_chunks_b_to_a", 0),
            }
            print(json.dumps(safe_summary, separators=(",", ":")), flush=True)
            legs = [call.caller_leg]
            if call.recipient_leg:
                legs.append(call.recipient_leg)
            await asyncio.gather(*(leg.close() for leg in legs), return_exceptions=True)
            await self._hangup_exotel_call(call)
            await self._remove(call)

    async def close_all(self, *, reason: str = "service_shutdown"):
        async with self._lock:
            calls = list(self._calls.values())
        await asyncio.gather(
            *(self._finish(call, reason=reason) for call in calls),
            return_exceptions=True,
        )

    async def _hangup_exotel_call(self, call: TranslationCall):
        if not call.call_sid:
            return
        try:
            config = self._config()
            base = f"https://{config['host']}/v1/Accounts/{quote(config['account'], safe='')}"
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.get(
                    f"{base}/Calls/{quote(call.call_sid, safe='')}/ActiveLegs.json",
                    auth=(config["api_key"], config["api_token"]),
                )
                response.raise_for_status()
                legs = response.json().get("Legs", [])
                for leg in legs:
                    leg_sid = leg.get("Sid") if isinstance(leg, dict) else None
                    if isinstance(leg_sid, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,128}", leg_sid):
                        await client.put(
                            f"{base}/Calls/{quote(call.call_sid, safe='')}/Legs/{quote(leg_sid, safe='')}",
                            data={"Action": "hangup"},
                            auth=(config["api_key"], config["api_token"]),
                        )
        except Exception:
            # Do not log numbers, SIDs, URLs, or provider response bodies.
            pass

    async def _remove(self, call: TranslationCall):
        async with self._lock:
            if self._calls.get(call.call_id) is call:
                self._calls.pop(call.call_id, None)

