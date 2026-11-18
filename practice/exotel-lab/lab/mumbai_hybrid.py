"""India-region Gemini audio understanding with locally hosted Hindi/English TTS."""
from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import json
import os
import re
import time
from collections import deque
from threading import Lock

from app.audio import Resampler, chunks
from fastapi import WebSocket, WebSocketDisconnect


WELCOME_HI = "नमस्ते, मैं मोटा भाई। बोलिए।"
WELCOME_EN = "Hello, I'm MotaBhai. Go ahead."
RATE_LIMIT_HI = "माफ़ कीजिए, अभी जवाब नहीं मिल पा रहा। कृपया थोड़ी देर बाद फिर पूछें।"
RATE_LIMIT_EN = "Sorry, I can't get an answer right now. Please ask again shortly."
RETRY_HI = "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया फिर पूछें।"
RETRY_EN = "Sorry, I missed that. Could you ask again?"
SYSTEM_INSTRUCTION = (
    "You are MotaBhai, a warm and practical voice assistant for everyday questions in India. "
    "You are powered by Google Gemini. Never say you are BadaBhai or that you use Meta models. "
    "Listen to the caller's audio, transcribe the spoken words, then answer in their language. "
    "Use Devanagari for Hindi. Keep replies to one or two short spoken sentences. "
    "Start with the useful answer. Do not use lists, web addresses, or keypad instructions. "
    "Do not invent current prices, phone numbers, schedules, addresses, or other live facts. "
    "If unsure about a live fact, say so briefly. Do not make eligibility decisions or medical diagnoses. "
    "Never ask for Aadhaar, OTPs, bank details, or PINs. Do not claim that calls are recorded or stored. "
    "Return only a JSON object with string fields `transcript` and `reply`."
)
_voice_engine = None
_voice_lock = Lock()
_static_audio: dict[str, bytes] = {}


def _waveform_to_pcm24k(audio) -> bytes:
    import numpy as np

    if not isinstance(audio, np.ndarray) or audio.ndim != 1 or not audio.size:
        raise ValueError("Speech synthesis returned an invalid waveform")
    return (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def load_voice_engine():
    """Load the local Mithi voice model once per Cloud Run instance."""
    global _voice_engine
    if _voice_engine is not None:
        return _voice_engine
    with _voice_lock:
        if _voice_engine is None:
            import torch
            from mithi_tts import Mithi

            torch.set_num_threads(max(1, min(4, int(os.getenv("TTS_CPU_THREADS", "4")))))
            engine = Mithi(
                os.getenv("MITHI_MODEL_DIR", "/opt/mithi"), device="cpu"
            )
            # Warm language frontends and pre-render greetings before calls.
            engine.synthesize("नमस्ते।", lang="hi", voice="satvik")
            engine.synthesize("Hello.", lang="en", voice="satvik")
            for text, lang in (
                (WELCOME_HI, "hi"), (WELCOME_EN, "en"),
                (RATE_LIMIT_HI, "hi"), (RATE_LIMIT_EN, "en"),
                (RETRY_HI, "hi"), (RETRY_EN, "en"),
            ):
                _static_audio[f"{lang}:{text}"] = _waveform_to_pcm24k(
                    engine.synthesize(text, lang=lang, voice="satvik")
                )
            _voice_engine = engine
    return _voice_engine


def _welcome(start_event: dict) -> tuple[str, str]:
    metadata = start_event.get("start")
    caller = metadata.get("from", "") if isinstance(metadata, dict) else ""
    digits = re.sub(r"\D", "", str(caller))
    return (WELCOME_HI, "hi") if digits.startswith("91") else (WELCOME_EN, "en")


def _language(text: str) -> str:
    devanagari = sum("\u0900" <= char <= "\u097f" for char in text)
    latin = sum(char.isascii() and char.isalpha() for char in text)
    return "hi" if devanagari >= max(1, latin // 3) else "en"


def _pcm24k(text: str, lang: str, voice_engine) -> bytes:
    return _waveform_to_pcm24k(
        voice_engine.synthesize(text, lang=lang, voice="satvik")
    )


def _parse_model_response(raw_text: str) -> tuple[str, str]:
    """Accept JSON output while recovering when Gemini returns plain text."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned,
                         flags=re.IGNORECASE).strip()

    result = None
    decoder = json.JSONDecoder()
    for index, char in enumerate(cleaned):
        if char != "{":
            continue
        try:
            value, _end = decoder.raw_decode(cleaned[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            result = value
            break

    if result is None:
        transcript, reply = "", cleaned
    else:
        transcript = result.get("transcript", "")
        reply = result.get("reply", "")
        transcript = transcript if isinstance(transcript, str) else ""
        reply = reply if isinstance(reply, str) else ""
    transcript, reply = transcript.strip(), reply.strip()
    if not reply:
        raise ValueError("Gemini returned no usable reply")
    return transcript[:2000], reply[:1200]


async def _google_reply(client, model: str, pcm16k: bytes, history: list[tuple[str, str]]):
    from google.genai import types

    contents = []
    for heard, reply in history[-6:]:
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=heard)]))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=reply)]))
    contents.append(types.Content(role="user", parts=[
        types.Part.from_bytes(data=pcm16k, mime_type="audio/pcm;rate=16000"),
    ]))
    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            max_output_tokens=512,
        ),
    )
    # Gemini's structured schema mode can return an empty text field for audio
    # inputs in this region. JSON MIME mode with an explicit prompt is reliable.
    raw_text = response.text or ""
    if not raw_text:
        for candidate in response.candidates or []:
            for part in candidate.content.parts or []:
                if part.text:
                    raw_text = part.text
                    break
            if raw_text:
                break
    if not raw_text:
        raise ValueError("Gemini returned no text")
    return _parse_model_response(raw_text)


async def serve_mumbai_call(
    websocket: WebSocket, settings, call_diag: dict, voice_engine,
):
    from google import genai
    from lab.server import ExotelLeg

    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project:
        await websocket.close(code=1013)
        return
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "asia-south1").strip() or "asia-south1"
    model = os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip()
    client = genai.Client(enterprise=True, project=project, location=location)
    leg = ExotelLeg(websocket, pace_audio=True)
    loop = asyncio.get_running_loop()
    started = loop.time()
    accepted = False
    call_diag.update({
        "accepted": False, "model_session_started": False,
        "vad_utterances": 0, "queue_drops": 0,
        "last_utterance_ms": None, "last_model_ms": None,
        "last_synthesis_ms": None, "suppressed_input_frames": 0,
        "rate_limited_turns": 0, "backoff_turns": 0,
        "last_batch_segments": 0,
    })
    utterances: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=8)
    speaking = asyncio.Event()
    user_speaking = asyncio.Event()
    greeting_done = asyncio.Event()
    input_guard_until = 0.0
    call_language = "hi"
    turn_epoch = 0
    playback_task: asyncio.Task | None = None
    reader_task: asyncio.Task | None = None
    processor_task: asyncio.Task | None = None

    async def play_text(
        text: str, lang: str, epoch: int, *, allow_barge_in=True,
        wait_for_idle=False,
    ):
        nonlocal input_guard_until
        nonlocal playback_task
        synthesis_started = loop.time()
        audio24 = _static_audio.get(f"{lang}:{text}")
        if audio24 is None:
            audio24 = await asyncio.to_thread(_pcm24k, text, lang, voice_engine)
        call_diag["last_synthesis_ms"] = int((loop.time() - synthesis_started) * 1000)
        if allow_barge_in and (epoch != turn_epoch or user_speaking.is_set()):
            return
        if wait_for_idle:
            while user_speaking.is_set():
                await asyncio.sleep(0.05)
        resampler = Resampler(24000, leg.sample_rate)
        pcm_phone = resampler.convert(audio24)
        speaking.set()
        try:
            for piece in chunks(pcm_phone, leg.sample_rate):
                await leg.send_audio(piece)
                call_diag["audio_chunks_sent"] += 1
                call_diag["audio_bytes_sent"] = leg.sent_bytes
        finally:
            speaking.clear()
            # The phone channel may return a short echo tail after playback.
            input_guard_until = loop.time() + 0.45

    async def interrupt_playback():
        nonlocal playback_task
        if playback_task is not None and not playback_task.done():
            playback_task.cancel()
            await asyncio.gather(playback_task, return_exceptions=True)
            with contextlib.suppress(Exception):
                await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})

    async def receive_audio():
        nonlocal turn_epoch
        try:
            import webrtcvad

            vad = webrtcvad.Vad(2)
            source_rate = leg.sample_rate
            input_resampler = Resampler(source_rate, 16000)
            partial = bytearray()
            preroll: deque[bytes] = deque(maxlen=6)
            utterance: list[bytes] = []
            active = False
            silence_frames = 0
            speech_frames = 0
            frame_size = 640  # 20 ms of mono PCM16 at 16 kHz

            async def finish_utterance():
                nonlocal utterance, active, silence_frames, speech_frames
                if active and speech_frames >= 8:
                    pcm = b"".join(utterance)
                    if pcm:
                        call_diag["vad_utterances"] += 1
                        call_diag["last_utterance_ms"] = len(pcm) // 32
                        try:
                            utterances.put_nowait(pcm)
                        except asyncio.QueueFull:
                            call_diag["queue_drops"] += 1
                utterance = []
                active = False
                silence_frames = 0
                speech_frames = 0
                user_speaking.clear()

            async def handle_frame(frame: bytes):
                nonlocal active, silence_frames, speech_frames, turn_epoch, utterance
                if speaking.is_set() or loop.time() < input_guard_until:
                    call_diag["suppressed_input_frames"] += 1
                    active = False
                    silence_frames = 0
                    speech_frames = 0
                    utterance = []
                    preroll.clear()
                    user_speaking.clear()
                    return
                is_speech = vad.is_speech(frame, 16000)
                if is_speech:
                    if not active:
                        active = True
                        turn_epoch += 1
                        user_speaking.set()
                        if greeting_done.is_set():
                            await interrupt_playback()
                        utterance.extend(preroll)
                        preroll.clear()
                    utterance.append(frame)
                    speech_frames += 1
                    silence_frames = 0
                elif active:
                    utterance.append(frame)
                    silence_frames += 1
                    if silence_frames >= 55 or len(utterance) >= 750:
                        await finish_utterance()
                else:
                    preroll.append(frame)

            while True:
                event = await websocket.receive_json()
                if not isinstance(event, dict):
                    raise ValueError("Expected an Exotel event object")
                kind = event.get("event")
                if kind == "media":
                    pcm = leg.media(event)
                    if not pcm:
                        continue
                    call_diag["media_events_received"] += 1
                    call_diag["media_bytes_received"] += len(pcm)
                    pcm16k = input_resampler.convert(pcm)
                    partial.extend(pcm16k)
                    while len(partial) >= frame_size:
                        frame = bytes(partial[:frame_size])
                        del partial[:frame_size]
                        await handle_frame(frame)
                elif kind == "stop":
                    if active:
                        await finish_utterance()
                    return
                elif kind in ("connected", "mark", "dtmf"):
                    continue
                else:
                    raise ValueError("Unknown Exotel event")
        finally:
            with contextlib.suppress(asyncio.QueueFull):
                utterances.put_nowait(None)

    async def process_turns():
        nonlocal playback_task
        history: list[tuple[str, str]] = []
        model_backoff_until = 0.0
        last_notice_at = float("-inf")

        async def speak_rate_limit_notice():
            nonlocal playback_task, last_notice_at
            if loop.time() - last_notice_at < 10:
                return
            # Wait for the complete caller turn so the notice isn't swallowed
            # by barge-in detection or talked over by the caller.
            while user_speaking.is_set():
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.45)
            epoch = turn_epoch
            text = RATE_LIMIT_HI if call_language == "hi" else RATE_LIMIT_EN
            playback_task = asyncio.create_task(
                play_text(text, call_language, epoch, allow_barge_in=False,
                          wait_for_idle=True),
                name="mota-rate-limit-fallback",
            )
            try:
                await playback_task
                last_notice_at = loop.time()
            except asyncio.CancelledError:
                pass

        async def speak_retry_notice():
            nonlocal playback_task
            while user_speaking.is_set():
                await asyncio.sleep(0.05)
            epoch = turn_epoch
            text = RETRY_HI if call_language == "hi" else RETRY_EN
            playback_task = asyncio.create_task(
                play_text(text, call_language, epoch, allow_barge_in=False,
                          wait_for_idle=True),
                name="mota-retry-notice",
            )
            try:
                await playback_task
            except asyncio.CancelledError:
                pass

        while True:
            pcm16k = await utterances.get()
            if pcm16k is None:
                return
            await greeting_done.wait()
            segments = [pcm16k]
            stop_after_batch = False
            # Join nearby VAD segments into one caller turn. Natural pauses
            # should not create a burst of separate model requests.
            while True:
                try:
                    following = await asyncio.wait_for(utterances.get(), 1.1)
                except TimeoutError:
                    break
                if following is None:
                    stop_after_batch = True
                    break
                segments.append(following)
            pcm16k = b"".join(segments)
            call_diag["last_batch_segments"] = len(segments)
            request_epoch = turn_epoch
            if loop.time() < model_backoff_until:
                call_diag["backoff_turns"] += 1
                await speak_rate_limit_notice()
            else:
                model_started = loop.time()
                try:
                    transcript, reply = await _google_reply(client, model, pcm16k, history)
                except Exception as exc:
                    call_diag["last_model_ms"] = int((loop.time() - model_started) * 1000)
                    code = getattr(exc, "code", None)
                    if isinstance(code, (str, int)) and len(str(code)) <= 16:
                        call_diag["google_error_code"] = str(code)
                    if str(code) == "429":
                        call_diag["rate_limited_turns"] += 1
                        model_backoff_until = loop.time() + 15
                        await speak_rate_limit_notice()
                    else:
                        call_diag["provider_errors"] = call_diag.get("provider_errors", 0) + 1
                        call_diag["last_provider_error_type"] = type(exc).__name__[:48]
                        await speak_retry_notice()
                else:
                    call_diag["last_model_ms"] = int((loop.time() - model_started) * 1000)
                    call_diag["model_session_started"] = True
                    call_diag["turns_completed"] += 1
                    history.append((transcript or "Caller spoke.", reply))
                    history[:] = history[-6:]
                    model_backoff_until = 0.0
                    # A follow-up or repeated question may arrive while Gemini
                    # is responding. Preserve this answer and play it after the
                    # caller pauses; the queued audio becomes the next turn.
                    lang = _language(reply)
                    playback_task = asyncio.create_task(
                        play_text(reply, lang, turn_epoch, allow_barge_in=False,
                                  wait_for_idle=True),
                        name="mota-speech-playback",
                    )
                    try:
                        await playback_task
                    except asyncio.CancelledError:
                        pass
            if stop_after_batch:
                return

    try:
        await websocket.accept()
        accepted = True
        call_diag["accepted"] = True
        async with asyncio.timeout(min(
            settings.max_seconds,
            float(os.getenv("LAB_BOT_MAX_SECONDS", "570")),
        )):
            deadline = loop.time() + settings.start_timeout
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError
                event = await asyncio.wait_for(websocket.receive_json(), remaining)
                if not isinstance(event, dict):
                    raise ValueError("Expected an Exotel event object")
                if event.get("event") == "connected":
                    continue
                if event.get("event") == "stop":
                    call_diag["close_reason"] = "provider_stop"
                    return
                if event.get("event") != "start":
                    raise ValueError("Unexpected event before Exotel start")
                leg.start(event)
                call_diag["start_events"] += 1
                welcome, welcome_lang = _welcome(event)
                call_language = welcome_lang
                processor_task = asyncio.create_task(process_turns(), name="gemini-turn-processor")
                reader_task = asyncio.create_task(receive_audio(), name="exotel-audio-reader")
                # The greeting is pre-rendered and protected from barge-in,
                # while the reader still captures callers who speak early.
                playback_task = asyncio.create_task(
                    play_text(welcome, welcome_lang, turn_epoch, allow_barge_in=False),
                    name="mota-greeting",
                )
                try:
                    await playback_task
                finally:
                    greeting_done.set()
                done, _pending = await asyncio.wait(
                    {reader_task, processor_task}, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    task.result()
                for task in (reader_task, processor_task, playback_task):
                    if task is not None and not task.done():
                        task.cancel()
                await asyncio.gather(reader_task, processor_task, playback_task, return_exceptions=True)
                if call_diag["close_reason"] is None:
                    call_diag["close_reason"] = "provider_stop"
                return
    except WebSocketDisconnect as exc:
        call_diag["peer_close_code"] = exc.code
        call_diag["close_reason"] = "peer_disconnect"
    except TimeoutError:
        call_diag["error_type"] = "TimeoutError"
        call_diag["close_reason"] = "call_timeout"
    except Exception as exc:
        call_diag["error_type"] = type(exc).__name__
        call_diag["close_reason"] = "handled_error"
        code = getattr(exc, "code", None)
        if isinstance(code, (str, int)) and len(str(code)) <= 16:
            call_diag["google_error_code"] = str(code)
        if accepted:
            with contextlib.suppress(Exception):
                await websocket.close(code=1011)
    finally:
        call_diag["duration_ms"] = int((loop.time() - started) * 1000)
        for task in (reader_task, processor_task, playback_task):
            if task is not None and not task.done():
                task.cancel()
        await asyncio.gather(
            *(task for task in (reader_task, processor_task, playback_task) if task is not None),
            return_exceptions=True,
        )
        with contextlib.suppress(Exception):
            await leg.close()
        with contextlib.suppress(Exception):
            await client.aio.aclose()
