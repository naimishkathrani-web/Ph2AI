from fastapi.testclient import TestClient

from motabhai.server import Settings, create_app
import motabhai.sms as sms


class FakeStore:
    def __init__(self):
        self.claimed = set()
        self.consent = set()
        self.completed = set()
        self.released = set()

    async def claim_sms_webhook(self, provider_id):
        if provider_id in self.claimed:
            return False
        self.claimed.add(provider_id)
        return True

    async def complete_sms_webhook(self, provider_id):
        self.completed.add(provider_id)

    async def release_sms_webhook(self, provider_id):
        self.claimed.discard(provider_id)
        self.released.add(provider_id)

    async def sms_consent(self, phone):
        return phone in self.consent

    async def set_sms_consent(self, phone, granted):
        if granted:
            self.consent.add(phone)
        else:
            self.consent.discard(phone)


def test_sms_duplicate_callback_only_generates_and_sends_once(monkeypatch):
    store = FakeStore()
    store.consent.add("+919876543210")
    calls = {"model": 0, "send": 0}

    async def reply(_text):
        calls["model"] += 1
        return "Hello"

    async def send(_phone, _body, _template_kind):
        calls["send"] += 1

    monkeypatch.setenv("MOTABHAI_SMS_ENABLED", "1")
    monkeypatch.setenv("MOTABHAI_SMS_WEBHOOK_TOKEN", "test-webhook-token")
    monkeypatch.setattr(sms, "profile_store_from_env", lambda: store)
    monkeypatch.setattr(sms, "_reply_to_text", reply)
    monkeypatch.setattr(sms, "_send_exotel_sms", send)

    with TestClient(create_app(Settings(token="v" * 40, bridge_id="b" * 20))) as client:
        payload = {"SmsSid": "event-1", "From": "+919876543210", "Body": "Hi"}
        first = client.post("/webhooks/exotel/sms", json=payload,
                            headers={"X-Motabhai-Webhook-Token": "test-webhook-token"})
        second = client.post("/webhooks/exotel/sms", json=payload,
                             headers={"X-Motabhai-Webhook-Token": "test-webhook-token"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert calls == {"model": 1, "send": 1}
    assert store.completed == {"event-1"}


def test_sms_requires_auth_and_provider_message_id(monkeypatch):
    monkeypatch.setenv("MOTABHAI_SMS_ENABLED", "1")
    monkeypatch.setenv("MOTABHAI_SMS_WEBHOOK_TOKEN", "test-webhook-token")
    with TestClient(create_app(Settings(token="v" * 40, bridge_id="b" * 20))) as client:
        unauthorized = client.post("/webhooks/exotel/sms", json={"SmsSid":"x", "From":"+919876543210", "Body":"Hi"})
        missing_id = client.post(
            "/webhooks/exotel/sms", json={"From":"+919876543210", "Body":"Hi"},
            headers={"X-Motabhai-Webhook-Token": "test-webhook-token"},
        )
    assert unauthorized.status_code == 401
    assert missing_id.status_code == 400


def test_sms_requires_yes_before_processing_and_stop_revokes(monkeypatch):
    store = FakeStore()
    sent = []
    model_calls = []

    async def reply(text):
        model_calls.append(text)
        return "Answer"

    async def send(phone, body, template_kind):
        sent.append((phone, body, template_kind))

    monkeypatch.setenv("MOTABHAI_SMS_ENABLED", "1")
    monkeypatch.setenv("MOTABHAI_SMS_WEBHOOK_TOKEN", "test-webhook-token")
    monkeypatch.setattr(sms, "profile_store_from_env", lambda: store)
    monkeypatch.setattr(sms, "_reply_to_text", reply)
    monkeypatch.setattr(sms, "_send_exotel_sms", send)
    headers = {"X-Motabhai-Webhook-Token": "test-webhook-token"}

    with TestClient(create_app(Settings(token="v" * 40, bridge_id="b" * 20))) as client:
        first = client.post("/webhooks/exotel/sms", json={
            "SmsSid": "event-prompt", "From": "+919876543210", "Body": "Question"
        }, headers=headers)
        yes = client.post("/webhooks/exotel/sms", json={
            "SmsSid": "event-yes", "From": "+919876543210", "Body": "YES"
        }, headers=headers)
        answer = client.post("/webhooks/exotel/sms", json={
            "SmsSid": "event-question", "From": "+919876543210", "Body": "Question"
        }, headers=headers)
        stop = client.post("/webhooks/exotel/sms", json={
            "SmsSid": "event-stop", "From": "+919876543210", "Body": "STOP"
        }, headers=headers)

    assert [first.status_code, yes.status_code, answer.status_code, stop.status_code] == [200] * 4
    assert len(model_calls) == 1 and model_calls[0] == "Question"
    assert "+919876543210" not in "".join(body for _, body, _ in sent)
    assert "+919876543210" not in store.consent
    assert "paused" in sent[-1][1]
    assert sent[-1][2] == "STOP"
