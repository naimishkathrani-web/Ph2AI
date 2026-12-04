"""Ph2AI inbound voice service, SMS assistance, and media transport."""
from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import os
import re
import secrets
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from starlette.websockets import WebSocketState

from motabhai.bridge import BridgeError, BridgeRegistry
from motabhai.public_landing import landing_html
from motabhai.sms import router as sms_router
from motabhai.siebel_chat import router as siebel_router

RATES = (8000, 16000, 24000)


@dataclass(frozen=True)
class Settings:
    token: str = ""
    bridge_id: str = ""
    max_seconds: float = 120
    pair_timeout: float = 60
    start_timeout: float = 10
    pace_audio: bool = True

    @classmethod
    def from_environ(cls):
        return cls(
            token=os.getenv("MOTABHAI_VOICE_TOKEN", "").strip(),
            bridge_id=os.getenv("MOTABHAI_BRIDGE_ID", "").strip(),
            max_seconds=float(os.getenv("MOTABHAI_MAX_SECONDS", "570")),
            pair_timeout=float(os.getenv("MOTABHAI_PAIR_TIMEOUT_SECONDS", "45")),
        )

    def validate(self):
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", self.token):
            raise ValueError("Set a random MOTABHAI_VOICE_TOKEN of 32-128 URL-safe characters")
        if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", self.bridge_id):
            raise ValueError("Set a random MOTABHAI_BRIDGE_ID of 16-64 URL-safe characters")
        if not (1 <= self.max_seconds <= 3600):
            raise ValueError("MOTABHAI_MAX_SECONDS must be between 1 and 3600")
        if not (0 < self.pair_timeout <= self.max_seconds):
            raise ValueError("Pair timeout must not exceed the session limit")


class ProtocolError(ValueError):
    pass


def safe_audio_format(value):
    """Retain a bounded, non-content representation of provider format fields."""
    if value is None:
        return None
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        text = str(value)
        if len(text) <= 32 and re.fullmatch(r"[A-Za-z0-9_./ -]*", text):
            return text
        return "unrecognized_value"
    return type(value).__name__


def parse_audio_format_integer(value, field, default):
    """Normalize common textual audio metadata while preserving strict limits."""
    if value is None:
        return default
    if isinstance(value, bool):
        raise ProtocolError(f"Invalid audio format: {field}")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if not isinstance(value, str):
        raise ProtocolError(f"Invalid audio format: {field}")
    text = value.strip().lower().replace(",", "")
    if field == "sample_rate":
        match = re.fullmatch(r"(\d{3,6})\s*(?:hz)?", text)
        if match:
            return int(match.group(1))
        match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*k(?:hz)?", text)
        if match:
            return int(float(match.group(1)) * 1000)
    elif field == "bit_rate":
        match = re.fullmatch(r"(\d{1,3})\s*(?:-?\s*bits?)?", text)
        if match:
            return int(match.group(1))
        if text in {"linear16", "pcm16", "s16le"}:
            return 16
    elif field == "channels":
        if text in {"mono", "single"}:
            return 1
        if text == "stereo":
            return 2
        match = re.fullmatch(r"(\d+)\s*(?:channels?|ch)?", text)
        if match:
            return int(match.group(1))
    raise ProtocolError(f"Invalid audio format: {field}")


def parse_pcm_bit_depth(value, sample_rate, channels):
    """Accept either bit depth or the equivalent aggregate PCM bit rate."""
    if value is None:
        return 16
    if isinstance(value, bool):
        raise ProtocolError("Invalid audio format: bit_rate")
    if isinstance(value, (int, float)):
        numeric = float(value)
        unit = "plain"
    elif isinstance(value, str):
        text = value.strip().lower().replace(" ", "")
        match = re.fullmatch(r"(\d+(?:\.\d+)?)k(?:bps)?", text)
        if match:
            numeric = float(match.group(1))
            unit = "kbps"
        else:
            match = re.fullmatch(r"(\d+(?:\.\d+)?)(?:bps)?", text)
            if match:
                numeric = float(match.group(1))
                unit = "plain"
            else:
                match = re.fullmatch(r"(\d+)\s*-?\s*bits?", text)
                if match and int(match.group(1)) == 16:
                    return 16
                raise ProtocolError("Invalid audio format: bit_rate")
    else:
        raise ProtocolError("Invalid audio format: bit_rate")

    if unit == "kbps":
        observed_bps = numeric * 1000
    elif numeric in (8, 16, 24, 32):
        return int(numeric) if numeric == 16 else int(numeric)
    else:
        # Exotel's Voicebot applet may report PCM16 as the total wire bit rate:
        # 8 kHz × 16 bits × mono = 128 kbps.
        observed_bps = numeric * 1000 if numeric < 10000 else numeric
    expected_bps = sample_rate * 16 * channels
    if abs(observed_bps - expected_bps) < 1:
        return 16
    raise ProtocolError("Unsupported audio bit rate")


class ExotelLeg:
    """Packetize provider PCM without calling models or retaining conversations."""

    def __init__(self, websocket: WebSocket, *, pace_audio=True, close_timeout=1.0):
        self.websocket = websocket
        self.stream_sid = None
        self.sample_rate = 8000
        self.received_bytes = 0
        self.sent_bytes = 0
        self.closed = False
        self._closing = False
        self._close_task = None
        self._close_timeout = close_timeout
        self._buffer = bytearray()
        self._lock = asyncio.Lock()
        self._next_send = None
        self._pace_audio = pace_audio

    def start(self, event):
        if self.stream_sid:
            raise ProtocolError("Duplicate start")
        start = event.get("start")
        if not isinstance(start, dict):
            raise ProtocolError("Missing start metadata")
        sid = start.get("stream_sid") or event.get("stream_sid")
        if not isinstance(sid, str) or not 1 <= len(sid) <= 128:
            raise ProtocolError("Invalid stream identifier")
        fmt = start.get("media_format", {})
        if not isinstance(fmt, dict):
            raise ProtocolError("Invalid audio metadata")
        rate = parse_audio_format_integer(fmt.get("sample_rate", 8000), "sample_rate", 8000)
        channels = parse_audio_format_integer(fmt.get("channels", 1), "channels", 1)
        bits = parse_pcm_bit_depth(fmt.get("bit_rate", 16), rate, channels)
        if rate not in RATES or bits != 16 or channels != 1:
            raise ProtocolError("Unsupported audio format")
        encoding = fmt.get("encoding", "audio/x-raw")
        if not isinstance(encoding, str) or encoding.strip().lower() not in {
            "audio/x-raw", "raw", "slin", "base64"
        }:
            raise ProtocolError("Expected raw PCM")
        if event.get("stream_sid", sid) != sid:
            raise ProtocolError("Stream identifier mismatch")
        self.sample_rate, self.stream_sid = rate, sid

    def media(self, event):
        if not self.stream_sid:
            raise ProtocolError("Media before start")
        if event.get("stream_sid", self.stream_sid) != self.stream_sid:
            raise ProtocolError("Stream identifier mismatch")
        media = event.get("media")
        payload = media.get("payload") if isinstance(media, dict) else None
        if not isinstance(payload, str) or not 1 <= len(payload) <= 133336:
            raise ProtocolError("Invalid audio payload")
        try:
            pcm = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError):
            raise ProtocolError("Invalid base64 audio") from None
        if not pcm or len(pcm) > 100000 or len(pcm) % 2:
            raise ProtocolError("Expected bounded PCM16 audio")
        self.received_bytes += len(pcm)
        return pcm

    async def send_audio(self, pcm: bytes):
        if self._closing or self.closed or not self.stream_sid:
            raise ConnectionError("Media leg is not connected")
        async with self._lock:
            self._buffer.extend(pcm)
            size = self.sample_rate * 2 // 5  # 200ms; >=3200 bytes, multiple of 320.
            while len(self._buffer) >= size:
                if self._closing or self.closed:
                    raise ConnectionError("Media leg is closed")
                loop = asyncio.get_running_loop()
                if self._pace_audio:
                    now = loop.time()
                    if self._next_send is None or now - self._next_send > 0.4:
                        self._next_send = now + .2
                    else:
                        if self._next_send > now:
                            await asyncio.sleep(self._next_send - now)
                        self._next_send += .2
                packet = bytes(self._buffer[:size])
                del self._buffer[:size]
                try:
                    await self.websocket.send_json({
                        "event": "media", "stream_sid": self.stream_sid,
                        "media": {"payload": base64.b64encode(packet).decode("ascii")},
                    })
                    self.sent_bytes += len(packet)
                except Exception as exc:
                    self.closed = True
                    raise ConnectionError(f"Media leg send failed: {exc}") from exc

    def clear_buffer(self):
        """Discard unpacketized audio and reset pacing anchor."""
        self._buffer.clear()
        self._next_send = None

    async def flush(self):
        """Send any remaining partial buffered PCM padded with silence to 200ms."""
        if self._closing or self.closed or not self.stream_sid:
            return
        async with self._lock:
            if not self._buffer:
                return
            size = self.sample_rate * 2 // 5
            tail = bytes(self._buffer).ljust(size, b"\x00")
            self._buffer.clear()
            loop = asyncio.get_running_loop()
            if self._pace_audio:
                now = loop.time()
                if self._next_send is None or now - self._next_send > 0.4:
                    self._next_send = now + .2
                else:
                    if self._next_send > now:
                        await asyncio.sleep(self._next_send - now)
                    self._next_send += .2
            try:
                await self.websocket.send_json({
                    "event": "media", "stream_sid": self.stream_sid,
                    "media": {"payload": base64.b64encode(tail).decode("ascii")},
                })
                self.sent_bytes += len(tail)
            except Exception as exc:
                self.closed = True
                raise ConnectionError(f"Media leg send failed: {exc}") from exc

    async def close(self):
        if self.closed:
            return
        if self._close_task is None:
            self._closing = True
            self._close_task = asyncio.create_task(self._close_transport())
        await asyncio.shield(self._close_task)

    async def _close_transport(self):
        self._buffer.clear()
        if (self.websocket.client_state == WebSocketState.DISCONNECTED or
                self.websocket.application_state == WebSocketState.DISCONNECTED):
            self.closed = True
            return
        if self.stream_sid:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self.websocket.send_json(
                    {"event": "clear", "stream_sid": self.stream_sid}), self._close_timeout)
        # Propagate a failed transport close so the registry retains its tombstone.
        await asyncio.wait_for(self.websocket.close(code=1000), self._close_timeout)
        self.closed = True

    def status(self):
        return {"sample_rate": self.sample_rate, "received_bytes": self.received_bytes,
                "sent_bytes": self.sent_bytes}


def create_app(settings: Settings | None = None):
    from motabhai.translation import TranslationCallManager

    config = settings or Settings.from_environ()
    registry = BridgeRegistry(pair_timeout=config.pair_timeout)
    translation_manager = TranslationCallManager()
    echo_legs = set()
    bot_connections = set()
    bot_diagnostics = {"calls_total": 0, "last": None}
    echo_diagnostics = {"connections_total": 0, "last": None}
    admission = {}

    @asynccontextmanager
    async def lifespan(_app):
        config.validate()
        _app.state.voice_engine = None
        try:
            yield
        finally:
            await translation_manager.close_all(reason="service_shutdown")
            await registry.close()
            await asyncio.gather(*(leg.close() for leg in list(admission.values())), return_exceptions=True)

    app = FastAPI(title="Ph2AI Voice Service", docs_url=None,
                  redoc_url=None, openapi_url=None, lifespan=lifespan)
    from starlette.middleware.cors import CORSMiddleware

    # Training portal (siebeltraining.*) is hosted separately from Ph2AI and posts
    # cross-origin to /siebel/api/* — browsers preflight POST with Content-Type JSON.
    siebel_cors_origins = [
        origin.strip()
        for origin in os.getenv(
            "PH2AI_CORS_ORIGINS",
            "https://siebeltraining.shreejientserv.in,"
            "http://siebeltraining.shreejientserv.in,"
            "https://siebelvm.shreejientserv.in,"
            "http://siebelvm.shreejientserv.in,"
            "https://ph2ai.shreejientserv.in,"
            "http://127.0.0.1:8088,"
            "http://localhost:8088",
        ).split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=siebel_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.state.registry = registry
    app.state.translation_manager = translation_manager
    app.include_router(sms_router)
    if siebel_router is not None:
        app.include_router(siebel_router)

    def authorized(value):
        return bool(config.token and value and
                    secrets.compare_digest(config.token.encode(), value.encode()))

    @app.get("/", response_class=HTMLResponse)
    async def public_landing():
        """Judge / auto-check landing: telephony-first briefing with Exotel dial number."""
        return HTMLResponse(content=landing_html())

    @app.get("/health")
    async def health():
        return {"status": "ok", "service": "ph2ai"}

    @app.get("/readiness")
    async def readiness():
        return {
            "voice_configured": bool(
                config.token and os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
                and os.getenv("GOOGLE_CLOUD_LOCATION", "us") == "us"
                and os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip()
            ),
            "sms_enabled": os.getenv("MOTABHAI_SMS_ENABLED", "0") == "1",
            "profiles_enabled": os.getenv("FIRESTORE_ENABLED", "0") == "1",
            "translated_calls_enabled": translation_manager.is_ready(),
        }

    @app.get("/ops/status")
    async def status(x_lab_token: str = Header(default="")):
        if not authorized(x_lab_token):
            raise HTTPException(401, "Lab authentication required")
        session = registry.get(config.bridge_id)
        return {"echo_connections": len(echo_legs),
                "bot_connections": len(bot_connections),
                "pending_connections": sum(leg.stream_sid is None for leg in admission.values()),
                "echo_diagnostics": echo_diagnostics,
                "google_bot_diagnostics": bot_diagnostics,
                "bridge": None if not session else {
            "ready": session.ready.is_set(), "closed": session.closed.is_set(),
            "legs": {side: leg.status() for side, leg in session.legs.items()},
        }}

    @app.post("/ops/close")
    async def close_media(x_lab_token: str = Header(default="")):
        if not authorized(x_lab_token):
            raise HTTPException(401, "Lab authentication required")
        session = registry.get(config.bridge_id)
        if session:
            await session.close("operator_stop")
        await translation_manager.close_all(reason="operator_stop")
        legs = list(admission.values())
        await asyncio.gather(*(leg.close() for leg in legs), return_exceptions=True)
        complete = all(leg.closed for leg in legs) and not (
            session and session.cleanup_errors)
        return {"media_closed": bool(complete),
                "telephone_hangup": "must_be_verified_on_provider"}

    async def handle(websocket, token, side=None, bridge_id=None):
        if not authorized(token) or (side is not None and
                (bridge_id != config.bridge_id or side not in ("A", "B"))):
            await websocket.close(code=1008)
            return
        # One echo connection OR one A/B pair; this is a bounded lab, not a dialer service.
        slot = side or "echo"
        if ("echo" in admission or (side is None and
                (admission or registry.get(config.bridge_id))) or slot in admission):
            await websocket.close(code=1013)
            return
        leg = ExotelLeg(websocket, pace_audio=config.pace_audio)
        admission[slot] = leg  # Reserve before the first await, including pre-start sockets.
        session = None
        echo_diag = None
        started_at = asyncio.get_running_loop().time()
        if side is None:
            echo_legs.add(leg)
            echo_diagnostics["connections_total"] += 1
            echo_diag = {
                "accepted": False, "connected_events": 0, "start_events": 0,
                "start_attempts": 0, "event_sequence": [], "last_event_type": None,
                "media_events_received": 0, "media_events_sent": 0,
                "received_bytes": 0, "sent_bytes": 0, "stop_events": 0,
                "peer_close_code": None, "error_type": None,
                "protocol_error_reason": None,
                "close_reason": None, "duration_ms": None,
            }
            echo_diagnostics["last"] = echo_diag
        try:
            await websocket.accept()
            if echo_diag is not None:
                echo_diag["accepted"] = True
            async with asyncio.timeout(config.max_seconds):
                start_deadline = asyncio.get_running_loop().time() + config.start_timeout
                while not leg.closed:
                    if leg.stream_sid is None:
                        remaining = start_deadline - asyncio.get_running_loop().time()
                        if remaining <= 0:
                            raise TimeoutError
                        event = await asyncio.wait_for(websocket.receive_json(), remaining)
                    else:
                        event = await websocket.receive_json()
                    if not isinstance(event, dict):
                        raise ProtocolError("Expected event object")
                    kind = event.get("event")
                    if echo_diag is not None:
                        label = kind if kind in ("connected", "start", "media", "stop", "mark", "dtmf") else "other"
                        echo_diag["last_event_type"] = label
                        if len(echo_diag["event_sequence"]) < 12:
                            echo_diag["event_sequence"].append(label)
                    if kind == "start":
                        if echo_diag is not None:
                            echo_diag["start_attempts"] += 1
                            start_meta = event.get("start")
                            media_format = start_meta.get("media_format") if isinstance(start_meta, dict) else None
                            if isinstance(media_format, dict):
                                echo_diag["media_format"] = {
                                    key: safe_audio_format(media_format.get(key))
                                    for key in ("encoding", "sample_rate", "bit_rate", "channels")
                                }
                            else:
                                echo_diag["media_format"] = type(media_format).__name__
                        try:
                            leg.start(event)
                        except ProtocolError as exc:
                            if echo_diag is not None:
                                echo_diag["protocol_error_reason"] = str(exc)
                            raise
                        if echo_diag is not None:
                            echo_diag["start_events"] += 1
                        if side is not None:
                            session = await registry.attach(bridge_id, side, leg)
                    elif kind == "media":
                        pcm = leg.media(event)
                        if echo_diag is not None:
                            echo_diag["media_events_received"] += 1
                            echo_diag["received_bytes"] = leg.received_bytes
                        if side is None:
                            await leg.send_audio(pcm)
                            if echo_diag is not None:
                                echo_diag["media_events_sent"] = leg.sent_bytes // max(1, leg.sample_rate * 2 // 5)
                                echo_diag["sent_bytes"] = leg.sent_bytes
                        elif session and session.ready.is_set():
                            await session.feed(side, pcm)
                        # Discard pre-pair audio instead of queuing stale speech for B.
                    elif kind == "stop":
                        if echo_diag is not None:
                            echo_diag["stop_events"] += 1
                            echo_diag["close_reason"] = "stop_event"
                        break
                    elif kind == "connected":
                        if echo_diag is not None:
                            echo_diag["connected_events"] += 1
                    elif kind not in ("mark", "dtmf"):
                        raise ProtocolError("Unknown event")
        except TimeoutError:
            if echo_diag is not None:
                echo_diag["error_type"] = "TimeoutError"
                echo_diag["close_reason"] = "timeout"
            if session:
                await session.close("duration_or_start_timeout")
        except WebSocketDisconnect as exc:
            if echo_diag is not None:
                echo_diag["peer_close_code"] = exc.code
                echo_diag["close_reason"] = "peer_disconnect"
        except (BridgeError, ProtocolError, ValueError, ConnectionError, RuntimeError) as exc:
            if echo_diag is not None:
                echo_diag["error_type"] = type(exc).__name__
                if isinstance(exc, ProtocolError):
                    echo_diag["protocol_error_reason"] = str(exc)
                elif isinstance(exc, ValueError):
                    echo_diag["protocol_error_reason"] = "invalid_json_or_value"
                echo_diag["close_reason"] = "handled_error"
            # Never log inbound payloads, participant numbers, or authenticated URLs.
        finally:
            if echo_diag is not None:
                echo_diag["received_bytes"] = leg.received_bytes
                echo_diag["sent_bytes"] = leg.sent_bytes
                if echo_diag["close_reason"] is None:
                    echo_diag["close_reason"] = "server_cleanup"
                echo_diag["duration_ms"] = int((asyncio.get_running_loop().time() - started_at) * 1000)
            if session:
                await registry.detach(bridge_id, side, leg)
            with contextlib.suppress(Exception):
                await leg.close()
            if leg.closed:
                echo_legs.discard(leg)
                if admission.get(slot) is leg:
                    del admission[slot]

    @app.websocket("/internal/transport/echo/{token}")
    async def echo(websocket: WebSocket, token: str):
        await handle(websocket, token)

    @app.websocket("/voice/inbound/{token}")
    async def bot(websocket: WebSocket, token: str):
        if not authorized(token):
            await websocket.close(code=1008)
            return
        if not os.getenv("GOOGLE_CLOUD_PROJECT", "").strip():
            await websocket.close(code=1013)
            return
        # Keep the costly bot path mutually exclusive with echo/bridge calls.
        if bot_connections or echo_legs or admission or registry.get(config.bridge_id):
            await websocket.close(code=1013)
            return
        bot_connections.add(websocket)
        bot_diagnostics["calls_total"] += 1
        call_diag = {
            "accepted": False, "model_session_started": False,
            "start_events": 0, "media_events_received": 0,
            "media_bytes_received": 0, "audio_chunks_sent": 0,
            "audio_bytes_sent": 0, "turns_completed": 0,
            "error_type": None, "close_reason": None, "duration_ms": None,
        }
        bot_diagnostics["last"] = call_diag
        try:
            from motabhai.google_voice import serve_google_call
            await serve_google_call(
                websocket, config, call_diag, app.state.voice_engine,
                translation_manager,
            )
        finally:
            bot_connections.discard(websocket)

    @app.websocket("/internal/transport/bridge/{token}/{bridge_id}/{side}")
    async def bridge(websocket: WebSocket, token: str, bridge_id: str, side: str):
        await handle(websocket, token, side, bridge_id)

    @app.websocket("/voice/translated/{token}/{call_id}/recipient")
    async def translated_recipient(websocket: WebSocket, token: str, call_id: str):
        if not authorized(token):
            await websocket.close(code=1008)
            return
        await translation_manager.serve_recipient(websocket, call_id)

    return app


app = create_app()

