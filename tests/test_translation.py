import asyncio

import pytest

from motabhai.translation import TranslationCallManager, _LANGUAGES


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
        "EXOTEL_TRANSLATION_EXOPHONE": "+14155550100",
        "EXOTEL_API_HOST": "api.in.exotel.com",
        "MOTABHAI_PUBLIC_BASE_URL": "https://ph2ai.example.test",
        "MOTABHAI_TRANSLATION_ALLOWLIST": "+14155550101,+14155550102",
        "MOTABHAI_VOICE_TOKEN": "v" * 40,
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_translation_is_off_by_default(monkeypatch):
    monkeypatch.delenv("MOTABHAI_TRANSLATION_ENABLED", raising=False)
    assert TranslationCallManager().is_ready() is False


def test_translation_language_menu_matches_live_translate_choices():
    assert _LANGUAGES["7"] == "fr-FR"
    assert _LANGUAGES["8"] == "de-DE"
    assert _LANGUAGES["9"] == "ur"


def test_translation_requires_global_processing_acknowledgement(monkeypatch):
    _enable_test_config(monkeypatch)
    monkeypatch.delenv("MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK")
    assert TranslationCallManager().is_ready() is False


def test_cloud_run_translation_requires_explicit_single_instance_mode(monkeypatch):
    _enable_test_config(monkeypatch)
    monkeypatch.setenv("K_SERVICE", "ph2ai-mvp")
    monkeypatch.delenv("MOTABHAI_TRANSLATION_SESSION_MODE", raising=False)
    manager = TranslationCallManager()
    assert manager.is_ready() is False

    monkeypatch.setenv("MOTABHAI_TRANSLATION_SESSION_MODE", "single_instance")
    assert manager.is_ready() is True


def test_call_setup_checks_both_allowlisted_numbers_before_dial(monkeypatch):
    _enable_test_config(monkeypatch)
    manager = TranslationCallManager()

    async def scenario():
        with pytest.raises(RuntimeError, match="allowlisted"):
            await manager.start_from_caller(
                caller_phone="+14155550101", destination="+14155550999",
                caller_language="en-IN", recipient_language="hi-IN",
                caller_leg=object(), caller_websocket=object(),
            )
        assert manager._calls == {}

    asyncio.run(scenario())


def test_only_explicit_enabled_config_and_secure_stream_url_trigger_exotel(monkeypatch):
    _enable_test_config(monkeypatch)
    observed = {}

    class Response:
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

        async def post(self, url, *, data, auth):
            observed.update(url=url, data=data, auth=auth)
            return Response()

    monkeypatch.setattr("motabhai.translation.httpx.AsyncClient", Client)
    manager = TranslationCallManager()

    async def scenario():
        call_id = await manager.start_from_caller(
            caller_phone="+14155550101", destination="+14155550102",
            caller_language="en-IN", recipient_language="hi-IN",
            caller_leg=object(), caller_websocket=object(),
        )
        assert call_id in manager._calls
        await manager._remove(manager._calls[call_id])

    asyncio.run(scenario())
    assert observed["url"].startswith("https://api.in.exotel.com/")
    assert observed["data"]["Record"] == "false"
    assert observed["data"]["From"] == "+14155550102"
    assert observed["data"]["CallerId"] == "+14155550100"
    assert "/voice/translated/" in observed["data"]["StreamUrl"]
    assert "v" * 40 in observed["data"]["StreamUrl"]
