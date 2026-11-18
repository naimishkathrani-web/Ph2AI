from lab.mumbai_hybrid import (
    SYSTEM_INSTRUCTION, WELCOME_EN, WELCOME_HI,
    _language, _parse_model_response, _welcome,
)


def test_motabhai_greeting_uses_indian_language_default():
    assert _welcome({"start": {"from": "+91"}}) == (WELCOME_HI, "hi")


def test_motabhai_greeting_uses_english_for_other_regions():
    assert _welcome({"start": {"from": "+1"}}) == (WELCOME_EN, "en")


def test_prompt_is_branded_for_motabhai_and_short_spoken_answers():
    assert "MotaBhai" in SYSTEM_INSTRUCTION
    assert "BadaBhai" in SYSTEM_INSTRUCTION
    assert "one or two short spoken sentences" in SYSTEM_INSTRUCTION


def test_reply_language_uses_devanagari_for_hindi():
    assert _language("नमस्ते, मैं मदद कर सकता हूँ।") == "hi"
    assert _language("Hello, how can I help?") == "en"


def test_model_response_accepts_plain_text_fallback():
    transcript, reply = _parse_model_response("नमस्ते! मैं आपकी कैसे मदद करूँ?")
    assert transcript == ""
    assert reply.startswith("नमस्ते!")


def test_model_response_accepts_fenced_json():
    transcript, reply = _parse_model_response(
        '```json\n{"transcript":"hello","reply":"Hi there."}\n```'
    )
    assert transcript == "hello"
    assert reply == "Hi there."
