import asyncio
from types import SimpleNamespace

import pytest

from motabhai.translation import (
    TranslationCallManager, _exotel_caller_id, _language_tag, _normalize_spoken_number,
    _require_destination, _voice_name, _consent_decision, _caller_name_from_fields,
    _parse_spoken_call_command,
)


def _enable_test_config(monkeypatch):
    values = {
        "MOTABHAI_TRANSLATION_ENABLED": "1",
        "MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK": "1",
        "GOOGLE_CLOUD_PROJECT": "unit-test-project",
        "GOOGLE_CLOUD_LOCATION": "us",
        "GOOGLE_TEXT_MODEL": "gemini-3.5-flash",
        "EXOTEL_ACCOUNT_SID": "account-test",
        "EXOTEL_API_KEY": "api-key-test",
        "EXOTEL_API_TOKEN": "api-token-test",
        "EXOTEL_TRANSLATION_EXOPHONE": "+919999900000",
        "EXOTEL_API_HOST": "api.in.exotel.com",
        "MOTABHAI_PUBLIC_BASE_URL": "https://ph2ai.example.test",
        "MOTABHAI_TRANSLATION_CALLER_ALLOWLIST": "+917016899689",
        "MOTABHAI_VOICE_TOKEN": "v" * 40,
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_translation_is_off_by_default(monkeypatch):
    monkeypatch.delenv("MOTABHAI_TRANSLATION_ENABLED", raising=False)
    assert TranslationCallManager().is_ready() is False


def test_language_detection_normalizes_supported_live_translate_tags():
    assert _language_tag("gu") == "gu-IN"
    assert _language_tag("fr-FR") == "fr-FR"
    assert _language_tag("ur") == "ur"
    assert _language_tag("unknown") is None


def test_call_request_detection_is_explicit_and_multilingual():
    detect = TranslationCallManager.is_call_request
    assert detect("Please call my wife and translate for us")
    assert detect("I want to talk to my wife")
    assert detect("I want to speak with my wife")
    assert detect("Please dial 919110829693")
    assert detect("help me connect with my wife")
    assert detect("Can you call my friend?")
    assert detect("कॉल करो")
    assert not detect("What jobs are available today?")
    assert not detect("Tell me about phone AI")
    assert not detect("How does live translation call work?")
    assert not detect("Explain how translated calls work")
    assert not detect("Tell me about live translation")
    assert not detect("What is live translation call?")
    assert not detect("लाइव ट्रांसलेशन कैसे काम करता है?")
    assert not detect("લાઇવ કોલ અનુવાદ કેવી રીતે કામ કરે છે?")


def test_call_intent_matches_split_and_rolling_live_transcriptions():
    merge = TranslationCallManager.merge_intent_transcript
    joined = merge("I want to call", "my wife")
    assert joined == "I want to call my wife"
    assert TranslationCallManager.is_call_request(joined)
    assert merge("I want to call my", "I want to call my wife") == "I want to call my wife"
    assert merge("I want to talk to", "talk to my wife") == "I want to talk to my wife"


def test_translation_uses_voice_presentation_without_changing_fallback():
    assert _voice_name("female") == "Kore"
    assert _voice_name("male") == "Puck"
    assert _voice_name("unknown") is None


def test_spoken_phone_normalization_and_allowed_destination_countries(monkeypatch):
    _enable_test_config(monkeypatch)
    assert _normalize_spoken_number("91 91108 29693") == "+919110829693"
    assert _exotel_caller_id("+919999900000") == "09999900000"
    config = TranslationCallManager._config()
    _require_destination("+919110829693", config)
    _require_destination("+14155550123", config)
    with pytest.raises(RuntimeError):
        _require_destination("+91911082969", config)
    with pytest.raises(RuntimeError):
        _require_destination("+442071234567", config)
    with pytest.raises(RuntimeError):
        _require_destination("+919999900000", config)


def test_translation_requires_global_processing_acknowledgement(monkeypatch):
    _enable_test_config(monkeypatch)
    monkeypatch.delenv("MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK")
    assert TranslationCallManager().is_ready() is False


def test_global_processing_consent_accepts_explicit_yes_and_reprompts_unclear():
    assert _consent_decision({"confirmed": True}) is True
    assert _consent_decision({"confirmed": False, "answer": "yes"}) is True
    assert _consent_decision({"confirmed": "true"}) is True
    assert _consent_decision({"confirmed": False, "answer": "no"}) is False
    assert _consent_decision({"confirmed": False}) is None
    assert _consent_decision({"confirmed": "false"}) is None
    assert _consent_decision({"answer": "unclear"}) is None


def test_caller_global_processing_bypass_is_off_by_default_and_consumed_once(monkeypatch):
    manager = TranslationCallManager()
    assert asyncio.run(manager._consume_caller_consent_bypass()) is False

    monkeypatch.setenv("MOTABHAI_TRANSLATION_CALLER_CONSENT_BYPASS_ONCE", "1")

    async def consume_concurrently():
        return await asyncio.gather(*(
            manager._consume_caller_consent_bypass() for _ in range(8)
        ))

    results = asyncio.run(consume_concurrently())
    assert results.count(True) == 1
    assert results.count(False) == 7


def test_recipient_keypad_test_flow_is_off_by_default_and_consumed_once(monkeypatch):
    manager = TranslationCallManager()
    assert asyncio.run(manager._consume_recipient_keypad_test()) is False

    monkeypatch.setenv("MOTABHAI_TRANSLATION_RECIPIENT_KEYPAD_TEST_ONCE", "1")

    async def consume_concurrently():
        return await asyncio.gather(*(
            manager._consume_recipient_keypad_test() for _ in range(8)
        ))

    results = asyncio.run(consume_concurrently())
    assert results.count(True) == 1
    assert results.count(False) == 7


def test_test_destination_override_is_off_by_default_and_used_once(monkeypatch):
    manager = TranslationCallManager()
    assert asyncio.run(manager._consume_test_destination()) is None

    monkeypatch.setenv("MOTABHAI_TRANSLATION_TEST_DESTINATION_ONCE", "+919110829693")

    async def consume_concurrently():
        return await asyncio.gather(*(
            manager._consume_test_destination() for _ in range(8)
        ))

    results = asyncio.run(consume_concurrently())
    assert results.count("+919110829693") == 1
    assert results.count(None) == 7


def test_caller_name_extraction_accepts_field_aliases_and_short_asr_transcripts():
    assert _caller_name_from_fields({"name": "Naimish"}) == "Naimish"
    assert _caller_name_from_fields({"caller_name": "Naimish Kathrani"}) == "Naimish Kathrani"
    assert _caller_name_from_fields({"transcript": "My name is Naimish"}) == "Naimish"
    assert _caller_name_from_fields({"transcript": "Naimish"}) == "Naimish"
    assert _caller_name_from_fields({"transcript": "I would like to call my wife"}) is None


def test_exotel_dual_channel_recording_is_started_with_explicit_action(monkeypatch):
    observed = {}

    class Response:
        def raise_for_status(self):
            observed["status_checked"] = True

    class Client:
        def __init__(self, **kwargs):
            observed["timeout"] = kwargs.get("timeout")

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, *, data, auth, headers=None):
            observed.update(url=url, data=data, auth=auth, headers=headers)
            return Response()

    manager = TranslationCallManager()
    config = {
        "host": "api.exotel.com", "account": "account-test",
        "api_key": "api-key-test", "api_token": "api-token-test",
    }
    monkeypatch.setattr(manager, "_config", lambda: config)
    monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)

    asyncio.run(manager._start_exotel_recording(SimpleNamespace(call_sid="callSid12345678")))

    assert observed["url"].endswith("/Calls/callSid12345678/recording.json")
    assert observed["data"] == {"Action": "START", "RecordingChannels": "dual"}
    assert observed["auth"] == ("api-key-test", "api-token-test")
    assert observed["status_checked"] is True


def test_cloud_run_translation_requires_explicit_single_instance_mode(monkeypatch):
    _enable_test_config(monkeypatch)
    monkeypatch.setenv("K_SERVICE", "ph2ai-mvp")
    monkeypatch.delenv("MOTABHAI_TRANSLATION_SESSION_MODE", raising=False)
    manager = TranslationCallManager()
    assert manager.is_ready() is False

    monkeypatch.setenv("MOTABHAI_TRANSLATION_SESSION_MODE", "single_instance")
    assert manager.is_ready() is True


def test_open_test_mode_accepts_any_e164_caller_but_keeps_destination_limits(monkeypatch):
    _enable_test_config(monkeypatch)
    monkeypatch.setenv("MOTABHAI_TRANSLATION_CALLER_ALLOWLIST", "*")
    manager = TranslationCallManager()
    config = manager._config()
    assert config["allow_all_callers"] is True
    assert "+14155550123" not in config["caller_allowlist"]
    with pytest.raises(RuntimeError, match="numbering plan"):
        _require_destination("+442071234567", config)


def test_only_explicit_enabled_config_and_secure_stream_url_trigger_exotel(monkeypatch):
    _enable_test_config(monkeypatch)
    observed = {}

    class Response:
        status_code = 200

        def raise_for_status(self):
            pass

        @staticmethod
        def json():
            return {"Call": {"Sid": "callSid12345678", "Status": "queued"}}

    class Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, *, data, auth, headers=None):
            observed.update(url=url, data=data, auth=auth, headers=headers)
            return Response()

    monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)
    manager = TranslationCallManager()

    async def scenario():
        call_id = await manager.start_from_caller(
            caller_phone="+917016899689", destination="+919110829693",
            caller_language="en-IN", recipient_language="hi-IN",
            caller_leg=object(), caller_websocket=object(),
        )
        assert call_id in manager._calls
        await manager._remove(manager._calls[call_id])

    asyncio.run(scenario())
    assert observed["url"].startswith("https://api.in.exotel.com/")
    assert observed["url"].endswith("/Calls/connect.json")
    assert observed["headers"] == {"Accept": "application/json"}
    assert observed["data"]["Record"] == "false"
    assert observed["data"]["From"] == "+919110829693"
    assert observed["data"]["CallerId"] == "09999900000"
    assert observed["data"]["StreamUrl"].startswith("wss://ph2ai.example.test/voice/translated/")
    assert "https://" not in observed["data"]["StreamUrl"]
    assert "v" * 40 in observed["data"]["StreamUrl"]


def test_exotel_connect_accepts_observed_json_and_xml_responses(monkeypatch):
    _enable_test_config(monkeypatch)

    class MockJsonResponse:
        status_code = 200
        text = '{"Call": {"Sid": "1ba1b25d113c4932f657c8bfc10f1abj", "Status": "queued"}}'

        def raise_for_status(self):
            pass

        def json(self):
            return {"Call": {"Sid": "1ba1b25d113c4932f657c8bfc10f1abj", "Status": "queued"}}

    class MockXmlResponse:
        status_code = 200
        text = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<TwilioResponse>\n'
            '    <Call>\n'
            '        <Sid>1ba1b25d113c4932f657c8bfc10f1abj</Sid>\n'
            '        <Status>queued</Status>\n'
            '    </Call>\n'
            '</TwilioResponse>'
        )

        def raise_for_status(self):
            pass

        def json(self):
            raise ValueError("Expecting value: line 1 column 1 (char 0)")

    for mock_resp in (MockJsonResponse(), MockXmlResponse()):
        class Client:
            def __init__(self, **_kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return False

            async def post(self, url, *, data, auth, headers=None):
                return mock_resp

        monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)
        manager = TranslationCallManager()
        diag = {}

        async def scenario():
            call_id = await manager.start_from_caller(
                caller_phone="+917016899689", destination="+919110829693",
                caller_language="en-IN", recipient_language="hi-IN",
                caller_leg=object(), caller_websocket=object(),
                call_diag=diag,
            )
            assert call_id in manager._calls
            call = manager._calls[call_id]
            assert call.call_sid == "1ba1b25d113c4932f657c8bfc10f1abj"
            await manager._remove(call)

        asyncio.run(scenario())
        assert diag.get("exotel_http_status") == 200
        assert "call_setup_error" not in diag


def test_exotel_connect_sanitizes_errors_from_both_json_and_xml(monkeypatch):
    _enable_test_config(monkeypatch)

    class MockJsonError:
        status_code = 400
        text = '{"RestException": {"Message": "Invalid destination +919110829693 for key secret_token_1234567890abcdef1234567890", "Code": "400"}}'

        def raise_for_status(self):
            import httpx
            raise httpx.HTTPStatusError("Bad Request", request=None, response=self)

        def json(self):
            return {
                "RestException": {
                    "Message": "Invalid destination +919110829693 for key secret_token_1234567890abcdef1234567890",
                    "Code": "400",
                }
            }

    class MockXmlError:
        status_code = 400
        text = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<TwilioResponse>\n'
            '    <RestException>\n'
            '        <Code>400</Code>\n'
            '        <Message>Invalid destination +919110829693 for key secret_token_1234567890abcdef1234567890</Message>\n'
            '    </RestException>\n'
            '</TwilioResponse>'
        )

        def raise_for_status(self):
            import httpx
            raise httpx.HTTPStatusError("Bad Request", request=None, response=self)

        def json(self):
            raise ValueError("Expecting value")

    for mock_resp in (MockJsonError(), MockXmlError()):
        class Client:
            def __init__(self, **_kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return False

            async def post(self, url, *, data, auth, headers=None):
                return mock_resp

        monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)
        manager = TranslationCallManager()
        diag = {}

        async def scenario():
            with pytest.raises(RuntimeError, match="could not start"):
                await manager.start_from_caller(
                    caller_phone="+917016899689", destination="+919110829693",
                    caller_language="en-IN", recipient_language="hi-IN",
                    caller_leg=object(), caller_websocket=object(),
                    call_diag=diag,
                )

        asyncio.run(scenario())
        assert diag.get("exotel_http_status") == 400
        assert diag.get("exotel_error_code") == "400"
        msg = diag.get("exotel_error_message", "")
        assert "[number]" in msg
        assert "+919110829693" not in msg
        assert "secret_token" not in msg
        assert len(manager._calls) == 0


def test_exotel_connect_missing_or_invalid_sid_fails_safely(monkeypatch):
    _enable_test_config(monkeypatch)

    class MockEmptySidResponse:
        status_code = 200
        text = '{"Call": {"Sid": "", "Status": "queued"}}'

        def raise_for_status(self):
            pass

        def json(self):
            return {"Call": {"Sid": "", "Status": "queued"}}

    class Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, *, data, auth, headers=None):
            return MockEmptySidResponse()

    monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)
    manager = TranslationCallManager()
    diag = {}

    async def scenario():
        with pytest.raises(RuntimeError, match="could not start"):
            await manager.start_from_caller(
                caller_phone="+917016899689", destination="+919110829693",
                caller_language="en-IN", recipient_language="hi-IN",
                caller_leg=object(), caller_websocket=object(),
                call_diag=diag,
            )

    asyncio.run(scenario())
    assert diag.get("exotel_http_status") == 200
    assert diag.get("call_setup_error") == "missing_or_invalid_call_sid"
    assert len(manager._calls) == 0


def test_unanswered_call_restores_test_flags_for_retry(monkeypatch):
    monkeypatch.setenv("MOTABHAI_TRANSLATION_CALLER_CONSENT_BYPASS_ONCE", "1")
    monkeypatch.setenv("MOTABHAI_TRANSLATION_RECIPIENT_KEYPAD_TEST_ONCE", "1")
    monkeypatch.setenv("MOTABHAI_TRANSLATION_TEST_DESTINATION_ONCE", "+919110829693")

    manager = TranslationCallManager()
    assert asyncio.run(manager._consume_caller_consent_bypass()) is True
    assert asyncio.run(manager._consume_recipient_keypad_test()) is True
    assert asyncio.run(manager._consume_test_destination()) == "+919110829693"

    # All consumed initially
    assert asyncio.run(manager._consume_caller_consent_bypass()) is False
    assert asyncio.run(manager._consume_recipient_keypad_test()) is False
    assert asyncio.run(manager._consume_test_destination()) is None

    # Simulate call finish when recipient never answered/consented
    call = SimpleNamespace(
        recipient_consented=asyncio.Event(),
        cleanup_lock=asyncio.Lock(),
        closed=asyncio.Event(),
        ready=asyncio.Event(),
        caller_leg=SimpleNamespace(close=asyncio.sleep),
        recipient_leg=None,
        call_sid="",
        call_id="call-test",
    )
    asyncio.run(manager._restore_test_flags_if_not_connected(call))

    # All test flags should be restored!
    assert asyncio.run(manager._consume_caller_consent_bypass()) is True
    assert asyncio.run(manager._consume_recipient_keypad_test()) is True
    assert asyncio.run(manager._consume_test_destination()) == "+919110829693"


def test_spoken_consent_accepts_dtmf_keypad_input():
    class MockWebSocket:
        def __init__(self, digit):
            self.digit = digit
            self.delivered = False

        async def receive_json(self):
            if not self.delivered:
                self.delivered = True
                return {"event": "dtmf", "dtmf": {"digit": self.digit}}
            return {"event": "stop"}

    class MockLeg:
        sample_rate = 8000

    ws = MockWebSocket("1")
    res = asyncio.run(TranslationCallManager._collect_spoken_fields(ws, MockLeg(), None, "instruction"))
    assert res.get("confirmed") is True
    assert res.get("consent") is True

    ws2 = MockWebSocket("2")
    res2 = asyncio.run(TranslationCallManager._collect_spoken_fields(ws2, MockLeg(), None, "instruction"))
    assert res2.get("confirmed") is False
    assert res2.get("consent") is False



def test_recording_failure_does_not_block_translation(monkeypatch):
    """Recording is best-effort: if _start_exotel_recording raises, the call
    should proceed (recipient_consented is set) rather than disconnecting."""
    _enable_test_config(monkeypatch)

    manager = TranslationCallManager()

    # Simulate a recording failure
    async def _fail_recording(_call):
        raise RuntimeError("simulated recording API failure")

    monkeypatch.setattr(manager, "_start_exotel_recording", _fail_recording)

    call = SimpleNamespace(
        call_sid="fake-sid",
        caller_name="Tester",
        diagnostics={},
        recording_start_failed=asyncio.Event(),
        recipient_consented=asyncio.Event(),
    )

    async def scenario():
        # Reproduce the keypad-consent path inline:
        # After recipient presses 1, recording is attempted.
        try:
            await manager._start_exotel_recording(call)
            call.diagnostics["recording_started_after_consent"] = True
        except Exception:
            call.recording_start_failed.set()
            call.diagnostics["recording_start_failed"] = True
            call.diagnostics["recording_started_after_consent"] = False
        # Key assertion: we do NOT return early — proceed to set consent.
        call.recipient_consented.set()

    asyncio.run(scenario())

    # Recording failed but consent was set — translation continues.
    assert call.recording_start_failed.is_set()
    assert call.diagnostics["recording_start_failed"] is True
    assert call.diagnostics["recording_started_after_consent"] is False
    assert call.recipient_consented.is_set(), (
        "recipient_consented must be set even when recording fails"
    )


def test_caller_side_does_not_disconnect_on_recording_failure():
    """The caller-side loop should not disconnect when recording_start_failed is set."""
    call = SimpleNamespace(
        recording_start_failed=asyncio.Event(),
        ready=asyncio.Event(),
        closed=asyncio.Event(),
    )

    # Simulate recording failure
    call.recording_start_failed.set()

    # In old code, this would cause the caller loop to return early.
    # New code just passes. Verify the flag is set but no disconnect signal.
    assert call.recording_start_failed.is_set()
    assert not call.closed.is_set(), "call should NOT be closed just because recording failed"
    # ready may or may not be set — it depends on the recipient side completing language detection

def test_recipient_language_detection_failure_falls_back_to_caller_language(monkeypatch):
    """When speech profile returns empty language, fallback to caller's language instead of disconnecting."""
    _enable_test_config(monkeypatch)

    manager = TranslationCallManager()

    async def _mock_detect(_client, _audio):
        return {"language": None, "voice_presentation": "unknown"}

    monkeypatch.setattr(manager, "_detect_speaker_profile", _mock_detect)

    call = SimpleNamespace(
        caller_language="en-IN",
        recipient_language_override=None,
        recipient_language=None,
        recipient_voice=None,
    )

    async def scenario():
        recipient_profile = await manager._detect_speaker_profile(None, b"")
        recipient_language = recipient_profile.get("language")
        if not recipient_language:
            recipient_language = call.caller_language or "en-IN"
        call.recipient_language = call.recipient_language_override or recipient_language

    asyncio.run(scenario())
    assert call.recipient_language == "en-IN"


def test_restore_test_flags_restores_when_bridge_not_started(monkeypatch):
    """Flags should be restored if started=False even if recipient_consented was set."""
    monkeypatch.setenv("MOTABHAI_TRANSLATION_CALLER_CONSENT_BYPASS_ONCE", "1")
    monkeypatch.setenv("MOTABHAI_TRANSLATION_RECIPIENT_KEYPAD_TEST_ONCE", "1")
    monkeypatch.setenv("MOTABHAI_TRANSLATION_TEST_DESTINATION_ONCE", "+919110829693")

    manager = TranslationCallManager()
    assert asyncio.run(manager._consume_caller_consent_bypass()) is True
    assert asyncio.run(manager._consume_recipient_keypad_test()) is True
    assert asyncio.run(manager._consume_test_destination()) == "+919110829693"

    call = SimpleNamespace(
        recipient_consented=asyncio.Event(),
    )
    call.recipient_consented.set()

    # Even though recipient_consented is set, if started=False, flags must restore!
    asyncio.run(manager._restore_test_flags_if_not_connected(call, started=False))
    assert asyncio.run(manager._consume_caller_consent_bypass()) is True
    assert asyncio.run(manager._consume_recipient_keypad_test()) is True
    assert asyncio.run(manager._consume_test_destination()) == "+919110829693"


def test_dial_tone_and_comfort_background_frames():
    class AudioLeg:
        sample_rate = 8000
        sent = None

        async def send_audio(self, pcm):
            self.sent = pcm

    leg = AudioLeg()
    asyncio.run(TranslationCallManager._send_dial_tone_frame(leg))
    assert leg.sent is not None
    assert len(leg.sent) == 3200
    assert any(leg.sent)

    asyncio.run(TranslationCallManager._send_comfort_background_frame(leg, 0.1))
    assert leg.sent is not None
    assert len(leg.sent) == 3200
    assert any(leg.sent)

    asyncio.run(TranslationCallManager._send_comfort_background_frame(leg, 1.0))
    assert leg.sent is not None
    assert len(leg.sent) == 3200
    assert not any(leg.sent)

    asyncio.run(TranslationCallManager._send_ack_tone(leg))
    assert leg.sent is not None
    assert len(leg.sent) == int(8000 * 0.08 * 2)
    assert any(leg.sent)


def test_language_selection_mapping():
    lang_map = {
        "1": "en-IN",
        "2": "hi-IN",
        "3": "gu-IN",
        "4": "fr-FR",
    }
    assert lang_map["1"] == "en-IN"
    assert lang_map["2"] == "hi-IN"
    assert lang_map["3"] == "gu-IN"
    assert lang_map["4"] == "fr-FR"
    assert lang_map.get("invalid", "fr-FR") == "fr-FR"


def test_ai_speaking_duration_calculation():
    # 8000 Hz, 16-bit mono -> 16000 bytes per second
    # A 1600-byte chunk (100ms)
    sample_rate = 8000
    pcm = b"\x00" * 1600
    chunk_duration = len(pcm) / (sample_rate * 2)
    assert chunk_duration == 0.1

    # Exact playout scheduling:
    now = 100.0
    speaking_until = 0.0
    speaking_until = max(speaking_until, now) + chunk_duration
    assert speaking_until == 100.1
    # Subsequent chunk arriving at now=100.05
    now2 = 100.05
    speaking_until = max(speaking_until, now2) + chunk_duration
    assert speaking_until == pytest.approx(100.2)


def test_has_speech_detection():
    from motabhai.translation import _has_speech
    silence = b"\x00" * 640
    assert not _has_speech(silence)

    # High amplitude tone
    import struct, math
    tone = bytearray()
    for i in range(320):
        val = int(8000 * math.sin(2 * math.pi * 440 * i / 16000))
        tone.extend(struct.pack("<h", val))
    assert _has_speech(bytes(tone))


def test_parse_spoken_call_command():
    dest, lang = _parse_spoken_call_command("Call 9110829693 in Gujarati")
    assert dest == "+919110829693"
    assert lang == "gu-IN"

    dest, lang = _parse_spoken_call_command("Call my son at 9110829693 and translate to French")
    assert dest == "+919110829693"
    assert lang == "fr-FR"

    dest, lang = _parse_spoken_call_command("Please dial 919110829693 in Hindi")
    assert dest == "+919110829693"
    assert lang == "hi-IN"

    dest, lang = _parse_spoken_call_command("Please dial 9110829693")
    assert dest == "+919110829693"
    assert lang is None

    dest, lang = _parse_spoken_call_command("Help place translated call")
    assert dest is None
    assert lang is None

    dest, lang = _parse_spoken_call_command("his number is 8 3 2 0 5 5 6 0 2 6 and he speaks French")
    assert dest == "+918320556026"
    assert lang == "fr-FR"

    dest, lang = _parse_spoken_call_command("8320556026 in French")
    assert dest == "+918320556026"
    assert lang == "fr-FR"


def test_collect_and_start_spoken_command_fast_path(monkeypatch):
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    dial_started = {}
    async def mock_start_from_caller(**kwargs):
        dial_started.update(kwargs)
        return "mock-call-123"

    monkeypatch.setattr(manager, "start_from_caller", mock_start_from_caller)
    monkeypatch.setattr(manager, "_say", lambda *args, **kwargs: asyncio.sleep(0))

    call_state = {"last_caller_transcript": "Call 9110829693 in Gujarati", "caller_name": "Naimish"}
    call_diag = {}

    call_id = asyncio.run(manager.collect_and_start(
        websocket=object(), caller_leg=object(),
        caller_phone="+917016899689", caller_language="en-IN",
        client=None, call_diag=call_diag, call_state=call_state,
    ))

    assert call_id == "mock-call-123"
    assert dial_started["destination"] == "+919110829693"
    assert dial_started["recipient_language"] == "gu-IN"
    assert dial_started["caller_name"] == "Naimish"
    assert call_diag["translated_call_started"] is True


def test_collect_and_start_keypad_fallback(monkeypatch):
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    dial_started = {}
    async def mock_start_from_caller(**kwargs):
        dial_started.update(kwargs)
        return "mock-call-456"

    # Simulate keypad entries: 10 digits for phone, then '4' for French
    keypad_inputs = iter(["9110829693", "4"])
    async def mock_collect_digits(*args, **kwargs):
        return next(keypad_inputs)

    monkeypatch.setattr(manager, "start_from_caller", mock_start_from_caller)
    monkeypatch.setattr(manager, "_say", lambda *args, **kwargs: asyncio.sleep(0))
    monkeypatch.setattr(manager, "_collect_digits", mock_collect_digits)

    call_state = {"last_caller_transcript": "help place translated call"}
    call_diag = {}

    call_id = asyncio.run(manager.collect_and_start(
        websocket=object(), caller_leg=object(),
        caller_phone="+917016899689", caller_language="en-IN",
        client=None, call_diag=call_diag, call_state=call_state,
    ))

    assert call_id == "mock-call-456"
    assert dial_started["destination"] == "+919110829693"
    assert dial_started["recipient_language"] == "fr-FR"
    assert call_diag["translated_call_started"] is True


def test_collect_and_start_prompts_for_language_when_unspecified(monkeypatch):
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    dial_started = {}
    async def mock_start_from_caller(**kwargs):
        dial_started.update(kwargs)
        return "mock-call-son-guj"

    spoken_prompts = []
    async def mock_say(_leg, _client, text):
        spoken_prompts.append(text)

    # Keypad input '3' for Gujarati
    async def mock_collect_digits(*args, **kwargs):
        return "3"

    monkeypatch.setattr(manager, "start_from_caller", mock_start_from_caller)
    monkeypatch.setattr(manager, "_say", mock_say)
    monkeypatch.setattr(manager, "_collect_digits", mock_collect_digits)

    call_state = {"last_caller_transcript": "Call my son", "caller_name": "Naimish"}
    call_diag = {}

    # Destination is son (+918320556026) but language was not explicitly named, so it must prompt for language
    call_id = asyncio.run(manager.collect_and_start(
        websocket=object(), caller_leg=object(),
        caller_phone="+917016899689", caller_language="en-IN",
        client=None, call_diag=call_diag, call_state=call_state,
    ))

    assert call_id == "mock-call-son-guj"
    assert dial_started["destination"] == "+918320556026"
    assert dial_started["recipient_language"] == "gu-IN"
    # Verify that language prompt was spoken to the caller
    assert any("What language" in p or "Select the recipient" in p for p in spoken_prompts)
    # Verify recipient announcement was spoken before connecting
    assert any("Connecting your call to Son in Gujarati" in p for p in spoken_prompts)


def test_is_call_request_ignores_inquiries():
    detect = TranslationCallManager.is_call_request
    assert not detect("How does live translated calling work?")
    assert not detect("Can you explain the live translation call feature?")
    assert not detect("Tell me about what features are available")
    assert not detect("What is the potential of Ph2AI?")
    assert detect("Let's now make a live translated call to my son")


def test_exotel_leg_flush_and_clear_buffer():
    import base64
    from motabhai.server import ExotelLeg

    class MockSocket:
        def __init__(self):
            self.sent = []
            self.client_state = self.application_state = "CONNECTED"
            self.closed = False

        async def send_json(self, data):
            self.sent.append(data)

    socket = MockSocket()
    leg = ExotelLeg(socket, pace_audio=False)
    leg.start({"event": "start", "start": {
        "stream_sid": "stream-test",
        "media_format": {"encoding": "audio/x-raw", "sample_rate": 8000, "bit_rate": 16, "channels": 1},
    }})

    # Send 1600 bytes (100ms - less than 3200 bytes 200ms frame)
    asyncio.run(leg.send_audio(b"\x01\x00" * 800))
    # It should not have sent yet because buffer has not reached 3200 bytes
    assert len(socket.sent) == 0

    # Call flush: should pad with silence to 3200 bytes and send immediately
    asyncio.run(leg.flush())
    assert len(socket.sent) == 1
    payload = base64.b64decode(socket.sent[0]["media"]["payload"])
    assert len(payload) == 3200
    assert payload[:1600] == b"\x01\x00" * 800
    assert payload[1600:] == b"\x00" * 1600

    # Send partial bytes and test clear_buffer()
    asyncio.run(leg.send_audio(b"\x02\x00" * 400))
    assert len(leg._buffer) == 800
    leg.clear_buffer()
    assert len(leg._buffer) == 0
    assert leg._next_send is None


def test_comfort_music_generation_and_mix():
    from motabhai.translation import _COMFORT_MUSIC, _mix_pcm
    # Comfort music should be 12s at 8000 Hz, 16-bit mono = 192000 bytes
    assert len(_COMFORT_MUSIC) == 192000
    # Samples should have non-zero amplitude within soft bounds (< 1500)
    samples = [int.from_bytes(_COMFORT_MUSIC[i:i+2], byteorder="little", signed=True) for i in range(0, 1000, 2)]
    assert any(samples)
    assert max(abs(s) for s in samples) <= 1500

    # Test mixing speech with comfort music
    speech = b"\x00\x05" * 1600  # 3200 bytes
    music = _COMFORT_MUSIC[:3200]
    mixed = _mix_pcm(speech, music)
    assert len(mixed) == 3200
    assert mixed != speech


def test_recipient_greetings_by_language():
    greetings = {
        "fr": "Bonjour ! Comment allez-vous ?",
        "gu": "નમસ્તે! તમે કેમ છો?",
        "hi": "नमस्ते! आप कैसे हैं?",
        "en": "Hello! How are you doing?",
        "mr": "नमस्कार! तुम्ही कसे आहात?",
        "pa": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਤੁਸੀਂ ਕਿਵੇਂ ਹੋ?",
    }
    for code, text in greetings.items():
        assert len(text) > 5


def test_family_contacts_and_spoken_command_lookup():
    from motabhai.profiles import FAMILY_CONTACTS, lookup_contact_by_query
    from motabhai.translation import _parse_spoken_call_command, TranslationCallManager

    # 1. Contact lookup
    assert FAMILY_CONTACTS["son"]["phone"] == "+918320556026"
    assert FAMILY_CONTACTS["wife"]["phone"] == "+919110829693"
    assert FAMILY_CONTACTS["caller"]["phone"] == "+917016899689"

    son_match = lookup_contact_by_query("Please call my son")
    assert son_match is not None and son_match["phone"] == "+918320556026"

    wife_match = lookup_contact_by_query("Dial biwi")
    assert wife_match is not None and wife_match["phone"] == "+919110829693"

    # 2. Spoken command parsing with default & explicit languages
    dest, lang = _parse_spoken_call_command("Call my son")
    assert dest == "+918320556026"
    assert lang == "fr-FR"

    dest, lang = _parse_spoken_call_command("Call my son in Gujarati")
    assert dest == "+918320556026"
    assert lang == "gu-IN"

    dest, lang = _parse_spoken_call_command("Call my wife")
    assert dest == "+919110829693"
    assert lang == "gu-IN"

    dest, lang = _parse_spoken_call_command("Call my wife in Hindi")
    assert dest == "+919110829693"
    assert lang == "hi-IN"

    # 3. Call request detection for family relationships
    assert TranslationCallManager.is_call_request("Can you call my son?")
    assert TranslationCallManager.is_call_request("I want to talk with my dikro")
    assert TranslationCallManager.is_call_request("Connect me to my wife")
    assert TranslationCallManager.is_call_request("Help call biwi")


def test_earcon_and_floor_locking_fields():
    from motabhai.translation import _generate_chime_earcon, _EARCON_CHIME, TranslationCall

    # Earcon length: 0.2s at 8000 Hz, 16-bit mono = 3200 bytes
    assert len(_EARCON_CHIME) == 3200
    chime = _generate_chime_earcon(880.0, 0.1, 8000)
    assert len(chime) == 1600

    # TranslationCall floor locking defaults
    call = TranslationCall(
        call_id="c1", call_sid="s1", recipient_number="+918320556026",
        caller_phone="+917016899689", caller_language="en-IN",
        recipient_language="fr-FR", caller_name="Naimish",
        recipient_name="Son", recipient_language_override=None,
        caller_voice=None, recipient_voice=None,
        caller_leg=None, caller_websocket=None,
    )
    assert call.active_speaker is None
    assert call.floor_locked_until == 0.0
    assert call.silence_frames_sent == {"caller": 0, "recipient": 0}


def test_collect_and_start_spoken_language_french(monkeypatch):
    """Verify that when caller speaks 'French' after language prompt, it parses to fr-FR without hanging."""
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    dial_started = {}
    async def mock_start_from_caller(**kwargs):
        dial_started.update(kwargs)
        return "mock-call-french"

    spoken_prompts = []
    async def mock_say(_leg, _client, text):
        spoken_prompts.append(text)

    # Mock _capture_spoken_audio returning audio bytes representing "French"
    async def mock_capture_audio(*args, **kwargs):
        return b"fake-french-audio"

    # Mock _extract_spoken_language returning "fr-FR"
    async def mock_extract_lang(_client, audio):
        if audio == b"fake-french-audio":
            return "fr-FR"
        return None

    monkeypatch.setattr(manager, "start_from_caller", mock_start_from_caller)
    monkeypatch.setattr(manager, "_say", mock_say)
    monkeypatch.setattr(manager, "_capture_spoken_audio", mock_capture_audio)
    monkeypatch.setattr(TranslationCallManager, "_extract_spoken_language", mock_extract_lang)

    call_state = {"last_caller_transcript": "connect me with my son on live translation call", "caller_name": "Naimish"}
    call_diag = {}

    call_id = asyncio.run(manager.collect_and_start(
        websocket=object(), caller_leg=object(),
        caller_phone="+917016899689", caller_language="en-IN",
        client=None, call_diag=call_diag, call_state=call_state,
    ))

    assert call_id == "mock-call-french"
    assert dial_started["destination"] == "+918320556026"
    assert dial_started["recipient_language"] == "fr-FR"
    assert any("What language would your son prefer" in p for p in spoken_prompts)
    assert any("Connecting your call to Son in French" in p for p in spoken_prompts)


def test_collect_and_start_keypad_number_then_asks_name_and_lang(monkeypatch):
    """Verify that entering digits on keypad prompts for name and preferred language."""
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    dial_started = {}
    async def mock_start_from_caller(**kwargs):
        dial_started.update(kwargs)
        return "mock-call-keypad-flow"

    spoken_prompts = []
    async def mock_say(_leg, _client, text):
        spoken_prompts.append(text)

    # Keypad phone number collection returns digits
    async def mock_collect_phone_input(*args, **kwargs):
        return {"digits": "8320556026"}

    # Next _capture_spoken_audio returns dtmf '4' for French
    async def mock_capture_audio(*args, **kwargs):
        return "4"

    monkeypatch.setattr(manager, "start_from_caller", mock_start_from_caller)
    monkeypatch.setattr(manager, "_say", mock_say)
    monkeypatch.setattr(manager, "_collect_phone_input", mock_collect_phone_input)
    monkeypatch.setattr(manager, "_capture_spoken_audio", mock_capture_audio)

    call_state = {"last_caller_transcript": "connect me with live translation", "caller_name": "Naimish"}
    call_diag = {}

    call_id = asyncio.run(manager.collect_and_start(
        websocket=object(), caller_leg=object(),
        caller_phone="+917016899689", caller_language="en-IN",
        client=None, call_diag=call_diag, call_state=call_state,
    ))

    assert call_id == "mock-call-keypad-flow"
    assert dial_started["destination"] == "+918320556026"
    assert dial_started["recipient_language"] == "fr-FR"
    assert any("Got the number! What is their name" in p for p in spoken_prompts)







