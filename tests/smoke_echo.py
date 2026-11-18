"""Synthetic Exotel-compatible WebSocket probe; logs only packet counts."""
import asyncio
import base64
import json
import os
import struct

import websockets


async def main():
    url = os.environ.get("PH2AI_ECHO_WSS_URL", "").strip()
    if not url.startswith("wss://") and not url.startswith("ws://"):
        raise SystemExit("Set PH2AI_ECHO_WSS_URL to the authenticated echo WebSocket URL")
    sample = struct.pack("<h", 700)
    pcm = sample * (8000 * 2 // 5)  # 400 ms synthetic low-amplitude PCM16.
    expected = len(pcm)
    received = 0

    async with websockets.connect(url, max_size=150_000, open_timeout=10) as socket:
        await socket.send(json.dumps({"event": "connected"}))
        await socket.send(json.dumps({
            "event": "start",
            "stream_sid": "synthetic-smoke",
            "start": {
                "stream_sid": "synthetic-smoke",
                "media_format": {"encoding": "audio/x-raw", "sample_rate": 8000,
                                 "bit_rate": 16, "channels": 1},
            },
        }))
        await socket.send(json.dumps({"event": "media", "stream_sid": "synthetic-smoke",
                                      "media": {"payload": base64.b64encode(pcm).decode("ascii")}}))
        async with asyncio.timeout(8):
            while received < expected:
                event = json.loads(await socket.recv())
                if event.get("event") != "media":
                    continue
                received += len(base64.b64decode(event["media"]["payload"], validate=True))
        await socket.send(json.dumps({"event": "stop", "stream_sid": "synthetic-smoke"}))

    if received != expected:
        raise SystemExit(f"Echo mismatch: sent {expected} bytes, received {received}")
    print(f"PASS: synthetic PCM echo returned ({received} bytes); no audio saved")


if __name__ == "__main__":
    asyncio.run(main())
