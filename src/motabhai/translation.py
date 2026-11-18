"""Consent-gated, streaming translated calls over two isolated Exotel legs.

Each direction uses its own Gemini Live Translate session after both
participants consent. No recording, transcript, or call content is persisted.
This path remains disabled until Exotel credentials, ExoPhone, public service
URL, and an explicit test-number allowlist are configured.
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import re
import secrets
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx
from fastapi import WebSocket, WebSocketDisconnect

from motabhai.audio import Resampler
from motabhai.profiles import normalize_e164


_ALLOWED_HOSTS = {"api.in.exotel.com", "api.exotel.com"}
_LANGUAGES = {
    "1": "en-IN", "2": "hi-IN", "3": "gu-IN",
    "4": "ta-IN", "5": "te-IN", "6": "mr-IN",
    "7": "fr-FR", "8": "de-DE", "9": "ur",
}
_MODEL = "gemini-3.5-live-translate-preview"
_DISCLOSURE = (
    "Hello. This is an AI translated call. Your speech will be processed by Google's "
    "global Gemini translation service. Processing is not restricted to one country. "
    "Press 1 to agree and begin translation. Otherwise, please hang up."
)


@dataclass
class TranslationCall:
    call_id: str
    call_sid: str
    recipient_number: str
    caller_phone: str
    caller_language: str
    recipient_language: str
    caller_leg: ExotelLeg
    caller_websocket: WebSocket
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    closed: asyncio.Event = field(default_factory=asyncio.Event)
    recipient_leg: ExotelLeg | None = None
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

    def is_ready(self) -> bool:
        try:
            self._config()
            return True
        except RuntimeError:
            return False

    async def collect_and_start(
        self, websocket: WebSocket, caller_leg: ExotelLeg, *, caller_phone: str | None,
        caller_language: str, client, call_diag: dict,
    ) -> str | None:
        """Collect a callee number, language and explicit DTMF confirmation."""
        config = None
        try:
            config = self._config()
        except RuntimeError:
            pass
        source = normalize_e164(caller_phone)
        if not config or not source or source not in config["allowlist"]:
            call_diag["translation_ready"] = False
            await self._say(
                caller_leg, client,
                "Translated calling is not enabled for this line. I can still help with questions.",
            )
            return None
        call_diag["translation_ready"] = True
        await self._say(
            caller_leg, client,
            "Choose the language you will speak. Press 1 for English, 2 for Hindi, "
            "3 for Gujarati, 4 for Tamil, 5 for Telugu, 6 for Marathi, "
            "7 for French, 8 for German, or 9 for Urdu.",
        )
        caller_key = await self._collect_digits(websocket, caller_leg, max_digits=1)
        caller_language = _LANGUAGES.get(caller_key or "")
        if not caller_language:
            await self._say(caller_leg, client,
                            "That language choice was not valid. The call was not placed.")
            return None
        await self._say(caller_leg, client,
                        "Enter the recipient's full country code and phone number, then press pound.")
        digits = await self._collect_digits(websocket, caller_leg, max_digits=15)
        destination = normalize_e164("+" + digits) if digits else None
        if not destination:
            await self._say(caller_leg, client,
                            "That number was not valid. The call was not placed.")
            return None

        await self._say(
            caller_leg, client,
            "Choose the language the recipient should hear. Press 1 for English, 2 for Hindi, "
            "3 for Gujarati, 4 for Tamil, 5 for Telugu, 6 for Marathi, "
            "7 for French, 8 for German, or 9 for Urdu.",
        )
        language_key = await self._collect_digits(websocket, caller_leg, max_digits=1)
        recipient_language = _LANGUAGES.get(language_key or "")
        if not recipient_language:
            await self._say(caller_leg, client,
                            "That language choice was not valid. The call was not placed.")
            return None

        await self._say(
            caller_leg, client,
            f"I will call the number ending in {destination[-4:]}. They must agree to AI "
            "translation processed by Google's global Gemini service. Press 1 to place this call, "
            "or any other key to cancel.",
        )
        confirmed = await self._collect_digits(websocket, caller_leg, max_digits=1)
        if confirmed != "1":
            await self._say(caller_leg, client, "Okay. I did not place the call.")
            return None
        try:
            call_id = await self.start_from_caller(
                caller_phone=caller_phone, destination=destination,
                caller_language=caller_language or "en-IN",
                recipient_language=recipient_language,
                caller_leg=caller_leg, caller_websocket=websocket,
            )
        except RuntimeError:
            await self._say(caller_leg, client,
                            "I could not start that translated call. No translation session was opened.")
            return None
        call_diag["translated_call_started"] = True
        await self._say(caller_leg, client,
                        "Calling now. The recipient must press 1 after hearing the disclosure.")
        return call_id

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
                    if kind not in ("connected", "mark"):
                        raise ProtocolError("Unexpected event during keypad input")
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
        allowlist = {
            normalized for value in os.getenv("MOTABHAI_TRANSLATION_ALLOWLIST", "").split(",")
            if (normalized := normalize_e164(value.strip()))
        }
        if not allowlist:
            raise RuntimeError("Translated-call test allowlist is empty")
        return {
            "project": project, "location": "global", "model": _MODEL,
            "account": account, "api_key": api_key, "api_token": api_token,
            "exophone": exophone, "base": base, "host": host,
            "allowlist": allowlist,
        }

    async def start_from_caller(
        self, *, caller_phone: str | None, destination: str,
        caller_language: str, recipient_language: str,
        caller_leg: ExotelLeg, caller_websocket: WebSocket,
    ) -> str:
        config = self._config()
        source = normalize_e164(caller_phone)
        target = normalize_e164(destination)
        if not source or not target or source == target:
            raise RuntimeError("A valid, different caller and recipient number are required")
        if source not in config["allowlist"] or target not in config["allowlist"]:
            raise RuntimeError("Both test phone numbers must be allowlisted")
        supported = {"en-IN", "hi-IN", "gu-IN", "ta-IN", "te-IN", "mr-IN",
                     "fr-FR", "de-DE", "ur"}
        if caller_language not in supported or recipient_language not in supported:
            raise RuntimeError("Supported language tags are required")

        async with self._lock:
            if self._calls:
                raise RuntimeError("Another translated call is already active")
            call_id = secrets.token_urlsafe(24)
            call = TranslationCall(
                call_id=call_id, call_sid="", recipient_number=target,
                caller_phone=source, caller_language=caller_language,
                recipient_language=recipient_language,
                caller_leg=caller_leg, caller_websocket=caller_websocket,
            )
            self._calls[call_id] = call

        stream_url = (
            f"{config['base']}/voice/translated/"
            f"{quote(os.getenv('MOTABHAI_VOICE_TOKEN', '').strip(), safe='')}/"
            f"{quote(call_id, safe='')}/recipient"
        )
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", os.getenv("MOTABHAI_VOICE_TOKEN", "").strip()):
            await self._remove(call)
            raise RuntimeError("Voice WebSocket token is not configured")
        url = f"https://{config['host']}/v1/Accounts/{quote(config['account'], safe='')}/Calls/connect"
        payload = {
            "From": target,
            "CallerId": config["exophone"],
            "StreamUrl": stream_url,
            "StreamType": "bidirectional",
            "Record": "false",
            "TimeLimit": str(int(os.getenv("MOTABHAI_TRANSLATION_MAX_SECONDS", "300"))),
            "CustomField": "ph2ai-translation",
        }
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                response = await client.post(
                    url, data=payload, auth=(config["api_key"], config["api_token"])
                )
            response.raise_for_status()
            body = response.json()
            sid = body.get("Call", {}).get("Sid")
            if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", sid):
                raise RuntimeError("Exotel did not return a usable call identifier")
        except Exception:
            await self._remove(call)
            raise RuntimeError("Exotel could not start the recipient call") from None
        call.call_sid = sid
        return call_id

    async def serve_recipient(self, websocket: WebSocket, call_id: str) -> None:
        call = self._calls.get(call_id)
        if call is None or call.closed.is_set():
            await websocket.close(code=1008)
            return
        from motabhai.server import ExotelLeg, ProtocolError

        from google import genai
        from motabhai.google_voice import _google_speech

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
                disclosure, sample_rate = await _google_speech(client, _DISCLOSURE)
                from motabhai.audio import Resampler

                await leg.send_audio(Resampler(sample_rate, leg.sample_rate).convert(disclosure))
                consented = False
                while not consented:
                    event = await websocket.receive_json()
                    if not isinstance(event, dict):
                        raise ProtocolError("Invalid Exotel event")
                    kind = event.get("event")
                    if kind == "stop":
                        return
                    if kind == "media":
                        leg.media(event)  # discard before the recipient consents
                    elif kind == "dtmf":
                        data = event.get("dtmf")
                        digit = data.get("digit", data.get("digits")) if isinstance(data, dict) else None
                        if digit == "1":
                            consented = True
                        else:
                            prompt, rate = await _google_speech(
                                client, "Please press 1 to agree, or hang up to decline."
                            )
                            await leg.send_audio(Resampler(rate, leg.sample_rate).convert(prompt))
                    elif kind not in ("connected", "mark"):
                        raise ProtocolError("Unexpected event before recipient consent")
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
            await self._finish(call, reason="recipient_end" if started else "recipient_declined")

    async def serve_caller(self, call_id: str, client) -> None:
        call = self._calls.get(call_id)
        if call is None:
            return
        from motabhai.server import ProtocolError

        try:
            try:
                async with asyncio.timeout(50):
                    await call.ready.wait()
            except TimeoutError:
                await self._say(call.caller_leg, client,
                                "The recipient did not join and consent. This call is ending.")
                return
            await self._serve_audio(
                call, "caller", call.caller_websocket, call.caller_leg,
                self._config(),
            )
        except (WebSocketDisconnect, TimeoutError, ConnectionError, ProtocolError, ValueError):
            pass
        except Exception:
            call.diagnostics["translation_errors"] += 1
        finally:
            await self._finish(call, reason="caller_end")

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
        live_config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            translation_config=types.TranslationConfig(
                target_language_code=language_code,
                echo_target_language=False,
            ),
        )
        input_resampler = Resampler(source_leg.sample_rate, 16000)
        partial = bytearray()
        output_resampler = Resampler(24000, target_leg.sample_rate)
        frame_size = 3200  # 100 ms at 16 kHz mono PCM16.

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

    async def _finish(self, call: TranslationCall, *, reason: str):
        async with call.cleanup_lock:
            if call.closed.is_set():
                return
            call.closed.set()
            call.ready.set()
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

