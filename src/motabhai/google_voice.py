"""US-region Gemini audio understanding and multilingual speech synthesis."""
from __future__ import annotations

import asyncio
import contextlib
import io
import json
import os
import re
import time
import wave
from collections import deque
from functools import lru_cache
from pathlib import Path

from motabhai.audio import Resampler, chunks
from motabhai.profiles import CallerProfileStore, normalize_inbound_caller, profile_store_from_env
from motabhai.siebel_personas import (
    SERVICE_TO_LOGIN,
    greeting_for_service,
    resolve_service_switch_from_text,
    system_instruction_for_service,
)
from motabhai.siebel_tools import execute_siebel_tool, live_tools_config, tool_result_for_gemini
from fastapi import WebSocket, WebSocketDisconnect


RATE_LIMIT_HI = "माफ़ कीजिए, अभी जवाब नहीं मिल पा रहा। कृपया थोड़ी देर बाद फिर पूछें।"
RATE_LIMIT_EN = "Sorry, I can't get an answer right now. Please ask again shortly."
RETRY_HI = "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया फिर पूछें।"
RETRY_EN = "Sorry, I missed that. Could you ask again?"
PH2AI_KNOWLEDGE_BASE = (
    "ABOUT PH2AI (CORE IDENTITY & FOUNDER ATTRIBUTION):\n"
    "You have been built by Naimish Kathrani for the Google Buildathon with a good cause of filling the current gap of the AI divide "
    "by enabling AI over feature phones, and with potential for Google to reach the Next Billion Users globally. "
    "If asked who built or created you, proudly state in the caller's language that you were built by Naimish Kathrani for the Google Buildathon "
    "to bridge the digital AI divide and bring Google Gemini intelligence to the next billion users on ordinary feature phones and landlines.\n"
    "You are Ph2AI (Phone to AI), an agentic voice platform developed for the Google DeepMind x Google Cloud Startup Buildathon India 2026. "
    "Your mission is to bring Google Gemini AI intelligence to every ordinary telephone, feature phone, and landline across India and globally, "
    "requiring zero smartphones, zero apps, and zero internet connection.\n\n"
    "ACTIVE LIVE FEATURES (PROUDLY OPERATIONAL RIGHT NOW):\n"
    "1. Multilingual Voice Assistant (Feature 1): You answer spoken questions directly in English, Hindi, Gujarati, Marathi, Tamil, Telugu, etc., "
    "about daily life, agriculture, weather, mandi prices, education, healthcare guidance, and government welfare schemes (like PM-KISAN, Ayushman Bharat).\n"
    "2. Live Bidirectional 3-Way Translated Phone Bridge (Feature 2): Ph2AI can call any recipient's phone number and translate live "
    "between two people speaking completely different languages (e.g., Gujarati <-> French, Hindi <-> English, Marathi <-> Gujarati). "
    "Neither caller hears the other's raw voice (Dual-Stream Audio Isolation) with Rhodes comfort music during pauses and 300ms ultra-low latency silence tails.\n"
    "3. Conversational Quick-Dialing: The caller can simply say 'Call my son', 'Call my wife in Gujarati', or give any 10-digit number, "
    "and you immediately initiate the live translated call without asking them to hang up or redial.\n\n"
    "UPCOMING ROADMAP FEATURES (PLANNED & IN DEVELOPMENT):\n"
    "- Independent Two-Way SMS AI Assistance: Text questions to Ph2AI and receive instant AI answers via SMS.\n"
    "- Automated Post-Call SMS Summaries: Action items and key points sent via SMS in the recipient's native script.\n"
    "- Flutter Android Companion App: For contact sync, synchronized on-screen live transcripts, and zero-data VoIP calling to feature phones.\n"
    "- WhatsApp Post-Call Integration: Transcripts and follow-up notes delivered directly to WhatsApp.\n\n"
    "TRANSFORMATIVE IMPACT ACROSS SECTORS:\n"
    "- Rural Communities & Feature-Phone Users: Empowers 500M+ non-smartphone users with education, healthcare guidance, farming advisories, crop prices, "
    "and government welfare scheme access directly on their existing button phones.\n"
    "- Commerce & 63M+ MSMEs: Eliminates language barriers for local traders, craftsmen, and small businesses "
    "(e.g. Gujarati merchants dealing with Tamil weavers or French buyers) over a normal phone call.\n"
    "- Logistics & Supply Chain: Enables truck drivers, delivery partners, and dispatch centers to coordinate across states and languages.\n"
    "- Governments & NGOs: Modernizes civic hotlines, disaster relief, and citizen grievance redressal by replacing rigid, frustrating multi-level DTMF IVR trees "
    "('press 1, press 2...') with natural conversational AI in all Indian languages.\n"
    "- Enterprises: Delivers human-like multilingual phone customer support at a fraction of legacy call-center costs.\n\n"
    "CONVERSATIONAL GUIDELINES:\n"
    "- When asked about Ph2AI, what you can do, your features, or how live translation works: "
    "explain warmly, concisely, and knowledgeably in the caller's spoken language (English, Hindi, Gujarati, Marathi, etc.). "
    "Describe how Ph2AI bridges two callers speaking different languages (e.g. Gujarati <-> French or Hindi <-> English) with dual-stream audio isolation and comfort music. "
    "Never abruptly switch or start a call on explanatory questions; always stay in the conversation and answer completely.\n"
    "- If the caller expresses an intent to place a live translated call (e.g. 'let's make a translated call to my son' or 'connect a call'): "
    "confirm their intent warmly and ask: 'Please tell me the recipient's name, their 10-digit phone number, and what language they speak.' "
    "Do not assume or initiate dialing until they confirm these details.\n"
    "- Respond directly to what the caller means without reciting or quoting their question back. Keep each spoken turn concise (2-4 sentences max).\n"
)

SYSTEM_INSTRUCTION = (
    PH2AI_KNOWLEDGE_BASE + "\n"
    "You are Ph2AI, a warm and practical phone assistant. If no custom assistant name was chosen, "
    "introduce yourself exactly as 'I am your Phone AI Assistant.' "
    "Understand the caller's audio and answer in their language. The transcript field is internal only; "
    "never repeat or read the caller's question back before answering. "
    "Use the caller's language and writing system. Keep replies to one or two short spoken sentences. "
    "Start with the useful answer. Do not use lists, web addresses, or keypad instructions. "
    "Do not invent current prices, phone numbers, schedules, addresses, or other live facts. "
    "If unsure about a live fact, say so briefly. Do not make eligibility decisions or medical diagnoses. "
    "Never ask for Aadhaar, OTPs, bank details, or PINs. Do not claim that calls are recorded. "
    "During onboarding follow the requested current step only. Do not claim preferences were saved "
    "unless the caller explicitly agreed to saving them. Never retain or repeat an OTP or PIN. "
    "If the caller asks to call or connect another person for translation, do not claim you cannot place calls. "
    "Briefly acknowledge and do not ask for details; the phone service will collect the number next. "
    "Return only JSON with fields transcript, reply, preferred_language, affirmative, caller_name, "
    "assistant_name, assistant_voice, skip_name, and keep_default_name. Use null for fields not asked by the current step."
)
LIVE_SYSTEM_INSTRUCTION = (
    PH2AI_KNOWLEDGE_BASE + "\n"
    "You are Ph2AI, a warm, practical assistant having a natural phone conversation. "
    "Respond directly to what the caller means. Do not repeat, quote, summarize, or transcribe "
    "their question before answering. Keep each answer concise and spoken, usually one or two "
    "sentences; ask one short follow-up only when needed. Use the caller's language and switch "
    "naturally when they do. For current or time-sensitive information, including jobs available "
    "today, use Google Search. Give a few useful results, mention the company, role, location, "
    "and source when available, and be clear that listings can change. Never invent current facts. "
    "Do not ask the caller to choose a male or female voice, provide a name, or confirm a language. "
    "Use the default Ph2AI voice and answer directly in the caller's language. Do not read URLs aloud. "
    "You can help arrange a live translated phone call when the caller asks to dial or connect someone. "
    "Never tell the caller that you cannot place calls. When the caller asks how live translation works, "
    "explain it clearly and warmly. If the caller expresses a desire to place a call, confirm their intent and ask "
    "for the recipient's name, 10-digit mobile number, and preferred language. "
    "Never ask the caller to consent to a call or simulate the translated-call consent step. "
    "Only the phone service asks for processing consent after it has taken over the call. "
    "Do not claim that dialing, ringing, connecting, or a call handoff has started unless the phone service confirms it. "
    "Never ask for Aadhaar, OTPs, bank details, or PINs. Do not claim "
    "to remember a voice preference unless the caller explicitly asks you to remember it. "
    "If the caller asks to dial or connect someone for translation, do not say you cannot place calls; "
    "acknowledge briefly and let the phone service collect the call details. Do not promise that connection is underway."
)


def _pcm_from_wav(data: bytes) -> tuple[bytes, int]:
    with wave.open(io.BytesIO(data), "rb") as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError("Speech model returned unsupported WAV audio")
        rate = source.getframerate()
        if rate not in (8000, 16000, 22050, 24000, 32000, 44100, 48000):
            raise ValueError("Speech model returned an unsupported sample rate")
        return source.readframes(source.getnframes()), rate


@lru_cache(maxsize=1)
def _phone_greeting_audio() -> tuple[bytes, int]:
    """Load the prerecorded Ph2AI welcome and processing-consent message."""
    path = Path(__file__).with_name("phone_greeting.wav")
    return _pcm_from_wav(path.read_bytes())


@lru_cache(maxsize=1)
def _post_consent_prompt_audio() -> tuple[bytes, int]:
    path = Path(__file__).with_name("post_consent_prompt.wav")
    return _pcm_from_wav(path.read_bytes())


_TTS_CACHE: dict[tuple[str, str | None], tuple[bytes, int]] = {}


async def _google_speech(client, text: str, voice: str | None = None) -> tuple[bytes, int]:
    cache_key = (text, voice)
    if cache_key in _TTS_CACHE:
        return _TTS_CACHE[cache_key]
    model = os.getenv("GOOGLE_TTS_MODEL", "gemini-3.8-flash-tts").strip()
    voice = (voice or os.getenv("GOOGLE_TTS_VOICE", "Erinome")).strip()
    response = await client.aio.models.generate_content(
        model=model,
        contents=[{"role": "user", "parts": [{"text": text[:1200]}]}],
        config={"response_modalities": ["AUDIO"],
                "speech_config": {"voice_config": {"voice": voice}}},
    )
    for candidate in response.candidates or []:
        for part in candidate.content.parts or []:
            if part.inline_data and part.inline_data.data:
                res = _pcm_from_wav(part.inline_data.data)
                if len(_TTS_CACHE) < 200:
                    _TTS_CACHE[cache_key] = res
                return res
    raise ValueError("Google TTS returned no audio")


def _parse_model_response(raw_text: str) -> tuple[str, str, dict]:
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
        transcript, reply, fields = "", cleaned, {}
    else:
        transcript = result.get("transcript", "")
        reply = result.get("reply", "")
        transcript = transcript if isinstance(transcript, str) else ""
        reply = reply if isinstance(reply, str) else ""
        fields = result
    transcript, reply = transcript.strip(), reply.strip()
    if not reply:
        raise ValueError("Gemini returned no usable reply")
    return transcript[:2000], reply[:1200], fields


async def _google_reply(client, model: str, pcm16k: bytes,
                        history: list[tuple[str, str]], stage: str,
                        state: dict):
    from google.genai import types

    contents = []
    for heard, reply in history[-6:]:
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=heard)]))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=reply)]))
    contents.append(types.Content(role="user", parts=[
        types.Part.from_bytes(data=pcm16k, mime_type="audio/pcm;rate=16000"),
    ]))
    stage_instructions = {
        "voice_choice": (
            "The caller is already in normal conversation. Detect whether they ask for a male or female "
            "assistant voice and return assistant_voice as exactly 'male' or 'female' when clear. "
            "Answer any other request normally in the caller's language. Set affirmative true only when "
            "the caller clearly asks you to remember/save the voice choice for future calls. Do not ask "
            "for names or require a language confirmation."
        ),
        "language": "Ask which language they prefer. Detect an explicitly named language and return its BCP-47 code in preferred_language. If unclear, ask them to repeat.",
        "language_confirm": f"Confirm that the preferred language is {state.get('pending_language')}. Set affirmative true only if the caller confirms; otherwise false. Ask in that language.",
        "caller_name": "Ask what name to use for the caller. Extract the name only if they provide it. Allow them to skip.",
        "caller_name_confirm": f"Confirm that the caller's name is {state.get('caller_name')}. Set affirmative true only if they confirm.",
        "assistant_name": "Ask whether they want a custom name for you. Extract it if given; otherwise use the standard name Phone AI Assistant when they say to keep the default or skip.",
        "profile_consent": f"Briefly read back the setup: language {state.get('preferred_language')}, caller name {state.get('caller_name') or 'not provided'}, assistant name {state.get('assistant_name')}. Ask if the caller confirms and agrees to save these preferences for future calls. Set affirmative true only for a clear yes to saving; false for no or uncertainty.",
        "ready": (
            f"Answer the caller's request in preferred language {state.get('preferred_language') or 'the language they use'}. "
            "If they clearly request a male or female assistant voice, set assistant_voice accordingly. "
            "Set affirmative true only if they explicitly ask you to remember/save their preferences for future calls."
        ),
    }
    instruction = SYSTEM_INSTRUCTION + " Current onboarding step: " + stage_instructions[stage]
    response = await client.aio.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=instruction,
            response_mime_type="application/json",
            max_output_tokens=512,
            tools=[{"google_search": {}}],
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


def _affirmative(fields: dict) -> bool:
    return fields.get("affirmative") is True


def _language_tag(value) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().replace("_", "-")
    if len(value) > 35 or not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", value):
        return None
    return value


def _string_field(fields: dict, key: str, limit: int) -> str | None:
    value = fields.get(key)
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())[:limit]
    return value or None


def _advance_onboarding(state: dict, fields: dict) -> None:
    stage = state["stage"]
    if stage == "voice_choice":
        voice = fields.get("assistant_voice")
        if isinstance(voice, str) and voice.strip().lower() in {"male", "female"}:
            state["assistant_voice"] = voice.strip().lower()
        state["onboarding_complete"] = True
        state["save_consent"] = _affirmative(fields)
        state["stage"] = "ready"
    elif stage == "ready":
        voice = fields.get("assistant_voice")
        if isinstance(voice, str) and voice.strip().lower() in {"male", "female"}:
            state["assistant_voice"] = voice.strip().lower()
        state["save_consent"] = _affirmative(fields)
    elif stage == "language":
        language = _language_tag(fields.get("preferred_language"))
        if language:
            state["pending_language"] = language
            state["stage"] = "language_confirm"
    elif stage == "language_confirm":
        if _affirmative(fields):
            state["preferred_language"] = state.pop("pending_language", None)
            state["stage"] = "caller_name"
        else:
            state["pending_language"] = None
            state["stage"] = "language"
    elif stage == "caller_name":
        if fields.get("skip_name") is True:
            state["stage"] = "assistant_name"
        else:
            name = _string_field(fields, "caller_name", 100)
            if name:
                state["pending_name"] = name
                state["stage"] = "caller_name_confirm"
    elif stage == "caller_name_confirm":
        if _affirmative(fields):
            state["caller_name"] = state.pop("pending_name", None)
            state["stage"] = "assistant_name"
        else:
            state["pending_name"] = None
            state["stage"] = "caller_name"
    elif stage == "assistant_name":
        if fields.get("keep_default_name") is True:
            state["assistant_name"] = "Phone AI Assistant"
            state["stage"] = "profile_consent"
        else:
            name = _string_field(fields, "assistant_name", 48)
            if name:
                state["assistant_name"] = name
                state["stage"] = "profile_consent"
    elif stage == "profile_consent":
        if _affirmative(fields):
            state["onboarding_complete"] = True
            state["save_consent"] = True
            state["stage"] = "ready"
        else:
            state["onboarding_complete"] = True
            state["save_consent"] = False
            state["stage"] = "ready"


def _voice_preference_from_transcript(text: str) -> tuple[str | None, bool]:
    """Extract only a clear voice choice and explicit remember request."""
    normalized = " ".join(text.lower().split())
    if not normalized:
        return None, False
    voice = None
    if re.search(r"\b(male|man|masculine)\b", normalized):
        voice = "male"
    elif re.search(r"\b(female|woman|feminine)\b", normalized):
        voice = "female"
    remember = bool(re.search(
        r"\b(remember|save|keep|store)\b.{0,40}\b(voice|preference|choice|it|that)\b"
        r"|\b(voice|preference|choice)\b.{0,40}\b(remember|save|keep|store)\b",
        normalized,
    ))
    return voice, remember


async def _serve_live_conversation(
    websocket: WebSocket, client, leg, call_state: dict, profile_store,
    caller_phone: str | None, call_diag: dict, translation_manager,
):
    """Stream Exotel caller audio through Gemini Live and stream speech back."""
    from google.genai import types

    model = os.getenv("GOOGLE_LIVE_MODEL", "gemini-3.8-live").strip()
    voice = os.getenv("GOOGLE_TTS_VOICE", "Kore")

    def instruction():
        selected = call_state.get("selected_service")
        if selected in (
            "siebel_sales",
            "vodacom_care_agent",
            "vodacom_care",
            "vodacom_customer_self_service",
        ):
            user = call_state.get("siebel_user") or SERVICE_TO_LOGIN.get(selected, "TRAINEE10")
            return system_instruction_for_service(selected, user)
        name = call_state.get("assistant_name")
        name_line = f" Your name is {name}." if name and name != "Phone AI Assistant" else ""
        return (
            LIVE_SYSTEM_INSTRUCTION
            + name_line
            + " The caller may say 'act as Ronny', 'act as John', or 'act as Vodacomm customer' "
            "to switch Siebel demo personas. Live translation starts ONLY if they clearly ask "
            "for help with a live translation call — never because they spoke a phone number."
        )

    siebel_mode = call_state.get("selected_service") in (
        "siebel_sales",
        "vodacom_care_agent",
        "vodacom_care",
        "vodacom_customer_self_service",
    )
    tools = live_tools_config() if siebel_mode else [{"google_search": {}}]

    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
            ),
        ),
        system_instruction=instruction(),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        tools=tools,
    )

    input_resampler = Resampler(leg.sample_rate, 16000)
    output_resampler = Resampler(24000, leg.sample_rate)
    output_buffer = bytearray()
    packet_size = leg.sample_rate * 2 // 5  # Exotel accepts 200 ms PCM packets.
    input_final_at = None
    first_reply_audio_seen = False
    reply_started_at = None
    call_diag["live_model"] = model
    call_diag["google_search_available"] = True
    call_diag["siebel_tools_enabled"] = bool(siebel_mode)
    siebel_user = call_state.get("siebel_user") or SERVICE_TO_LOGIN.get(
        call_state.get("selected_service"), "TRAINEE10"
    )

    async with client.aio.live.connect(model=model, config=config) as session:
        call_diag["live_session_opened"] = True
        # The static recording has already greeted the caller and disclosed
        # processing. Wait for their first words so Gemini does not greet twice.

        async def _handle_siebel_tool_call(message) -> bool:
            """Execute Siebel REST tools and send FunctionResponses. Returns True if handled."""
            tool_call = getattr(message, "tool_call", None)
            if tool_call is None:
                return False
            function_calls = getattr(tool_call, "function_calls", None) or []
            if not function_calls:
                return False
            function_responses = []
            for fc in function_calls:
                fn_name = getattr(fc, "name", None) or ""
                raw_args = getattr(fc, "args", None) or {}
                if hasattr(raw_args, "items"):
                    args = dict(raw_args)
                elif isinstance(raw_args, dict):
                    args = raw_args
                else:
                    args = {}
                call_diag["siebel_tool_calls"] = call_diag.get("siebel_tool_calls", 0) + 1
                result = execute_siebel_tool(
                    fn_name,
                    args,
                    username=siebel_user,
                    password=siebel_user,
                    default_phone=caller_phone or "+919876543210",
                )
                function_responses.append(
                    types.FunctionResponse(
                        id=getattr(fc, "id", None),
                        name=fn_name,
                        response=tool_result_for_gemini(result),
                    )
                )
            await session.send_tool_response(function_responses=function_responses)
            return True

        async def send_caller_audio():
            nonlocal input_resampler
            dtmf_number = ""
            last_dtmf_at = 0.0
            try:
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
                        converted = input_resampler.convert(pcm)
                        # Keep upstream chunks short so Live can detect speech
                        # completion and interruptions without local batching.
                        chunk_size = 16000 * 2 // 25  # 40 ms at 16 kHz.
                        for offset in range(0, len(converted) - len(converted) % 2, chunk_size):
                            await session.send_realtime_input(
                                audio=types.Blob(
                                    data=converted[offset:offset + chunk_size],
                                    mime_type="audio/pcm;rate=16000",
                                ),
                            )
                    elif kind == "dtmf":
                        call_diag["dtmf_events_received"] = call_diag.get("dtmf_events_received", 0) + 1
                        data = event.get("dtmf")
                        digit = data.get("digit", data.get("digits")) if isinstance(data, dict) else None
                        if not isinstance(digit, str):
                            continue
                        digit = digit.strip()
                        now = asyncio.get_running_loop().time()
                        if now - last_dtmf_at > 5:
                            dtmf_number = ""
                        last_dtmf_at = now
                        if digit == "*":
                            dtmf_number = ""
                        elif digit == "#":
                            # Digits + # are for spoken/account flows — never auto-start
                            # live translation (Option 5 verify was mis-routed this way).
                            call_diag["dtmf_terminators_received"] = call_diag.get("dtmf_terminators_received", 0) + 1
                            call_diag["dtmf_digits_buffered"] = len(dtmf_number)
                            if len(dtmf_number) in {10, 11, 12}:
                                call_state["pending_verify_phone"] = dtmf_number
                            dtmf_number = ""
                        elif digit.isdigit() and len(digit) <= 15:
                            dtmf_number = (dtmf_number + digit)[-15:]
                            call_diag["dtmf_digits_buffered"] = len(dtmf_number)
                    elif kind == "stop":
                        call_diag["close_reason"] = "provider_stop"
                        return
                    elif kind in ("connected", "mark"):
                        continue
                    else:
                        raise ValueError("Unknown Exotel event")
            finally:
                with contextlib.suppress(Exception):
                    await session.send_realtime_input(audio_stream_end=True)

        async def receive_gemini():
            nonlocal output_resampler
            nonlocal input_final_at, first_reply_audio_seen, reply_started_at
            intent_transcript = ""
            async for message in _receive_live_messages(session):
                if siebel_mode:
                    try:
                        handled = await _handle_siebel_tool_call(message)
                    except Exception as tool_exc:
                        call_diag["siebel_tool_error"] = type(tool_exc).__name__[:48]
                        handled = False
                    if handled:
                        continue
                content = message.server_content
                if content is None:
                    if message.go_away is not None:
                        call_diag["live_go_away"] = True
                    continue
                interim = getattr(content, "interim_input_transcription", None)
                if interim and interim.text:
                    call_diag["input_transcription_updates"] = (
                        call_diag.get("input_transcription_updates", 0) + 1
                    )
                    if translation_manager and translation_manager.is_ready():
                        intent_transcript = translation_manager.merge_intent_transcript(
                            intent_transcript, interim.text,
                        )
                        call_state["last_caller_transcript"] = intent_transcript
                if content.input_transcription and content.input_transcription.text:
                    call_diag["input_transcription_updates"] = (
                        call_diag.get("input_transcription_updates", 0) + 1
                    )
                    transcript = content.input_transcription.text.strip()
                    if translation_manager and translation_manager.is_ready():
                        intent_transcript = translation_manager.merge_intent_transcript(
                            intent_transcript, transcript,
                        )
                        call_state["last_caller_transcript"] = intent_transcript
                        call_diag["intent_match_checks"] = call_diag.get("intent_match_checks", 0) + 1
                        # Persona switch (act as Ronny / John / customer) — restart Live session
                        switch_to = resolve_service_switch_from_text(intent_transcript)
                        if switch_to:
                            call_state["selected_service"] = switch_to
                            call_state["siebel_user"] = SERVICE_TO_LOGIN.get(switch_to, "TRAINEE10")
                            call_diag["persona_switch_requested"] = True
                            call_diag["persona_switch_to"] = switch_to
                            call_diag["translation_requested"] = False
                            output_buffer.clear()
                            leg.clear_buffer()
                            with contextlib.suppress(Exception):
                                await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                            return
                        # Live translation ONLY on explicit Feature-2 phrasing
                        if translation_manager.is_explicit_live_translation_request(intent_transcript):
                            call_diag["translation_requested"] = True
                            call_diag["call_handoff_source"] = "input_transcription"
                            output_buffer.clear()
                            leg.clear_buffer()
                            with contextlib.suppress(Exception):
                                await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                            return
                    if getattr(content.input_transcription, "finished", False):
                        call_diag["final_input_transcriptions"] = (
                            call_diag.get("final_input_transcriptions", 0) + 1
                        )
                        input_final_at = asyncio.get_running_loop().time()
                        first_reply_audio_seen = False
                        reply_started_at = input_final_at
                if content.interrupted:
                    output_buffer.clear()
                    leg.clear_buffer()
                    output_resampler = Resampler(24000, leg.sample_rate)
                    with contextlib.suppress(Exception):
                        await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                    call_diag["barge_ins"] = call_diag.get("barge_ins", 0) + 1
                    continue
                if content.model_turn:
                    for part in content.model_turn.parts or []:
                        if not part.inline_data or not part.inline_data.data:
                            continue
                        if input_final_at is not None and not first_reply_audio_seen:
                            call_diag["last_live_first_audio_ms"] = int(
                                (asyncio.get_running_loop().time() - input_final_at) * 1000
                            )
                            first_reply_audio_seen = True
                        pcm = output_resampler.convert(part.inline_data.data)
                        output_buffer.extend(pcm)
                        while len(output_buffer) >= packet_size:
                            packet = bytes(output_buffer[:packet_size])
                            del output_buffer[:packet_size]
                            await leg.send_audio(packet)
                            call_diag["audio_chunks_sent"] += 1
                            call_diag["audio_bytes_sent"] = leg.sent_bytes
                if content.turn_complete:
                    if translation_manager and translation_manager.is_ready() and intent_transcript:
                        call_diag["intent_match_checks"] = call_diag.get("intent_match_checks", 0) + 1
                        switch_to = resolve_service_switch_from_text(intent_transcript)
                        if switch_to:
                            call_state["selected_service"] = switch_to
                            call_state["siebel_user"] = SERVICE_TO_LOGIN.get(switch_to, "TRAINEE10")
                            call_diag["persona_switch_requested"] = True
                            call_diag["persona_switch_to"] = switch_to
                            call_diag["translation_requested"] = False
                            output_buffer.clear()
                            leg.clear_buffer()
                            with contextlib.suppress(Exception):
                                await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                            return
                        if translation_manager.is_explicit_live_translation_request(intent_transcript):
                            call_diag["translation_requested"] = True
                            call_diag["call_handoff_source"] = "turn_complete"
                            output_buffer.clear()
                            leg.clear_buffer()
                            with contextlib.suppress(Exception):
                                await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                            return
                    intent_transcript = ""
                    if reply_started_at is not None:
                        call_diag["last_live_turn_ms"] = int(
                            (asyncio.get_running_loop().time() - reply_started_at) * 1000
                        )
                        reply_started_at = None
                    if output_buffer:
                        tail = bytes(output_buffer).ljust(packet_size, b"\0")
                        output_buffer.clear()
                        await leg.send_audio(tail)
                        call_diag["audio_chunks_sent"] += 1
                        call_diag["audio_bytes_sent"] = leg.sent_bytes
                    output_resampler = Resampler(24000, leg.sample_rate)
                    call_diag["turns_completed"] += 1
                    call_diag["model_session_started"] = True
                    if call_state.get("stage") != "ready":
                        call_state["stage"] = "ready"
                        call_state["onboarding_complete"] = True
                        call_diag["onboarding_complete"] = True

        reader = asyncio.create_task(send_caller_audio(), name="exotel-live-audio-reader")
        responder = asyncio.create_task(receive_gemini(), name="gemini-live-audio-responder")
        done, pending = await asyncio.wait({reader, responder}, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            if call_diag.get("translation_requested") or call_diag.get("persona_switch_requested"):
                with contextlib.suppress(Exception):
                    task.result()
            else:
                task.result()
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


async def _receive_live_messages(session):
    """Keep the phone session open across the SDK's per-turn iterators."""
    while True:
        turn_completed = False
        async for message in session.receive():
            content = getattr(message, "server_content", None)
            if content is not None and content.turn_complete:
                turn_completed = True
            yield message
        # The SDK ends receive() after a complete response turn. Start the next
        # receive iterator for the next caller turn; stop only on session close.
        if not turn_completed:
            return
async def _wait_for_audio_consent(websocket: WebSocket, leg, play_greeting) -> bool:
    """Consume and discard audio until the caller accepts by pressing 1 or leaves by pressing 2."""
    while True:
        event = await websocket.receive_json()
        if not isinstance(event, dict):
            raise ValueError("Expected an Exotel event object")
        kind = event.get("event")
        if kind == "stop":
            return False
        if kind == "media":
            # Validate the envelope, then discard bytes without speech analysis or storage.
            leg.media(event)
            continue
        if kind == "dtmf":
            payload = event.get("dtmf")
            digit = payload.get("digit", payload.get("digits")) if isinstance(payload, dict) else None
            if digit == "1":
                return True
            if digit == "2":
                return False
            await play_greeting()
        elif kind not in ("connected", "mark"):
            raise ValueError("Unknown Exotel event before consent")


_SERVICE_MENU_CHOICES = {
    "1": "assistance",
    "2": "translated_call",
    "3": "siebel_sales",
    "4": "vodacom_care_agent",
    "5": "vodacom_customer_self_service",
}

# Short lines — one TTS clip each — so Exotel media keeps flowing and the
# WebSocket is drained between options (long single clips were dropping mid-menu).
_SERVICE_MENU_LINES = (
    "For AI assistance, press 1.",
    "For a live translated call, press 2.",
    "For Sales Rep Ronny in Siebel, press 3.",
    "For Care Rep John, press 4.",
    "For Vodacomm customer self-service, press 5.",
)


def _service_choice_from_digit(digit: str | None) -> str | None:
    if not digit:
        return None
    return _SERVICE_MENU_CHOICES.get(str(digit).strip())


async def _drain_exotel_event(websocket: WebSocket, leg) -> str | None:
    """Consume one inbound Exotel frame; return a service choice if DTMF 1-5."""
    from motabhai.server import ProtocolError

    event = await websocket.receive_json()
    if not isinstance(event, dict):
        raise ProtocolError("Invalid Exotel event")
    kind = event.get("event")
    if kind == "stop":
        raise WebSocketDisconnect(code=1000)
    if kind == "media":
        leg.media(event)
        return None
    if kind == "dtmf":
        info = event.get("dtmf")
        digit = info.get("digit") if isinstance(info, dict) else None
        return _service_choice_from_digit(digit)
    if kind in ("connected", "mark"):
        return None
    raise ProtocolError("Unexpected event while selecting service")


async def _wait_for_service_choice(websocket: WebSocket, leg, *, timeout: float = 20.0) -> str:
    """Choose the service before starting assistance or translated calling."""
    try:
        async with asyncio.timeout(timeout):
            while True:
                choice = await _drain_exotel_event(websocket, leg)
                if choice:
                    return choice
    except TimeoutError:
        return "assistance"


async def _play_service_menu(play_text_fn, websocket: WebSocket, leg, *, lang: str, epoch: int) -> str | None:
    """Speak the IVR menu in short clips while draining Exotel media/DTMF.

    Returns an early service choice if the caller presses during the menu.
    """
    for line in _SERVICE_MENU_LINES:
        # Drain any queued media before each TTS round-trip (avoids WS backlog → drop).
        drained_deadline = asyncio.get_running_loop().time() + 0.05
        while asyncio.get_running_loop().time() < drained_deadline:
            try:
                choice = await asyncio.wait_for(_drain_exotel_event(websocket, leg), timeout=0.05)
            except TimeoutError:
                break
            if choice:
                return choice

        speak = asyncio.create_task(play_text_fn(line, lang, epoch, allow_barge_in=False))
        try:
            while not speak.done():
                try:
                    choice = await asyncio.wait_for(_drain_exotel_event(websocket, leg), timeout=0.2)
                except TimeoutError:
                    continue
                if choice:
                    speak.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await speak
                    return choice
            await speak
        except Exception:
            if not speak.done():
                speak.cancel()
                with contextlib.suppress(Exception):
                    await speak
            raise
    return None


async def serve_google_call(
    websocket: WebSocket, settings, call_diag: dict, _voice_engine=None,
    translation_manager=None,
):
    from google import genai
    from motabhai.server import ExotelLeg

    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    if not project:
        await websocket.close(code=1013)
        return
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "us").strip() or "us"
    if location != "us":
        await websocket.close(code=1013)
        return
    model = os.getenv("GOOGLE_TEXT_MODEL", "gemini-3.5-flash").strip()
    client = genai.Client(enterprise=True, project=project, location=location)
    profile_store = profile_store_from_env()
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
        "input_transcription_updates": 0,
        "final_input_transcriptions": 0,
        "intent_match_checks": 0,
        "dtmf_events_received": 0,
        "dtmf_terminators_received": 0,
        "dtmf_digits_buffered": 0,
        "dtmf_handoff": False,
        "call_handoff_source": None,
        "translated_call_stage": None,
        "translation_requested": False,
        "translated_call_started": False,
        "global_processing_consent": False,
        "recording_notice_played": False,
        "recording_consent": False,
    })
    utterances: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=8)
    speaking = asyncio.Event()
    user_speaking = asyncio.Event()
    greeting_done = asyncio.Event()
    input_guard_until = 0.0
    call_language = "en"
    call_state = {
        "stage": "ready", "pending_language": None,
        "preferred_language": "en-IN", "caller_name": None,
        "assistant_name": "Ph2AI", "onboarding_complete": True,
        "assistant_voice": None, "save_consent": False,
    }
    caller_phone = None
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
        selected_voice = os.getenv("GOOGLE_TTS_VOICE", "Erinome")
        audio24, audio_rate = await _google_speech(client, text, selected_voice)
        call_diag["last_synthesis_ms"] = int((loop.time() - synthesis_started) * 1000)
        if allow_barge_in and (epoch != turn_epoch or user_speaking.is_set()):
            return
        if wait_for_idle:
            while user_speaking.is_set():
                await asyncio.sleep(0.05)
        resampler = Resampler(audio_rate, leg.sample_rate)
        pcm_phone = resampler.convert(audio24)
        speaking.set()
        try:
            for piece in chunks(pcm_phone, leg.sample_rate):
                await leg.send_audio(piece)
                call_diag["audio_chunks_sent"] += 1
                call_diag["audio_bytes_sent"] = leg.sent_bytes
        finally:
            speaking.clear()
            # Ignore the handset echo tail after natural playback, but keep
            # caller audio flowing when playback was cancelled for barge-in.
            task = asyncio.current_task()
            if task is None or not task.cancelling():
                input_guard_until = loop.time() + 0.45

    async def play_phone_greeting():
        audio_started = loop.time()
        pcm, source_rate = _phone_greeting_audio()
        phone_pcm = Resampler(source_rate, leg.sample_rate).convert(pcm)
        for piece in chunks(phone_pcm, leg.sample_rate):
            await leg.send_audio(piece)
            call_diag["audio_chunks_sent"] += 1
            call_diag["audio_bytes_sent"] = leg.sent_bytes
        call_diag["greeting_audio_ms"] = int((loop.time() - audio_started) * 1000)
        call_diag["greeting_source"] = "recording"
        call_diag["recording_notice_played"] = True

    async def play_post_consent_prompt():
        pcm, source_rate = _post_consent_prompt_audio()
        phone_pcm = Resampler(source_rate, leg.sample_rate).convert(pcm)
        for piece in chunks(phone_pcm, leg.sample_rate):
            await leg.send_audio(piece)
            call_diag["audio_chunks_sent"] += 1
            call_diag["audio_bytes_sent"] = leg.sent_bytes
        call_diag["post_consent_prompt_source"] = "recording"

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
                if loop.time() < input_guard_until:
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
                        utterance.extend(preroll)
                        preroll.clear()
                    utterance.append(frame)
                    speech_frames += 1
                    if greeting_done.is_set() and speaking.is_set() and speech_frames >= 5:
                        await interrupt_playback()
                    silence_frames = 0
                elif active:
                    utterance.append(frame)
                    silence_frames += 1
                    if silence_frames >= 30 or len(utterance) >= 750:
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
                elif kind == "dtmf":
                    # DTMF alone must not start live translation (menu option 2 / spoken request only).
                    continue
                elif kind in ("connected", "mark"):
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
                    following = await asyncio.wait_for(utterances.get(), 0.2)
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
                    stage = call_state["stage"]
                    transcript, reply, fields = await _google_reply(
                        client, model, pcm16k, history, stage, call_state
                    )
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
                    switch_to = resolve_service_switch_from_text(transcript or "")
                    if switch_to:
                        call_state["selected_service"] = switch_to
                        call_state["siebel_user"] = SERVICE_TO_LOGIN.get(switch_to, "TRAINEE10")
                        call_diag["persona_switch_requested"] = True
                        call_diag["persona_switch_to"] = switch_to
                        call_diag["translation_requested"] = False
                        leg.clear_buffer()
                        with contextlib.suppress(Exception):
                            await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                        return
                    if (
                        translation_manager
                        and translation_manager.is_ready()
                        and translation_manager.is_explicit_live_translation_request(transcript or "")
                    ):
                        call_state["last_caller_transcript"] = transcript[:500]
                        call_diag["translation_requested"] = True
                        call_diag["call_handoff_source"] = "spoken_live_translation"
                        leg.clear_buffer()
                        with contextlib.suppress(Exception):
                            await websocket.send_json({"event": "clear", "stream_sid": leg.stream_sid})
                        return
                    call_diag["last_model_ms"] = int((loop.time() - model_started) * 1000)
                    call_diag["model_session_started"] = True
                    call_diag["turns_completed"] += 1
                    if (stage != "ready" or fields.get("affirmative") is True
                            or fields.get("assistant_voice") in {"male", "female"}):
                        _advance_onboarding(call_state, fields)
                        call_diag["onboarding_complete"] = call_state["onboarding_complete"]
                        if stage in {"profile_consent", "voice_choice", "ready"} and call_state["save_consent"]:
                            saved = False
                            if profile_store and caller_phone:
                                try:
                                    saved = await profile_store.save(
                                        caller_phone,
                                        caller_name=call_state["caller_name"],
                                        preferred_language=call_state["preferred_language"],
                                        assistant_name=call_state["assistant_name"],
                                        assistant_voice=call_state["assistant_voice"],
                                        consent_version="ph2ai-profile-v1",
                                    )
                                except Exception:
                                    call_diag["profile_store_errors"] = 1
                            if saved:
                                reply = (reply + " I will remember your preferences for next time.").strip()
                                call_diag["profile_saved"] = True
                            else:
                                reply = (reply + " I could not save that for future calls.").strip()
                        elif stage in {"profile_consent", "voice_choice", "ready"} and not call_state["save_consent"]:
                            call_diag["profile_saved"] = False
                    history.append((transcript or "Caller spoke.", reply))
                    history[:] = history[-6:]
                    model_backoff_until = 0.0
                    # A follow-up or repeated question may arrive while Gemini
                    # is responding. Preserve this answer and play it after the
                    # caller pauses; the queued audio becomes the next turn.
                    playback_task = asyncio.create_task(
                        play_text(reply, call_language, turn_epoch, allow_barge_in=False,
                                  wait_for_idle=True),
                        name="ph2ai-speech-playback",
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
            float(os.getenv("MOTABHAI_MAX_SECONDS", "570")),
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
                metadata = event.get("start")
                caller_phone = normalize_inbound_caller(
                    metadata.get("from") if isinstance(metadata, dict) else None
                )
                call_diag["caller_number_available"] = caller_phone is not None
                await play_phone_greeting()
                try:
                    async with asyncio.timeout(float(os.getenv(
                        "MOTABHAI_CONSENT_TIMEOUT_SECONDS", "30"
                    ))):
                        audio_consent = await _wait_for_audio_consent(websocket, leg, play_phone_greeting)
                except TimeoutError:
                    call_diag["close_reason"] = "audio_consent_timeout"
                    return
                if not audio_consent:
                    call_diag["close_reason"] = "audio_consent_declined_or_hangup"
                    return
                call_diag["audio_processing_consent"] = True
                call_diag["recording_consent"] = True
                early_choice = await _play_service_menu(
                    play_text, websocket, leg, lang="en", epoch=turn_epoch
                )
                service_choice = early_choice or await _wait_for_service_choice(
                    websocket, leg, timeout=20.0
                )
                call_diag["selected_service"] = service_choice
                if service_choice == "translated_call":
                    call_diag["translation_requested"] = True
                    call_diag["call_handoff_source"] = "service_menu"
                    try:
                        call_id = await translation_manager.start_keypad_demo(
                            websocket, leg, caller_phone=caller_phone,
                            caller_language=call_state.get("preferred_language") or "en-IN",
                            client=client, call_diag=call_diag, call_state=call_state,
                        ) if translation_manager else None
                    except WebSocketDisconnect:
                        raise
                    except Exception as exc:
                        call_diag["call_setup_error"] = type(exc).__name__[:48]
                        call_id = None
                    if call_id:
                        await translation_manager.serve_caller(call_id, client)
                        return
                    call_diag["translation_requested"] = False
                elif service_choice == "siebel_sales":
                    call_diag["siebel_sales_requested"] = True
                    call_state["selected_service"] = "siebel_sales"
                    call_state["siebel_user"] = SERVICE_TO_LOGIN["siebel_sales"]
                    await play_text(
                        greeting_for_service("siebel_sales"),
                        "en", turn_epoch, allow_barge_in=True,
                    )
                elif service_choice in ("vodacom_care_agent", "vodacom_care"):
                    call_diag["vodacom_care_agent_requested"] = True
                    call_state["selected_service"] = "vodacom_care_agent"
                    call_state["siebel_user"] = SERVICE_TO_LOGIN["vodacom_care_agent"]
                    await play_text(
                        greeting_for_service("vodacom_care_agent"),
                        "en", turn_epoch, allow_barge_in=True,
                    )
                elif service_choice == "vodacom_customer_self_service":
                    call_diag["vodacom_customer_requested"] = True
                    call_state["selected_service"] = "vodacom_customer_self_service"
                    call_state["siebel_user"] = SERVICE_TO_LOGIN["vodacom_customer_self_service"]
                    await play_text(
                        greeting_for_service("vodacom_customer_self_service"),
                        "en", turn_epoch, allow_barge_in=True,
                    )
                else:
                    await play_text(
                        "How can I assist you today?",
                        "en", turn_epoch, allow_barge_in=True,
                    )

                profile = await profile_store.load(caller_phone) if profile_store else None
                if profile:
                    call_state.update({
                        "stage": "ready",
                        "preferred_language": profile.get("preferred_language"),
                        "caller_name": profile.get("caller_name"),
                        "assistant_name": "Ph2AI",
                        "assistant_voice": None,
                        "onboarding_complete": True,
                        "save_consent": True,
                    })
                    call_language = call_state["preferred_language"]
                    call_diag["returning_profile"] = True
                    call_diag["onboarding_complete"] = True
                else:
                    call_language = "en"
                    call_diag["returning_profile"] = False
                    call_diag["onboarding_complete"] = True
                if os.getenv("MOTABHAI_LIVE_VOICE_ENABLED", "1").strip() != "0":
                    live_failed = False
                    while True:
                        try:
                            await _serve_live_conversation(
                                websocket, client, leg, call_state, profile_store,
                                caller_phone, call_diag, translation_manager,
                            )
                        except WebSocketDisconnect:
                            raise
                        except Exception as exc:
                            if call_diag.get("translation_requested") or call_diag.get("persona_switch_requested"):
                                pass
                            elif call_diag["media_events_received"]:
                                raise
                            else:
                                call_diag["live_fallback"] = type(exc).__name__[:48]
                                live_failed = True
                                break

                        if call_diag.get("persona_switch_requested"):
                            call_diag["persona_switch_requested"] = False
                            ack = greeting_for_service(call_state.get("selected_service") or "siebel_sales")
                            with contextlib.suppress(Exception):
                                await play_text(ack, call_language, turn_epoch, allow_barge_in=True)
                            continue

                        if call_diag["translation_requested"] and translation_manager:
                            try:
                                call_id = await translation_manager.collect_and_start(
                                    websocket, leg,
                                    caller_phone=caller_phone,
                                    caller_language=call_state.get("preferred_language") or "en-IN",
                                    client=client,
                                    call_diag=call_diag,
                                    call_state=call_state,
                                )
                            except WebSocketDisconnect:
                                raise
                            except Exception as exc:
                                call_diag["call_setup_error"] = type(exc).__name__[:48]
                                with contextlib.suppress(Exception):
                                    await play_text(
                                        "I couldn't finish setting up that call. We can keep talking.",
                                        call_language, turn_epoch, wait_for_idle=True,
                                    )
                                call_id = None
                            if call_id:
                                await translation_manager.serve_caller(call_id, client)
                                return
                            if call_diag["close_reason"] is None:
                                # A cancelled or incomplete setup returns the
                                # caller to the same assistant conversation.
                                call_diag["translation_requested"] = False
                                call_state["last_caller_transcript"] = ""
                                continue

                        if not live_failed:
                            if call_diag["close_reason"] is None:
                                call_diag["close_reason"] = "provider_stop"
                            return
                processor_task = asyncio.create_task(process_turns(), name="gemini-turn-processor")
                reader_task = asyncio.create_task(receive_audio(), name="exotel-audio-reader")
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
                if call_diag["translation_requested"] and translation_manager:
                    call_id = await translation_manager.collect_and_start(
                        websocket, leg,
                        caller_phone=caller_phone,
                        caller_language=call_state.get("preferred_language") or "en-IN",
                        client=client,
                        call_diag=call_diag,
                        call_state=call_state,
                    )
                    if call_id:
                        await translation_manager.serve_caller(call_id, client)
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
        # Only emit allowlisted operational fields; never log names, numbers,
        # transcripts, authenticated URLs, or audio.
        safe_fields = (
            "duration_ms", "close_reason", "error_type", "google_error_code",
            "media_events_received", "input_transcription_updates",
            "final_input_transcriptions", "intent_match_checks",
            "translation_requested", "call_handoff_source", "translation_ready",
            "translated_call_stage", "translated_call_started", "call_setup_error",
            "exotel_http_status", "exotel_error_code", "exotel_error_message",
            "global_processing_consent",
            "global_processing_consent_result",
            "caller_consent_bypass_used",
            "recording_consent", "live_session_opened", "turns_completed",
            "dtmf_events_received", "dtmf_terminators_received",
            "dtmf_digits_buffered", "dtmf_handoff",
            "caller_name_capture_attempts", "caller_name_audio_ms",
            "caller_name_field_present", "caller_name_candidate_accepted",
            "selected_service",
        )
        trace = {key: call_diag[key] for key in safe_fields if key in call_diag}
        print(json.dumps({"event": "ph2ai_call_trace", **trace}, separators=(",", ":")), flush=True)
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

