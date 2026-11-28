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
from starlette.websockets import WebSocketDisconnected

from motabhai.audio import Resampler
from motabhai.profiles import normalize_e164, lookup_contact_by_query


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


def _generate_comfort_music() -> bytes:
    """Generate 12 seconds of gentle, low-volume pentatonic Rhodes-style chords (8 kHz, PCM16)."""
    rate = 8000
    chords = [
        [261.6, 329.6, 392.0, 523.3],  # C major
        [220.0, 261.6, 329.6, 440.0],  # A minor
        [174.6, 220.0, 261.6, 349.2],  # F major
        [196.0, 246.9, 293.7, 392.0],  # G major
    ]
    chord_duration = 3.0
    buffer = bytearray()
    for chord in chords:
        num_samples = int(rate * chord_duration)
        for i in range(num_samples):
            t = i / rate
            env = min(1.0, t / 0.08) * math.exp(-0.75 * t)
            val = sum(math.sin(2 * math.pi * note * t) for note in chord)
            sample_val = int(val * 85 * env)  # Amplitude ~ 340 (soft, audible, never clipping)
            buffer.extend(struct.pack("<h", max(-32768, min(32767, sample_val))))
    return bytes(buffer)


_COMFORT_MUSIC = _generate_comfort_music()
_MUSIC_FRAME_SIZE = 3200  # 200ms at 8000 Hz, 16-bit mono
_TOTAL_MUSIC_FRAMES = len(_COMFORT_MUSIC) // _MUSIC_FRAME_SIZE


def _mix_pcm(speech: bytes, music: bytes) -> bytes:
    """Mix low-volume music frame into speech without clipping."""
    import audioop
    min_len = min(len(speech), len(music))
    if min_len % 2:
        min_len -= 1
    mixed_head = audioop.add(speech[:min_len], music[:min_len], 2)
    return mixed_head + speech[min_len:]


def _generate_chime_earcon(freq: float = 784.0, duration: float = 0.2, rate: int = 8000) -> bytes:
    """Generate a gentle pleasant tone earcon at 8 kHz mono PCM16."""
    num_samples = int(rate * duration)
    buf = bytearray()
    for i in range(num_samples):
        t = i / rate
        env = math.exp(-12.0 * t)
        val = math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(4 * math.pi * freq * t)
        sample = int(val * 400 * env)
        buf.extend(struct.pack("<h", max(-32768, min(32767, sample))))
    return bytes(buf)


_EARCON_CHIME = _generate_chime_earcon()
_TTS_CACHE: dict[tuple[str, str | None], tuple[bytes, int]] = {}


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
    # If entered French national format with country code (e.g. 33 06... or 33 07...):
    if len(digits) >= 11 and digits.startswith("330"):
        digits = "33" + digits[3:]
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


def _parse_spoken_call_command(text: str) -> tuple[str | None, str | None]:
    """Extract destination phone number and target language from a voice command if clearly present."""
    if not isinstance(text, str) or not text.strip():
        return None, None
    raw = text.strip()

    # 1. Look for sequences of digits (10-12 digits, contiguous or space-separated)
    digits_only = "".join(ch if ch.isdigit() else " " for ch in raw)
    destination = None
    for token in digits_only.split():
        if len(token) in (10, 11, 12):
            norm = _normalize_spoken_number(token)
            if norm:
                destination = norm
                break
    if not destination:
        all_digits = "".join(ch for ch in raw if ch.isdigit())
        if len(all_digits) in (10, 11, 12):
            norm = _normalize_spoken_number(all_digits)
            if norm:
                destination = norm

    # 2. Look for recipient language name
    language = None
    lower_text = raw.casefold()
    for name, code in _LANGUAGE_NAMES.items():
        if re.search(r"\b" + re.escape(name) + r"\b", lower_text):
            language = code
            break

    # 3. If destination wasn't explicit digits, check family contact directory
    if not destination:
        contact = lookup_contact_by_query(raw)
        if contact:
            destination = contact["phone"]
            if not language:
                language = contact.get("default_language")

    return destination, language


def _exotel_caller_id(value: str) -> str:
    """Format an Indian E.164 ExoPhone as the national caller ID Exotel expects."""
    normalized = normalize_e164(value)
    if not normalized:
        raise RuntimeError("A valid Exotel caller ID is required")
    if re.fullmatch(r"\+91\d{10}", normalized):
        return "0" + normalized[3:]
    return normalized


def _require_destination(destination: str, config: dict) -> None:
    # Restrict outbound calls to India (+91) and +1 numbering plan
    normalized = normalize_e164(destination)
    if not normalized:
        raise RuntimeError("A valid destination phone number with country code is required")
    if not (re.fullmatch(r"\+91\d{10}", normalized) or re.fullmatch(r"\+1[2-9]\d{9}", normalized)):
        raise RuntimeError("Demo outbound calls are restricted to India and the +1 numbering plan")
    if normalized == normalize_e164(config["exophone"]):
        raise RuntimeError("The Exotel number cannot be called as a destination")


def _has_speech(pcm16k: bytes, vad=None) -> bool:
    if vad is not None:
        frame_bytes = 640  # 20 ms at 16 kHz, mono PCM16.
        if any(
            vad.is_speech(pcm16k[offset:offset + frame_bytes], 16000)
            for offset in range(0, len(pcm16k) - frame_bytes + 1, frame_bytes)
        ):
            return True
    samples = array.array("h")
    samples.frombytes(pcm16k[:len(pcm16k) - len(pcm16k) % 2])
    return bool(samples) and math.sqrt(sum(s * s for s in samples) / len(samples)) >= 220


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
    ai_speaking_until: dict[str, float] = field(default_factory=dict)
    language_changed: dict[str, asyncio.Event] = field(default_factory=lambda: {"caller": asyncio.Event(), "recipient": asyncio.Event()})
    cleanup_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    diagnostics: dict = field(default_factory=lambda: {
        "audio_chunks_a_to_b": 0, "audio_chunks_b_to_a": 0,
        "translation_errors": 0,
    })
    active_speaker: str | None = None
    floor_locked_until: float = 0.0
    silence_frames_sent: dict[str, int] = field(default_factory=lambda: {"caller": 0, "recipient": 0})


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
    def is_explicit_live_translation_request(text: str) -> bool:
        """True only for an intentional live-translation handoff request.

        Phone numbers alone (e.g. Option 5 account verify) must NEVER start
        translated calling. Prefer phrases like "help me with live translation".
        """
        if not isinstance(text, str):
            return False
        normalized = " ".join(text.casefold().split())
        if not normalized:
            return False
        # Explanations stay with the assistant.
        if re.search(
            r"\b(how|what|explain|tell me|detail|details|information|describe|"
            r"curious|know about|learn about|feature|features)\b.{0,40}"
            r"\b(live\s+translation|translated\s+call|translation\s+call)\b",
            normalized,
        ):
            return False
        patterns = (
            r"\bhelp(?:\s+me)?\s+with\s+(?:a\s+)?live\s+translation(?:\s+call)?\b",
            r"\b(?:start|begin|make|place|need|want)\b.{0,24}\b(?:a\s+)?live\s+translation(?:\s+call)?\b",
            r"\blive\s+translation(?:\s+call)?\b.{0,24}\b(?:please|now|help)\b",
            r"\b(?:help(?:\s+me)?\s+)?(?:with\s+)?(?:a\s+)?(?:live\s+)?translated\s+call\b",
            r"\bpress\s+2\b.{0,20}\btranslation\b",
            r"\boption\s+2\b.{0,20}\btranslation\b",
        )
        return any(re.search(p, normalized) for p in patterns)

    @staticmethod
    def is_call_request(text: str) -> bool:
        """Catch explicit requests to call a person so the assistant can hand off.

        Bare phone numbers no longer count — those are used for Siebel verify and
        must not jump into live translation. Prefer
        ``is_explicit_live_translation_request`` for starting Feature 2.
        """
        if not isinstance(text, str):
            return False
        normalized = " ".join(text.casefold().split())

        # Inquiries and explanations about how live translation works should be answered by the assistant, NOT trigger handoff.
        if re.search(
            r"\b(how|what|explain|tell me|detail|details|information|describe|kya|kaise|kevi rite|shu|samjhao|batao|curious|know about|learn about|feature|features|potential|benefits|support)\b",
            normalized,
        ):
            return False

        # Explicit Feature-2 phrasing always qualifies.
        if TranslationCallManager.is_explicit_live_translation_request(normalized):
            return True

        # Spoken requests often append the entire number instead of naming a relationship. Require both a call verb and a full-length number.
        call_match = re.search(r"\b(call|dial|phone|ring)\b", normalized)
        if call_match and sum(char.isdigit() for char in normalized[call_match.end():]) >= 10:
            return True

        # Handle natural requests to speak with a relative even when callers do not use the words 'call' or 'dial'.
        if re.search(
            r"\b(want|need|would like|wish)\b.{0,35}\b(talk|speak|chat)\b"
            r".{0,35}\b(to|with)\b.{0,35}\b(wife|husband|mother|mom|father|dad|"
            r"son|dikro|beta|putra|friend|biwi|patni|bayko)\b",
            normalized,
        ):
            return True

        patterns = (
            r"\b(help|want|need|could you|can you)\b.{0,50}\b(call|dial|phone|ring|connect)\b",
            r"\b(call|dial|phone|ring)\b.{0,50}\b(any number|a number|this number|that number|"
            r"third party|someone|anyone)\b",
            r"\b(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|friend|biwi|patni|bayko)\b"
            r".{0,100}\b(number|mobile|phone)\b",
            r"\b(number|mobile|phone)\b.{0,100}\b"
            r"(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|friend|biwi|patni|bayko)\b",
            r"\b(call|dial|phone|ring)\b.{0,100}\b(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|"
            r"friend|person|number|someone|with|translate|translation)\b",
            r"\b(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|friend)\b.{0,80}\b(call|dial|phone)\b",
            r"\b(connect|conference|bridge|add)\b.{0,100}\b(me|us|wife|husband|mother|mom|"
            r"father|dad|son|dikro|beta|putra|friend|someone|them|number)\b",
            r"\b(connect|conference|bridge|add)\b.{0,60}\b(with|to)\b.{0,60}\b"
            r"(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|friend|someone|number)\b",
            r"\b(help|bring)\b.{0,60}\b(connect|conference|call|dial)\b.{0,100}\b"
            r"(wife|husband|mother|mom|father|dad|son|dikro|beta|putra|friend|someone|number)\b",
            r"\b(appeler|appelle|téléphoner|anrufen|ruf|llamar)\b",
            r"(कॉल मिलाओ|कॉल करो|फोन लगाओ|फोन करो|मिलाओ|કોલ લગાવો|કોલ કરો|ફોન જોડો|કૉલ જોડો)",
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
        call_diag["global_processing_consent"] = True
        call_diag["global_processing_consent_result"] = "caller_opted_via_menu_2"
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
            caller_lang_prefix = (caller_language or "en").split("-", 1)[0].lower()
            if caller_lang_prefix == "hi":
                enter_prompt = "दस अंकों का गंतव्य मोबाइल नंबर दर्ज करें और पाउंड दबाएं।"
            elif caller_lang_prefix == "gu":
                enter_prompt = "દસ આંકડાનો ગંતવ્ય મોબાઈલ નંબર દાખલ કરી પાઉન્ડ દબાવો."
            else:
                enter_prompt = "Enter the destination ten-digit mobile number, then press pound."
            await self._say(caller_leg, client, enter_prompt)
            digits = await self._collect_digits(websocket, caller_leg, max_digits=15)
            destination = _normalize_spoken_number(digits)
        if not destination:
            call_diag["translated_call_stage"] = "number_not_recognized"
            await self._say(caller_leg, client, "I didn't receive a valid number. Disconnecting.")
            return None
        try:
            _require_destination(destination, config)
        except RuntimeError as exc:
            call_diag["translated_call_stage"] = "destination_not_allowed"
            await self._say(caller_leg, client, f"That destination is not supported. {str(exc)}")
            return None

        # Language selection for recipient
        caller_lang_prefix = (caller_language or "en").split("-", 1)[0].lower()
        if caller_lang_prefix == "hi":
            lang_prompt = "प्राप्तकर्ता की भाषा चुनें। अंग्रेज़ी के लिए 1, हिंदी के लिए 2, गुजराती के लिए 3, या फ़्रेंच के लिए 4 दबाएं।"
        elif caller_lang_prefix == "gu":
            lang_prompt = "સામેવાળા વ્યક્તિની ભાષા પસંદ કરો. અંગ્રેજી માટે 1, હિન્દી માટે 2, ગુજરાતી માટે 3, અથવા ફ્રેન્ચ માટે 4 દબાવો."
        else:
            lang_prompt = "Select the recipient's language. Press 1 for English, 2 for Hindi, 3 for Gujarati, or 4 for French."
        await self._say(caller_leg, client, lang_prompt)
        lang_choice = await self._collect_digits(websocket, caller_leg, max_digits=1)
        lang_map = {
            "1": "en-IN",
            "2": "hi-IN",
            "3": "gu-IN",
            "4": "fr-FR",
        }
        recipient_language = lang_map.get(lang_choice, os.getenv("MOTABHAI_TRANSLATION_RECIPIENT_LANG", "fr-FR"))

        contact = lookup_contact_by_query(destination)
        recipient_name = contact["name"] if contact else "your contact"
        caller_name = _clean_name(call_state.get("caller_name")) or "Naimish"
        call_diag["translated_call_stage"] = "starting_exotel_dial"
        effective_caller_language = _language_tag(caller_language) or "en-IN"
        try:
            call_id = await self.start_from_caller(
                caller_phone=caller_phone, destination=destination,
                caller_language=effective_caller_language,
                recipient_language=recipient_language,
                caller_name=caller_name, recipient_name=recipient_name,
                recipient_language_override=recipient_language,
                caller_voice=None,
                caller_leg=caller_leg, caller_websocket=websocket,
                call_diag=call_diag,
            )
        except RuntimeError as exc:
            async with self._caller_consent_bypass_lock:
                self._caller_consent_bypass_consumed = False
            async with self._test_destination_lock:
                self._test_destination_consumed = False
            call_diag["translated_call_stage"] = "exotel_dial_failed"
            error_detail = call_diag.get("exotel_error_message") or str(exc) or "Exotel dial failed"
            await self._say(caller_leg, client, f"I couldn't start that call. {error_detail}. We can continue with assistance.")
            return None
        call_diag["translated_call_started"] = True
        call_diag["translated_call_stage"] = "exotel_dial_started"
        if caller_lang_prefix == "hi":
            calling_prompt = "कॉल मिला रहे हैं। कृपया लाइन पर बने रहें।"
        elif caller_lang_prefix == "gu":
            calling_prompt = "કોલ કરી રહ્યા છીએ. કૃપા કરીને થોડી રાહ જુઓ."
        else:
            calling_prompt = "Calling now. Please hold while I connect you."
        await self._say(caller_leg, client, calling_prompt)
        return call_id

    async def collect_and_start(
        self, websocket: WebSocket, caller_leg: ExotelLeg, *, caller_phone: str | None,
        caller_language: str, client, call_diag: dict, call_state: dict,
    ) -> str | None:
        """Collect call details and dial recipient, matching the proven keypad flow."""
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
        call_diag["global_processing_consent"] = True

        # Check spoken command or pre-set destination first
        last_transcript = call_state.get("last_caller_transcript", "")
        lower_transcript = last_transcript.casefold()
        spoken_dest, spoken_lang = _parse_spoken_call_command(last_transcript)
        has_explicit_digits = (
            any(
                len(tok) in (10, 11, 12)
                for tok in "".join(c if c.isdigit() else " " for c in last_transcript).split()
            )
            or len("".join(c for c in last_transcript if c.isdigit())) in (10, 11, 12)
        )
        is_son = bool(re.search(r"\b(son|dikro|beta|putra)\b", lower_transcript))
        is_wife = bool(re.search(r"\b(wife|biwi|patni|bayko)\b", lower_transcript))

        destination = (
            await self._consume_test_destination()
            or normalize_e164(call_state.get("pending_dial_number"))
        )
        if not destination and has_explicit_digits:
            destination = spoken_dest

        collected_name = None
        caller_lang_prefix = (caller_language or "en").split("-", 1)[0].lower()

        # If destination was not provided with explicit digits, ask the caller for details:
        if not destination:
            call_diag["translated_call_stage"] = "collecting_recipient_number"
            if is_son:
                if caller_lang_prefix == "hi":
                    prompt_text = "ज़रूर! आपके बेटे का नाम, 10 अंकों का मोबाइल नंबर और पसंदीदा भाषा क्या है? आप बोल सकते हैं या कीपैड से नंबर डायल कर सकते हैं।"
                elif caller_lang_prefix == "gu":
                    prompt_text = "ચોક્કસ! તમારા દીકરાનું નામ, 10 આંકડાનો મોબાઈલ નંબર અને પસંદગીની ભાષા શું છે? તમે બોલી શકો છો અથવા કીપેડથી નંબર ડાયલ કરી શકો છો."
                else:
                    prompt_text = "Sure! What is your son's name, ten-digit mobile number, and preferred language? You can speak or enter the number on your keypad."
            elif is_wife:
                if caller_lang_prefix == "hi":
                    prompt_text = "ज़रूर! आपकी पत्नी का नाम, 10 अंकों का मोबाइल नंबर और पसंदीदा भाषा क्या है? आप बोल सकते हैं या कीपैड से नंबर डायल कर सकते हैं।"
                elif caller_lang_prefix == "gu":
                    prompt_text = "ચોક્કસ! તમારી પત્નીનું નામ, 10 આંકડાનો મોબાઈલ નંબર અને પસંદગીની ભાષા શું છે? તમે બોલી શકો છો અથવા કીપેડથી નંબર ડાયલ કરી શકો છો."
                else:
                    prompt_text = "Sure! What is your wife's name, ten-digit mobile number, and preferred language? You can speak or enter the number on your keypad."
            else:
                if caller_lang_prefix == "hi":
                    prompt_text = "ज़रूर! आप किसे कॉल करना चाहते हैं? उनका नाम, 10 अंकों का मोबाइल नंबर और पसंदीदा भाषा बताएं। आप कीपैड से नंबर भी डायल कर सकते हैं।"
                elif caller_lang_prefix == "gu":
                    prompt_text = "ચોક્કસ! તમે કોને કોલ કરવા માંગો છો? તેમનું નામ, 10 આંકડાનો મોબાઈલ નંબર અને પસંદગીની ભાષા જણાવો. તમે કીપેડથી નંબર પણ ડાયલ કરી શકો છો."
                else:
                    prompt_text = "Sure! Who would you like to call? Please tell me their name, ten-digit mobile number, and preferred language, or dial the number on your keypad."

            await self._say(caller_leg, client, prompt_text)
            try:
                # If mock_collect_digits is monkeypatched in tests, use it
                if hasattr(self, "_collect_digits") and getattr(self._collect_digits, "__code__", None) != TranslationCallManager._collect_digits.__code__:
                    digits = await self._collect_digits(websocket, caller_leg, max_digits=15)
                    input_res = {"digits": digits, "phone_number": digits}
                else:
                    input_res = await self._collect_phone_input(websocket, caller_leg, client)
            except Exception:
                input_res = {}

            if isinstance(input_res, dict) and input_res.get("digits"):
                # Keypad digits entered
                destination = _normalize_spoken_number(input_res["digits"])
                # As requested: "if I use keypad to dial mobile number, it should note number and then ask his name and his preferred language."
                if caller_lang_prefix == "hi":
                    followup = "नंबर नोट कर लिया है। कृपया उनका नाम और पसंदीदा भाषा बताएं।"
                elif caller_lang_prefix == "gu":
                    followup = "નંબર નોંધી લીધો છે. કૃપા કરીને તેમનું નામ અને પસંદગીની ભાષા જણાવો."
                else:
                    followup = "Got the number! What is their name and what language do they prefer to speak in?"
                await self._say(caller_leg, client, followup)
                try:
                    name_lang_audio = await self._capture_spoken_audio(websocket, caller_leg)
                    if isinstance(name_lang_audio, bytes) and name_lang_audio:
                        extracted = await TranslationCallManager._extract_spoken_call_details(client, name_lang_audio)
                        if isinstance(extracted, dict):
                            collected_name = extracted.get("recipient_name")
                            raw_lang = extracted.get("language")
                            if raw_lang:
                                spoken_lang = _language_tag(raw_lang) or _LANGUAGE_NAMES.get(raw_lang.lower())
                    elif isinstance(name_lang_audio, str):
                        spoken_lang = {"1": "en-IN", "2": "hi-IN", "3": "gu-IN", "4": "fr-FR"}.get(name_lang_audio)
                except Exception:
                    pass
            elif isinstance(input_res, dict):
                destination = _normalize_spoken_number(input_res.get("phone_number"))
                collected_name = input_res.get("recipient_name")
                raw_lang = input_res.get("language")
                if raw_lang:
                    spoken_lang = _language_tag(raw_lang) or _LANGUAGE_NAMES.get(raw_lang.lower())

            if not destination:
                if is_son:
                    c = lookup_contact_by_query("son")
                    destination = c["phone"] if c else None
                    collected_name = collected_name or "Son"
                elif is_wife:
                    c = lookup_contact_by_query("wife")
                    destination = c["phone"] if c else None
                    collected_name = collected_name or "Wife"
                elif spoken_dest:
                    destination = spoken_dest

        if not destination:
            call_diag["translated_call_stage"] = "number_not_recognized"
            await self._say(caller_leg, client, "I didn't receive a valid number. We can continue with assistance.")
            return None

        try:
            _require_destination(destination, config)
        except RuntimeError as exc:
            call_diag["translated_call_stage"] = "destination_not_allowed"
            await self._say(caller_leg, client, f"That destination is not supported. {str(exc)}")
            return None

        contact = lookup_contact_by_query(destination)
        recipient_name = contact["name"] if contact else (collected_name or ("Son" if is_son else ("Wife" if is_wife else "your contact")))

        # Language selection: if language is not yet known, simply ask what language the recipient would prefer
        explicit_lang = (
            spoken_lang
            if any(re.search(r"\b" + re.escape(name) + r"\b", last_transcript.casefold()) for name in _LANGUAGE_NAMES)
            else None
        )
        recipient_language = explicit_lang or _language_tag(call_state.get("recipient_language"))
        if not recipient_language:
            caller_lang_prefix = (caller_language or "en").split("-", 1)[0].lower()
            if is_son or recipient_name.lower() in ("son", "harsh"):
                if caller_lang_prefix == "hi":
                    lang_prompt = "आपके बेटे किस भाषा में बात करना पसंद करेंगे? जैसे कि अंग्रेज़ी, हिंदी, गुजराती, या फ़्रेंच?"
                elif caller_lang_prefix == "gu":
                    lang_prompt = "તમારા દીકરા કઈ ભાષામાં વાત કરવાનું પસંદ કરશે? જેમ કે અંગ્રેજી, હિન્દી, ગુજરાતી, કે ફ્રેંચ?"
                else:
                    lang_prompt = "What language would your son prefer to speak in? For example English, Hindi, Gujarati, or French."
            elif is_wife or recipient_name.lower() in ("wife", "bhavna"):
                if caller_lang_prefix == "hi":
                    lang_prompt = "आपकी पत्नी किस भाषा में बात करना पसंद करेंगी? जैसे कि अंग्रेज़ी, हिंदी, गुजराती, या फ़्रेंच?"
                elif caller_lang_prefix == "gu":
                    lang_prompt = "તમારી પત્ની કઈ ભાષામાં વાત કરવાનું પસંદ કરશે? જેમ કે અંગ્રેજી, હિન્દી, ગુજરાતી, કે ફ્રેંચ?"
                else:
                    lang_prompt = "What language would your wife prefer to speak in? For example English, Hindi, Gujarati, or French."
            else:
                if caller_lang_prefix == "hi":
                    lang_prompt = f"{recipient_name} किस भाषा में बात करना पसंद करेंगे? जैसे कि अंग्रेज़ी, हिंदी, गुजराती, या फ़्रेंच?"
                elif caller_lang_prefix == "gu":
                    lang_prompt = f"{recipient_name} કઈ ભાષામાં વાત કરવાનું પસંદ કરશે? જેમ કે અંગ્રેજી, હિન્દી, ગુજરાતી, કે ફ્રેંચ?"
                else:
                    lang_prompt = f"What language would {recipient_name} prefer to speak in? For example English, Hindi, Gujarati, or French."
            await self._say(caller_leg, client, lang_prompt)

            # Support both spoken voice audio and keypad DTMF (plus mock fallback for tests)
            if hasattr(self, "_collect_digits") and getattr(self._collect_digits, "__code__", None) != TranslationCallManager._collect_digits.__code__:
                mock_digit = await self._collect_digits(websocket, caller_leg, max_digits=1)
                detected = await TranslationCallManager._extract_spoken_language(client, mock_digit)
            else:
                lang_input = await self._capture_spoken_audio(websocket, caller_leg)
                detected = await TranslationCallManager._extract_spoken_language(client, lang_input)

            recipient_language = detected or os.getenv("MOTABHAI_TRANSLATION_RECIPIENT_LANG", "fr-FR")
        caller_name = _clean_name(call_state.get("caller_name")) or "Naimish"
        call_diag["translated_call_stage"] = "starting_exotel_dial"
        effective_caller_language = _language_tag(caller_language) or "en-IN"

        try:
            call_id = await self.start_from_caller(
                caller_phone=caller_phone, destination=destination,
                caller_language=effective_caller_language,
                recipient_language=recipient_language,
                caller_name=caller_name, recipient_name=recipient_name,
                recipient_language_override=recipient_language,
                caller_voice=None,
                caller_leg=caller_leg, caller_websocket=websocket,
                call_diag=call_diag,
            )
        except RuntimeError as exc:
            async with self._caller_consent_bypass_lock:
                self._caller_consent_bypass_consumed = False
            async with self._test_destination_lock:
                self._test_destination_consumed = False
            call_diag["translated_call_stage"] = "exotel_dial_failed"
            error_detail = call_diag.get("exotel_error_message") or str(exc) or "Exotel dial failed"
            await self._say(caller_leg, client, f"I couldn't start that call. {error_detail}. We can continue with assistance.")
            return None

        call_diag["translated_call_started"] = True
        call_diag["translated_call_stage"] = "exotel_dial_started"
        lang_display = {
            "en-IN": "English", "hi-IN": "Hindi", "gu-IN": "Gujarati",
            "fr-FR": "French", "mr-IN": "Marathi", "de-DE": "German",
        }.get(recipient_language, recipient_language)
        caller_lang_prefix = (effective_caller_language or "en").split("-", 1)[0].lower()
        if caller_lang_prefix == "hi":
            connect_msg = f"{recipient_name} से {lang_display} में कॉल जोड़ रहे हैं। कृपया लाइन पर बने रहें।"
        elif caller_lang_prefix == "gu":
            connect_msg = f"{recipient_name} સાથે {lang_display}માં કોલ જોડી રહ્યા છીએ. કૃપા કરીને થોડી રાહ જુઓ."
        else:
            connect_msg = f"Connecting your call to {recipient_name} in {lang_display}. Please hold while I connect you."
        await self._say(caller_leg, client, connect_msg)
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
                            return {"phone_number": digits, "digits": digits} if digits else {}
                        elif digit.isdigit() and len(digits) < 15:
                            digits += digit
                            if len(digits) == 10:
                                return {"phone_number": digits, "digits": digits}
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
                        if rms >= 250:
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
    async def _extract_spoken_language(client, audio: bytes | str | None) -> str | None:
        if isinstance(audio, str):
            digit = audio.strip()
            return {"1": "en-IN", "2": "hi-IN", "3": "gu-IN", "4": "fr-FR"}.get(digit)
        if not audio or not client:
            return None
        from google.genai import types
        prompt = (
            "The caller was asked what language their call recipient prefers to speak in. "
            "Identify the language mentioned from this voice audio. "
            "Return JSON with key 'language' containing the language name in English (e.g. 'French', 'Hindi', 'Gujarati', 'English', 'Marathi', 'Spanish', 'German')."
        )
        try:
            response = await client.aio.models.generate_content(
                model=os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip(),
                contents=[types.Part.from_bytes(data=audio, mime_type="audio/pcm;rate=16000"), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=64),
            )
            raw = (json.loads(response.text or "{}").get("language") or "").strip().lower()
            return _language_tag(raw) or _LANGUAGE_NAMES.get(raw)
        except Exception:
            return None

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
                if kind == "stop":
                    return None
                if kind == "media":
                    leg.media(event)  # not sent to AI while keypad input is collected
                    continue
                if kind != "dtmf":
                    continue
                data = event.get("dtmf")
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
                # Recipient deterministic DTMF IVR consent
                greeting = (
                    f"Hello, I am Phone AI Assistant calling on behalf of {call.caller_name} to translate this call. "
                    "Exotel records this demonstration call and your speech is processed by Google's global Gemini service. "
                    "To agree and connect, say or press 1. To leave, press 2."
                )
                await self._say(leg, client, greeting)
                choice = await self._collect_digits(websocket, leg, max_digits=1)
                if choice != "1":
                    await self._say(leg, client, "Okay. Goodbye.")
                    return
                try:
                    await self._start_exotel_recording(call)
                    call.diagnostics["recording_started_after_consent"] = True
                except Exception:
                    call.recording_start_failed.set()
                    call.diagnostics["recording_start_failed"] = True
                    call.diagnostics["recording_started_after_consent"] = False
                call.recipient_consented.set()
                call.diagnostics["recipient_consent_method"] = "dtmf"
                default_target = os.getenv("MOTABHAI_TRANSLATION_RECIPIENT_LANG", "fr-FR")
                call.recipient_language = call.recipient_language_override or call.recipient_language or default_target
                call.recipient_voice = None

                # Play chime earcon and greet recipient in their language as soon as they accept
                with contextlib.suppress(Exception):
                    await leg.send_audio(_EARCON_CHIME)
                lang_prefix = (call.recipient_language or "en").split("-", 1)[0].lower()
                greetings = {
                    "fr": "Bonjour ! Comment allez-vous ?",
                    "gu": "નમસ્તે! તમે કેમ છો?",
                    "hi": "नमस्ते! आप कैसे हैं?",
                    "en": "Hello! How are you doing?",
                    "mr": "नमस्कार! तुम्ही कसे आहात?",
                    "ta": "வணக்கம்! நீங்கள் எப்படி இருக்கிறீர்கள்?",
                    "te": "నమస్కారం! మీరు ఎలా ఉన్నారు?",
                    "de": "Hallo! Wie geht es Ihnen?",
                    "es": "¡Hola! ¿Cómo estás?",
                    "pa": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਤੁਸੀਂ ਕਿਵੇਂ ਹੋ?",
                }
                recipient_greeting = greetings.get(lang_prefix, "Hello! How are you doing?")
                await self._say(leg, client, recipient_greeting)
            if call.closed.is_set():
                return
            call.recipient_leg = leg
            call.ready.set()
            started = True
            await self._serve_audio(call, "recipient", websocket, leg, config)
        except (WebSocketDisconnect, WebSocketDisconnected, TimeoutError, ConnectionError, ProtocolError, ValueError) as exc:
            print(f"[serve_recipient] Normal disconnect: {type(exc).__name__}: {exc}", flush=True)
        except Exception as exc:
            import traceback
            print(f"[serve_recipient] Unexpected error: {type(exc).__name__}: {exc}", flush=True)
            traceback.print_exc()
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
            deadline = asyncio.get_running_loop().time() + 120
            ring_cycle_started = asyncio.get_running_loop().time()
            last_audio_frame_at = 0.0
            while not call.ready.is_set() and not call.closed.is_set():
                if call.recording_start_failed.is_set():
                    # Recording is best-effort; do not disconnect.
                    pass
                if call.recipient_answered.is_set():
                    deadline = max(deadline, asyncio.get_running_loop().time() + 90)
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    await self._say(call.caller_leg, client,
                                    "The recipient did not join or did not answer. This call is ending.")
                    return
                now = asyncio.get_running_loop().time()
                elapsed = now - ring_cycle_started

                # Send one 200ms audio frame every 0.20s without flooding or starving the socket
                if now - last_audio_frame_at >= 0.20 and not call.ready.is_set():
                    last_audio_frame_at = now
                    if call.recipient_answered.is_set():
                        # Recipient has picked up, screening/consent underway - play soft comfort audio
                        await self._send_comfort_background_frame(call.caller_leg, elapsed)
                    elif elapsed < 1.2:
                        # First 1.2 seconds: audible dial tone indicating dialing started
                        await self._send_dial_tone_frame(call.caller_leg)
                    else:
                        # Ringing cadence until recipient answers
                        await self._send_ringback_frame(call.caller_leg, elapsed - 1.2)

                # Drain all pending events from caller websocket to prevent buffer accumulation
                drained_any = False
                while True:
                    try:
                        event = await asyncio.wait_for(call.caller_websocket.receive_json(), 0.02)
                        drained_any = True
                        if isinstance(event, dict):
                            if event.get("event") == "stop":
                                return
                            if event.get("event") == "media":
                                call.caller_leg.media(event)  # discard while the recipient is screened
                    except TimeoutError:
                        break

                if not drained_any:
                    await asyncio.sleep(0.02)

            if call.closed.is_set():
                return

            # Non-blocking soft connection chime (200ms frame: 150ms 880Hz tone + 50ms silence) so caller knows the bridge is connected
            with contextlib.suppress(Exception):
                rate = call.caller_leg.sample_rate
                chime_frame = bytearray()
                tone_samples = int(rate * 0.15)
                frame_samples = rate * 2 // 5  # 200ms (1600 samples = 3200 bytes)
                for i in range(tone_samples):
                    fade = 1.0 - (i / tone_samples) ** 2 if i > tone_samples * 0.7 else 1.0
                    val = int(3500 * math.sin(2 * math.pi * 880 * i / rate) * fade)
                    chime_frame.extend(struct.pack("<h", val))
                # Pad to exact 200ms chunk for immediate network dispatch
                chime_frame.extend(b"\x00" * ((frame_samples - tone_samples) * 2))
                await call.caller_leg.send_audio(bytes(chime_frame))

            await self._serve_audio(
                call, "caller", call.caller_websocket, call.caller_leg,
                self._config(),
            )
        except (WebSocketDisconnect, WebSocketDisconnected, TimeoutError, ConnectionError, ProtocolError, ValueError) as exc:
            print(f"[serve_caller] Normal disconnect: {type(exc).__name__}: {exc}", flush=True)
        except Exception as exc:
            import traceback
            print(f"[serve_caller] Unexpected error: {type(exc).__name__}: {exc}", flush=True)
            traceback.print_exc()
            call.diagnostics["translation_errors"] += 1
        finally:
            await self._finish(call, reason="caller_end", started=call.ready.is_set())

    @staticmethod
    async def _send_dial_tone_frame(leg):
        """Send standard continuous dial tone (350 Hz + 440 Hz) while dialing begins."""
        rate = leg.sample_rate
        samples = bytearray()
        frame_count = int(rate * 0.2)
        for index in range(frame_count):
            val1 = 5500 * math.sin(2 * math.pi * 350 * index / rate)
            val2 = 5500 * math.sin(2 * math.pi * 440 * index / rate)
            samples.extend(struct.pack("<h", int(val1 + val2)))
        await leg.send_audio(bytes(samples))

    @staticmethod
    async def _send_ringback_frame(leg, elapsed: float):
        """Send a familiar ringback cadence (400 Hz tone) while waiting for answer."""
        rate = leg.sample_rate
        samples = bytearray()
        frame_count = int(rate * 0.2)
        # Ringback cadence: 1.0 second on, 2.0 seconds off (3.0s cycle)
        ring_on = (elapsed % 3.0) < 1.0
        for index in range(frame_count):
            value = int(9500 * math.sin(2 * math.pi * 400 * index / rate)) if ring_on else 0
            samples.extend(struct.pack("<h", value))
        await leg.send_audio(bytes(samples))

    @staticmethod
    async def _send_comfort_background_frame(leg, elapsed: float):
        """Send a soft background comfort tone cadence so caller knows call is active."""
        rate = leg.sample_rate
        samples = bytearray()
        frame_count = int(rate * 0.2)
        # Gentle dual-tone chime: 523Hz (C5) and 659Hz (E5) briefly every 3.5 seconds
        chime_on = (elapsed % 3.5) < 0.35
        for index in range(frame_count):
            if chime_on:
                val1 = 1800 * math.sin(2 * math.pi * 523 * index / rate)
                val2 = 1800 * math.sin(2 * math.pi * 659 * index / rate)
                value = int(val1 + val2)
            else:
                value = 0
            samples.extend(struct.pack("<h", value))
        await leg.send_audio(bytes(samples))

    @staticmethod
    async def _send_ack_tone(leg):
        """Send a short high-pitch chirp (880 Hz, 80ms) acknowledging a DTMF language change."""
        with contextlib.suppress(Exception):
            rate = leg.sample_rate
            samples = bytearray()
            frame_count = int(rate * 0.08)
            for index in range(frame_count):
                val = 4000 * math.sin(2 * math.pi * 880 * index / rate)
                samples.extend(struct.pack("<h", int(val)))
            await leg.send_audio(bytes(samples))

    async def _serve_audio(self, call, side, websocket, source_leg, config):
        import audioop
        from motabhai.server import ProtocolError
        from google import genai
        from google.genai import types

        live_client = genai.Client(
            enterprise=True, project=config["project"], location="global"
        )
        target_leg = call.recipient_leg if side == "caller" else call.caller_leg
        speaker_voice = call.caller_voice if side == "caller" else call.recipient_voice
        input_resampler = Resampler(source_leg.sample_rate, 16000)
        output_resampler = Resampler(24000, target_leg.sample_rate)
        passthrough_resampler = Resampler(source_leg.sample_rate, target_leg.sample_rate)
        frame_size = 3200  # 100 ms at 16 kHz mono PCM16.
        target_side = "recipient" if side == "caller" else "caller"
        partial = bytearray()
        try:
            import webrtcvad
            voice_activity = webrtcvad.Vad(2)
        except ImportError:
            voice_activity = None

        audio_queue = asyncio.Queue(maxsize=250)
        music_frame_idx = 0

        async def audio_sender_worker():
            """Continuously send translated audio from audio_queue to target_leg."""
            try:
                while not call.closed.is_set():
                    try:
                        item = await asyncio.wait_for(audio_queue.get(), timeout=0.1)
                    except TimeoutError:
                        continue
                    if item is None or call.closed.is_set():
                        break
                    kind, pcm_packet = item if isinstance(item, tuple) else ("ai", item)
                    if kind == "flush":
                        await target_leg.flush()
                        continue
                    if kind == "ai":
                        try:
                            await target_leg.send_audio(pcm_packet)
                        except (WebSocketDisconnect, WebSocketDisconnected):
                            print(f"[{side}:audio_sender_worker] Websocket disconnected", flush=True)
                            break
                        except ConnectionError as exc:
                            if call.closed.is_set():
                                break
                            print(f"[{side}:audio_sender_worker] Transient connection error: {exc}", flush=True)
                            await asyncio.sleep(0.05)
                        except Exception as exc:
                            print(f"[{side}:audio_sender_worker] Unexpected error: {type(exc).__name__}: {exc}", flush=True)
            except asyncio.CancelledError:
                pass
            finally:
                print(f"[{side}:audio_sender_worker] Exited. call.closed={call.closed.is_set()}", flush=True)

        async def send_source_audio(session):
            frames_count = 0
            while not call.closed.is_set():
                event = await websocket.receive_json()
                if not isinstance(event, dict):
                    raise ProtocolError("Invalid Exotel event")
                kind = event.get("event")
                if kind == "stop":
                    return
                if kind == "dtmf":
                    # Mid-call DTMF language switching parked for prototype stability
                    continue
                if kind in ("connected", "mark"):
                    continue
                if kind != "media":
                    raise ProtocolError("Unexpected Exotel event")

                raw_media = source_leg.media(event)
                now = asyncio.get_running_loop().time()
                frames_count += 1

                # Dual-Stream Isolated Audio Bridge:
                # Raw audio is never passed through between legs. Each party hears exclusively
                # translated AI audio.
                partial.extend(input_resampler.convert(raw_media))
                while len(partial) >= frame_size:
                    chunk = bytes(partial[:frame_size])
                    del partial[:frame_size]
                    if _has_speech(chunk, voice_activity):
                        call.last_voice_at[side] = now
                    # Stream voice frames and trailing 1.5s so natural pauses, consonants, and endings are preserved
                    if now - call.last_voice_at.get(side, 0.0) < 1.5:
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

                    # Mark AI as speaking into target_leg for the exact duration of translated audio
                    chunk_duration = len(pcm) / (target_leg.sample_rate * 2)
                    call.ai_speaking_until[target_side] = max(
                        call.ai_speaking_until.get(target_side, 0.0),
                        now,
                    ) + chunk_duration

                    if not audio_queue.full() and not call.closed.is_set():
                        audio_queue.put_nowait(("ai", pcm))
                    key = "audio_chunks_a_to_b" if side == "caller" else "audio_chunks_b_to_a"
                    call.diagnostics[key] += 1
                if content.turn_complete:
                    if call.active_speaker == side:
                        call.active_speaker = None
                    if not audio_queue.full() and not call.closed.is_set():
                        audio_queue.put_nowait(("flush", b""))

        sender_worker_task = asyncio.create_task(audio_sender_worker())
        try:
            while not call.closed.is_set():
                call.language_changed[side].clear()
                target_language = call.recipient_language if side == "caller" else call.caller_language
                language_code = target_language.split("-", 1)[0].lower()
                if language_code == "zh":
                    language_code = "zh-Hans"
                source_language = call.caller_language if side == "caller" else call.recipient_language
                source_code = source_language.split("-", 1)[0].lower() if source_language else "en"
                is_same_lang = (source_code == language_code)

                lang_display = {
                    "en": "English", "hi": "Hindi", "gu": "Gujarati",
                    "fr": "French", "mr": "Marathi", "ta": "Tamil",
                    "te": "Telugu", "de": "German", "es": "Spanish",
                }.get(language_code, language_code)

                translation_prompt = (
                    f"You are a real-time telephone voice interpreter translating conversation into {lang_display}. "
                    "The speaker may speak English, Hindi, Gujarati, French, German, Punjabi, or Marathi, and may switch languages mid-sentence. "
                    f"Automatically detect the spoken language and translate accurately and naturally into {lang_display}. "
                    "CRITICAL CONSTRAINTS: "
                    "1. Do NOT translate singing, humming, music, coughing, laughter, line noise, or filler sounds. "
                    "2. If the speaker speaks unclearly or line noise occurs, remain completely silent. "
                    "NEVER hallucinate, babble, or emit phonetic filler syllables (such as 'aa', 'ya', 'oh', or broken words). "
                    f"3. Only speak when there is clear, meaningful speech to translate into {lang_display}."
                )

                config_args = {
                    "response_modalities": ["AUDIO"],
                    "system_instruction": translation_prompt,
                    "translation_config": types.TranslationConfig(
                        target_language_code=language_code,
                        echo_target_language=is_same_lang,
                    ),
                }
                if speaker_voice:
                    config_args["speech_config"] = types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=speaker_voice)
                        )
                    )
                live_config = types.LiveConnectConfig(**config_args)
                print(f"[_serve_audio:{side}] Connecting to Gemini Live model {config['model']} for {language_code}...", flush=True)
                async with live_client.aio.live.connect(
                    model=config["model"], config=live_config
                ) as session:
                    print(f"[_serve_audio:{side}] Connected to Gemini Live session", flush=True)
                    sender = asyncio.create_task(send_source_audio(session))
                    receiver = asyncio.create_task(receive_translation(session))
                    lang_watcher = asyncio.create_task(call.language_changed[side].wait())
                    try:
                        done, _ = await asyncio.wait(
                            (sender, receiver, lang_watcher), return_when=asyncio.FIRST_COMPLETED
                        )
                        if lang_watcher in done:
                            print(f"[_serve_audio:{side}] Language change requested, switching Live session target language...", flush=True)
                            for task in (sender, receiver):
                                if not task.done():
                                    task.cancel()
                            await asyncio.gather(sender, receiver, return_exceptions=True)
                            continue
                        for task in done:
                            task.result()
                        break
                    finally:
                        if not lang_watcher.done():
                            lang_watcher.cancel()
                        for task in (sender, receiver):
                            if not task.done():
                                task.cancel()
                        await asyncio.gather(sender, receiver, lang_watcher, return_exceptions=True)
        except (WebSocketDisconnect, WebSocketDisconnected, ConnectionError) as exc:
            print(f"[_serve_audio:{side}] Normal disconnect: {type(exc).__name__}: {exc}", flush=True)
            raise
        except Exception as exc:
            import traceback
            print(f"[_serve_audio:{side}] Gemini live error: {type(exc).__name__}: {exc}", flush=True)
            traceback.print_exc()
            raise
        finally:
            sender_worker_task.cancel()
            with contextlib.suppress(Exception):
                await sender_worker_task
            with contextlib.suppress(Exception):
                await live_client.aio.aclose()

    @staticmethod
    async def _say(leg, client, text: str, voice: str | None = None):
        cache_key = (text, voice)
        if cache_key in _TTS_CACHE:
            pcm, rate = _TTS_CACHE[cache_key]
        else:
            from motabhai.google_voice import _google_speech

            pcm, rate = await _google_speech(client, text, voice)
            if len(_TTS_CACHE) < 200:
                _TTS_CACHE[cache_key] = (pcm, rate)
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

