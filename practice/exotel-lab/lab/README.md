# MotaBhai Exotel transport lab

Separate MotaBhai practice code on top of BadaBhai post-deadline-improvements at fe86518f04bf45e4824288a372cc759387730f1e. It does not start the legacy app, dashboard, Meta models or archive. It imports only the predecessor's PCM resampler. The phone bot uses Gemini 3.5 Flash in Mumbai to understand audio and write replies, then synthesizes speech locally with Mithi TTS.

## Included

- Authenticated single-call echo, with 200 ms PCM playback packets.
- A separate authenticated bot path that sends audio turns to the Mumbai Gemini endpoint and uses local Hindi/English speech synthesis.
- Normalizes the Voicebot applet's base64/raw audio labels and aggregate PCM bitrate while enforcing mono PCM16 at 8/16/24 kHz.
- A paired A/B media controller with separate stream IDs, queues and resampling directions.
- Local protocol/routing tests with simulated participants.
- A manual outbound Exotel Voice AI API probe: dry-run by default, explicit execution gate and destination allowlist.
- At most one echo call or one A/B pair, with short time limits and no stored audio/transcripts.

The original cloned application is retained as reference rather than copied into the active lab service. Its MIT LICENSE remains in the root. Provider account entitlements and real phone/SMS delivery are separate tests.

## Local setup

Python 3.11/3.12 is required because the reused resampler uses audioop. Local echo/bridge runs do not load TTS. The Cloud Run image installs PyTorch CPU and Mithi TTS, then downloads a pinned model snapshot during the image build.

From this clone's root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m lab.new_config
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn lab.server:app --env-file .env.lab --host 127.0.0.1 --port 8011 --workers 1 --no-access-log --ws-max-size 150000
```

new_config creates .env.lab with new random lab identifiers and outbound disabled. It refuses to overwrite an existing file. It never copies the predecessor's production .env. The dedicated lab config and generated endpoint file are ignored by Git in this clone.

GET /health contains no private data. GET /lab/status and POST /lab/close require X-Lab-Token from .env.lab. Status reports only connection/event counts, byte counts, a bounded audio-format summary, the latest peer close code, and fixed protocol-validation reason. It stores no phone numbers, stream IDs, audio, transcripts, endpoint paths, or payloads. Do not enable access logging of authenticated WebSocket paths in a proxy or tunnel.

## First real inbound test

1. Deploy or expose the standalone service through a new public TLS endpoint; keep the BadaBhai production service separate.
2. Set LAB_PUBLIC_BASE_URL in .env.lab to that HTTPS origin, then run `python -m lab.write_urls` with the lab Python.
3. Open the ignored .lab-private/urls.txt locally. It contains the private echo and A/B WebSocket URLs; do not publish them.
4. Create a separate test Voicebot flow, with Hangup after Voicebot. Use the echo URL first. Preparing a new flow does not require altering BadaBhai's existing flow.
5. A public incoming call needs an ExoPhone route to that flow. If only the existing number is available, coordinate a brief test window, record its original mapping, switch only for the test, and restore/verify BadaBhai afterward. No remapping has been done by this lab.
6. Call as the designated participant. Hearing your own voice confirms return audio on that connection. Use a headset and expect the short buffering delay; this is an echo test, not AI assistance.

Changing the existing production Voicebot URL would redirect BadaBhai callers. The first live test should be coordinated after the new lab endpoint is actually ready.

## Outbound test

Configure EXOTEL_ACCOUNT_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN, EXOTEL_CALLER_ID, EXOTEL_TEST_TO and LAB_ALLOWED_NUMBERS locally in .env.lab. Use designated consenting test participants and the appropriate account API region. Caller ID is the provider-approved ExoPhone, not the original caller's mobile number.

Run the probe without --execute first:

```powershell
.\.venv\Scripts\python.exe -m lab.exotel_probe --mode echo
```

This makes no HTTP request. After the destination and account are ready, set LAB_ALLOW_OUTBOUND=1 and use the explicit --execute switch for a real, potentially chargeable call. Do not enable automated retries. For an isolated outbound test, the called participant connects to the echo endpoint; no incoming A call is needed.

For the paired test, stop any echo call, set the incoming test Voicebot to the private Bridge A URL, let A call in, and run the manual probe with --mode bridge to call B. The bridge drops audio while the peer is absent; once both streams start, it routes A original audio only to B and B original audio only to A. It does not translate yet.

Closing media sockets is implemented; whether this ends each telephone call or proceeds to a next applet is provider/flow behavior to observe. The incoming test flow should end with Hangup. The outbound probe requests a short provider TimeLimit. Explicit cancellation of an unanswered provider-side call is not implemented by this first probe. Keep participants available and verify terminal call status; do not label ringing cancellation or telephone teardown passed from local WebSocket tests alone.

## Google Cloud rehearsal

lab/Dockerfile uses the clone root as its build context and includes only base dependencies, PCM helpers and the lab code. No production environment or old website is copied into the image. It has not been built/deployed here.

The first paired rehearsal needs one worker and one instance because the session registry is in memory. On Cloud Run, use up to a 600-second request timeout and maximum one instance, configure LAB_TOKEN and LAB_BRIDGE_ID as secrets, and allow enough concurrency for both streams. A managed endpoint supports WSS; no SIP service is needed for this API route. A later scaled implementation needs session routing/shared coordination.

The isolated Cloud Run service exposes `/lab/echo/{LAB_TOKEN}` for transport checks and `/lab/bot/{LAB_TOKEN}` for the MotaBhai voice bot. The Mumbai hybrid sends short caller utterances to Gemini 3.5 Flash at `asia-south1` for audio understanding and text replies, then synthesizes Hindi or English speech locally with [Mithi TTS](https://huggingface.co/Oomni/mithi-v1-flash), released under Apache-2.0. It does not use Gemini Live, Meta, or a cloud TTS endpoint. The phone bot starts only when `GOOGLE_CLOUD_PROJECT` is configured. The bot session limit is 570 seconds under the 600-second Cloud Run WebSocket timeout.

Cloud Run/proxy request logging also needs review before using secret-bearing WebSocket paths: disabling Uvicorn access logs does not disable platform request logs. Exclude the lab's authenticated request URLs from retained request logs before live use.

## What these tests cannot establish

Simulated tests do not prove that the Exotel account can originate calls, that both legs coexist on the actual account, how caller ID appears, or whether closing sockets terminates telephone billing. The current phone bot has no SMS receiver/replier, live public-information search, or translation. Record those outcomes separately in the parent docs/EXOTEL_PRACTICE_PLAN.md and submission drafts.

The practice clone has a disabled push URL and no upstream tracking branch. Do not push it to BadaBhai or run inherited deployment scripts against the live server.
