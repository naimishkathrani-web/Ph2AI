import base64
import asyncio
import time
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from starlette.websockets import WebSocketState

from lab.server import ExotelLeg, Settings, create_app


TOKEN = "test-token-" + "x" * 32
BRIDGE = "test-bridge-" + "y" * 20
HEADERS = {"X-Lab-Token": TOKEN}


def make_app(**overrides):
    options = dict(token=TOKEN, bridge_id=BRIDGE, max_seconds=5,
                   pair_timeout=2, pace_audio=False)
    options.update(overrides)
    return create_app(Settings(**options))


def start(sid, rate=8000):
    return {"event": "start", "stream_sid": sid, "start": {
        "stream_sid": sid, "media_format": {
            "sample_rate": str(rate), "bit_rate": "16", "encoding": "audio/x-raw",
        }}}


def media(sid, pcm):
    return {"event": "media", "stream_sid": sid,
            "media": {"payload": base64.b64encode(pcm).decode("ascii")}}


def audio(event):
    assert event["event"] == "media"
    return base64.b64decode(event["media"]["payload"])


def wait_status(client, predicate):
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        status = client.get("/lab/status", headers=HEADERS).json()
        if predicate(status):
            return status
        time.sleep(.005)
    raise AssertionError("Expected media state was not reached")


def test_lab_requires_separate_authentication():
    with TestClient(make_app()) as client:
        assert client.get("/health").json()["mode"] == "google-mumbai-hybrid-lab"
        assert client.get("/lab/status").status_code == 401
        assert client.post("/lab/close").status_code == 401
        for path in ("/lab/echo/wrong", f"/lab/bridge/{TOKEN}/wrong/A",
                     f"/lab/bridge/{TOKEN}/{BRIDGE}/C"):
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect(path):
                    pass


def test_echo_accumulates_minimum_packet_and_exposes_no_content_in_status():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/echo/{TOKEN}") as ws:
            ws.send_json({"event": "connected"})
            ws.send_json(start("stream-echo"))
            pcm = b"\x22\x01" * 800
            ws.send_json(media("stream-echo", pcm))
            ws.send_json(media("stream-echo", pcm))
            result = ws.receive_json()
            assert result["stream_sid"] == "stream-echo"
            assert audio(result) == pcm + pcm
            status = client.get("/lab/status", headers=HEADERS)
            assert status.json()["echo_connections"] == 1
            assert "stream-echo" not in status.text
            assert "payload" not in status.text
            ws.send_json({"event": "stop"})
        wait_status(client, lambda s: s["echo_connections"] == 0)


@pytest.mark.parametrize("bad_event", [
    media("wrong-stream", bytes(3200)),
    {"event": "media", "media": {"payload": "not-base64!"}},
    media("stream-echo", b"odd"),
    media("stream-echo", bytes(100002)),
    start("second-start"),
])
def test_invalid_media_is_closed_without_echoing_payload(bad_event):
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/echo/{TOKEN}") as ws:
            ws.send_json(start("stream-echo"))
            ws.send_json(bad_event)
            assert ws.receive_json()["event"] == "clear"
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()


def test_bridge_routes_both_directions_and_closes_peer():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/A") as a:
            a.send_json(start("stream-A"))
            wait_status(client, lambda s: s["bridge"] is not None)
            with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/B") as b:
                b.send_json(start("stream-B"))
                wait_status(client, lambda s: s["bridge"] and s["bridge"]["ready"])
                original_a = b"\x11\x00" * 1600
                original_b = b"\x22\x00" * 1600
                a.send_json(media("stream-A", original_a))
                received_b = b.receive_json()
                assert received_b["stream_sid"] == "stream-B"
                assert audio(received_b) == original_a
                b.send_json(media("stream-B", original_b))
                received_a = a.receive_json()
                assert received_a["stream_sid"] == "stream-A"
                assert audio(received_a) == original_b
                status = client.get("/lab/status", headers=HEADERS).json()["bridge"]
                assert status["legs"]["A"]["sent_bytes"] == len(original_b)
                assert status["legs"]["B"]["sent_bytes"] == len(original_a)
                a.send_json({"event": "stop"})
                assert b.receive_json()["event"] == "clear"
                with pytest.raises(WebSocketDisconnect):
                    b.receive_json()
        wait_status(client, lambda s: s["bridge"] is None)


def test_echo_cannot_interrupt_existing_bridge_and_stop_is_authenticated():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/A") as a:
            a.send_json(start("stream-A"))
            wait_status(client, lambda s: s["bridge"] is not None)
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect(f"/lab/echo/{TOKEN}"):
                    pass
            assert client.post("/lab/close").status_code == 401
            assert client.post("/lab/close", headers=HEADERS).json()["media_closed"]
            assert a.receive_json()["event"] == "clear"


def test_duplicate_leg_does_not_end_original_session():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/A") as a:
            a.send_json(start("stream-A"))
            wait_status(client, lambda s: s["bridge"] is not None)
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/A"):
                    pass
            assert client.get("/lab/status", headers=HEADERS).json()["bridge"] is not None
            a.send_json({"event": "stop"})


def test_audio_before_start_is_rejected_and_slot_released():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/echo/{TOKEN}") as ws:
            ws.send_json(media("not-started", bytes(3200)))
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()
        wait_status(client, lambda s: s["echo_connections"] == 0)


def test_prestart_bridge_reservation_prevents_echo_or_duplicate_admission():
    with TestClient(make_app()) as client:
        with client.websocket_connect(f"/lab/bridge/{TOKEN}/{BRIDGE}/A") as a:
            assert client.get("/lab/status", headers=HEADERS).json()["pending_connections"] == 1
            for path in (f"/lab/echo/{TOKEN}", f"/lab/bridge/{TOKEN}/{BRIDGE}/A"):
                with pytest.raises(WebSocketDisconnect):
                    with client.websocket_connect(path):
                        pass
            a.send_json({"event": "stop"})
        wait_status(client, lambda s: s["pending_connections"] == 0)


@pytest.mark.parametrize("failure", ["error", "timeout"])
def test_adapter_close_is_bounded_and_does_not_claim_success_on_failure(failure):
    async def scenario():
        socket = AsyncMock()
        socket.client_state = WebSocketState.CONNECTED
        socket.application_state = WebSocketState.CONNECTED
        if failure == "error":
            socket.close.side_effect = RuntimeError("transport unavailable")
            expected = RuntimeError
        else:
            async def never_close(**_kwargs):
                await asyncio.Event().wait()
            socket.close.side_effect = never_close
            expected = TimeoutError
        leg = ExotelLeg(socket, close_timeout=.01)
        leg.start(start("test-close"))
        with pytest.raises(expected):
            await asyncio.wait_for(leg.close(), .2)
        assert not leg.closed
        with pytest.raises(ConnectionError):
            await leg.send_audio(bytes(3200))
    asyncio.run(scenario())
