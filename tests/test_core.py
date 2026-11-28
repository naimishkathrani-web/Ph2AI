import asyncio
import base64
from pathlib import Path
import pytest
from types import SimpleNamespace
from fastapi.testclient import TestClient

from motabhai.audio import Resampler, chunks
from motabhai.bridge import BridgeRegistry
from motabhai.google_voice import (
    LIVE_SYSTEM_INSTRUCTION,
    _advance_onboarding,
    _parse_model_response,
    _phone_greeting_audio,
    _post_consent_prompt_audio,
    _receive_live_messages,
    _wait_for_service_choice,
    _voice_preference_from_transcript,
)
from motabhai.translation import TranslationCallManager, _language_tag, _normalize_spoken_number
from motabhai.profiles import normalize_e164, normalize_inbound_caller
from motabhai.profiles import CallerProfileStore
from motabhai.server import ExotelLeg, ProtocolError, Settings, create_app


class Socket:
    def __init__(self):
        self.sent = []
        self.client_state = self.application_state = "CONNECTED"
        self.closed = False

    async def send_json(self, value):
        self.sent.append(value)

    async def close(self, code=1000):
        self.closed = True


def test_audio_resampling_and_packet_chunks():
    pcm = b"\x01\x00" * 800
    converted = Resampler(8000, 16000).convert(pcm)
    assert len(converted) == 3198  # audioop preserves resampler filter state at boundaries.
    packets = list(chunks(pcm, 8000))
    assert len(packets) == 1
    assert len(packets[0]) == 3200
    with pytest.raises(ValueError):
        Resampler(8000, 16000).convert(b"\x00")


def test_prerecorded_phone_greeting_is_packaged_telephone_audio():
    pcm, rate = _phone_greeting_audio()
    assert rate == 8000
    assert len(pcm) > 0 and len(pcm) % 2 == 0
    assert 5 <= len(pcm) / (rate * 2) <= 20
    script = Path("src/motabhai/phone_greeting.txt").read_text(encoding="utf-8").casefold()
    assert "exotel records this ph2ai demo call" in script
    assert "press 1 to consent" in script
    assert "google processes audio in the united states" in script


def test_translated_call_ringback_has_on_and_off_cadence():
    class AudioLeg:
        sample_rate = 8000
        sent = None

        async def send_audio(self, pcm):
            self.sent = pcm

    leg = AudioLeg()
    asyncio.run(TranslationCallManager._send_ringback_frame(leg, 0.2))
    ringing = leg.sent
    asyncio.run(TranslationCallManager._send_ringback_frame(leg, 1.2))
    silence = leg.sent
    assert len(ringing) == len(silence) == 3200
    assert any(ringing)
    assert not any(silence)


def test_post_consent_prompt_is_packaged_telephone_audio():
    pcm, rate = _post_consent_prompt_audio()
    assert rate in {8000, 16000, 22050, 24000, 32000, 44100, 48000}
    assert len(pcm) > 0 and len(pcm) % 2 == 0
    assert 2 <= len(pcm) / (rate * 2) <= 12


def test_live_voice_prompt_skips_setup_and_question_repetition():
    assert "Do not repeat, quote, summarize, or transcribe" in LIVE_SYSTEM_INSTRUCTION
    assert "Do not ask the caller to choose a male or female voice" in LIVE_SYSTEM_INSTRUCTION
    assert "Never tell the caller that you cannot place calls" in LIVE_SYSTEM_INSTRUCTION
    assert "Do not claim that dialing, ringing, connecting" in LIVE_SYSTEM_INSTRUCTION


def test_live_call_request_handoff_catches_assistance_and_direct_dial_requests():
    assert TranslationCallManager.is_call_request("Can you help me dial any number?")
    assert TranslationCallManager.is_call_request("Help me connect with my wife")
    assert TranslationCallManager.is_call_request("My wife's number is 919110829693")
    assert TranslationCallManager.is_call_request("I want to call someone for translation")
    assert TranslationCallManager.is_call_request("I want to talk to my wife")
    assert TranslationCallManager.is_call_request("Please dial 919110829693")
    assert not TranslationCallManager.is_call_request("Can you search for jobs available today?")
    # Bare phone numbers (Option 5 verify) must not count as call/translation intent
    assert not TranslationCallManager.is_call_request("919876543210")
    assert not TranslationCallManager.is_call_request("my account number is 9876543210")


def test_explicit_live_translation_request_is_strict():
    detect = TranslationCallManager.is_explicit_live_translation_request
    assert detect("help me with live translation call")
    assert detect("I want a live translation call please")
    assert detect("start live translation")
    assert detect("help me with a translated call")
    assert not detect("919876543210")
    assert not detect("please verify my number 9876543210")
    assert not detect("how does live translation work")
    assert not detect("call my wife")


def test_translation_phone_and_language_normalization():
    assert _normalize_spoken_number("919110829693") == "+919110829693"
    assert _normalize_spoken_number("7016899689") == "+917016899689"
    assert _normalize_spoken_number("India 7016899689") == "+917016899689"
    assert _normalize_spoken_number("0917016899689") == "+917016899689"
    assert _normalize_spoken_number("02212345678") == "+912212345678"
    assert _normalize_spoken_number("912212345678") == "+912212345678"
    assert _normalize_spoken_number("0912212345678") == "+912212345678"
    assert _normalize_spoken_number("0014155550123") == "+14155550123"
    assert _language_tag("Hindi") == "hi-IN"
    assert _language_tag("fr-FR") == "fr-FR"


def test_inbound_exotel_caller_accepts_indian_trunk_prefix():
    assert normalize_inbound_caller("07016899689") == "+917016899689"
    assert normalize_inbound_caller("7016899689") == "+917016899689"
    assert normalize_inbound_caller("+919876543210") == "+919876543210"
    assert normalize_inbound_caller("unknown") is None


def test_translated_call_accepts_ten_digit_dtmf_without_plus():
    class DtmfSocket:
        def __init__(self):
            self.events = iter([
                {"event": "dtmf", "dtmf": {"digit": digit}}
                for digit in "7016899689#"
            ])

        async def receive_json(self):
            return next(self.events)

    details = asyncio.run(TranslationCallManager._collect_phone_input(
        DtmfSocket(), leg=SimpleNamespace(sample_rate=8000), client=None,
    ))
    assert details["phone_number"] == "7016899689"
    assert _normalize_spoken_number(details["phone_number"]) == "+917016899689"


def test_service_router_selects_assistance_or_translation_by_keypad():
    class DtmfSocket:
        def __init__(self, digit):
            self.events = iter([{"event": "dtmf", "dtmf": {"digit": digit}}])

        async def receive_json(self):
            return next(self.events)

    leg = SimpleNamespace(media=lambda _event: b"")
    assert asyncio.run(_wait_for_service_choice(DtmfSocket("1"), leg)) == "assistance"
    assert asyncio.run(_wait_for_service_choice(DtmfSocket("2"), leg)) == "translated_call"
    assert asyncio.run(_wait_for_service_choice(DtmfSocket("3"), leg)) == "siebel_sales"
    assert asyncio.run(_wait_for_service_choice(DtmfSocket("4"), leg)) == "vodacom_care_agent"
    assert asyncio.run(_wait_for_service_choice(DtmfSocket("5"), leg)) == "vodacom_customer_self_service"


def test_live_receiver_stays_open_across_multiple_model_turns():
    class LiveSession:
        def __init__(self):
            self.receive_calls = 0

        async def receive(self):
            self.receive_calls += 1
            if self.receive_calls <= 2:
                yield SimpleNamespace(server_content=None)
                yield SimpleNamespace(server_content=SimpleNamespace(turn_complete=True))

    async def scenario():
        session = LiveSession()
        messages = [message async for message in _receive_live_messages(session)]
        assert len(messages) == 4
        assert session.receive_calls == 3  # the third iterator signals session close

    asyncio.run(scenario())


def test_provider_audio_protocol_bounds_and_packing():
    socket = Socket()
    leg = ExotelLeg(socket, pace_audio=False)
    leg.start({"event": "start", "start": {
        "stream_sid": "stream-1",
        "media_format": {"encoding": "audio/x-raw", "sample_rate": "8 kHz", "bit_rate": 16, "channels": "mono"},
    }})
    pcm = b"\x01\x00" * 1600
    assert leg.media({"event": "media", "media": {"payload": base64.b64encode(pcm).decode()}}) == pcm
    asyncio.run(leg.send_audio(pcm))
    assert socket.sent[0]["event"] == "media"
    assert len(base64.b64decode(socket.sent[0]["media"]["payload"])) == 3200
    with pytest.raises(ProtocolError):
        leg.media({"event": "media", "media": {"payload": "%%%"}})


def test_first_call_onboarding_is_short_and_voice_save_requires_consent():
    state = {
        "stage": "voice_choice", "pending_language": None, "preferred_language": "en-IN",
        "caller_name": None, "assistant_name": "Phone AI Assistant",
        "assistant_voice": None, "onboarding_complete": False, "save_consent": False,
    }
    _advance_onboarding(state, {"assistant_voice": "female", "affirmative": False})
    assert state["assistant_voice"] == "female"
    assert state["stage"] == "ready"
    assert state["onboarding_complete"] is True
    assert state["save_consent"] is False

    state["stage"] = "voice_choice"
    _advance_onboarding(state, {"assistant_voice": "male", "affirmative": True})
    assert state["assistant_voice"] == "male"
    assert state["save_consent"] is True


def test_voice_preference_requires_a_clear_choice_and_explicit_save_request():
    assert _voice_preference_from_transcript("I want a male voice, please remember it") == ("male", True)
    assert _voice_preference_from_transcript("I need help finding a job today") == (None, False)


def test_model_response_parser_and_profile_number_normalization():
    assert _parse_model_response('```json\n{"transcript":"hello","reply":"Hi"}\n```') == (
        "hello", "Hi", {"transcript": "hello", "reply": "Hi"}
    )
    assert _parse_model_response("Plain answer")[:2] == ("", "Plain answer")
    with pytest.raises(ValueError):
        _parse_model_response('{"reply":""}')
    assert normalize_e164("+919876543210") == "+919876543210"
    assert normalize_e164("unknown") is None


def test_profile_store_includes_assistant_voice_when_consent_is_granted():
    async def scenario():
        store = CallerProfileStore("test-project")
        captured = {}
        store._save_sync = lambda phone, values: captured.update(phone=phone, values=values)
        saved = await store.save(
            "+919876543210", caller_name=None, preferred_language="en-IN",
            assistant_name="Phone AI Assistant", assistant_voice="male",
            consent_version="ph2ai-profile-v1",
        )
        assert saved is True
        assert captured["values"]["assistant_voice"] == "male"
    asyncio.run(scenario())


def test_readiness_never_claims_translation_is_enabled(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us")
    config = Settings(token="v" * 40, bridge_id="b" * 20)
    with TestClient(create_app(config)) as client:
        result = client.get("/readiness").json()
    assert result["voice_configured"] is True
    assert result["translated_calls_enabled"] is False


def test_bridge_forwards_both_directions_and_cleans_up():
    class Leg:
        sample_rate = 8000

        def __init__(self):
            self.frames = []
            self.closed = False

        async def send_audio(self, pcm):
            self.frames.append(pcm)

        async def close(self):
            self.closed = True

    async def scenario():
        registry = BridgeRegistry(pair_timeout=1)
        left, right = Leg(), Leg()
        await registry.attach("bridge-1", "A", left)
        session = await registry.attach("bridge-1", "B", right)
        await asyncio.wait_for(session.ready.wait(), 0.5)
        await session.feed("A", b"\x01\x00" * 80)
        await session.feed("B", b"\x02\x00" * 80)
        for _ in range(20):
            if left.frames and right.frames:
                break
            await asyncio.sleep(0.01)
        assert left.frames == [b"\x02\x00" * 80]
        assert right.frames == [b"\x01\x00" * 80]
        await registry.close()
        assert left.closed and right.closed

    asyncio.run(scenario())
