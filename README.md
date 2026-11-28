# Ph2AI

Phone-first Gemini voice assistance for people using ordinary phones in India. The inbound call plays a fixed Ph2AI welcome and processing-consent recording, then opens a direct, interruptible Gemini conversation. It does not ask callers to choose a voice or provide setup details. Independent SMS assistance and translated outbound calls remain separate features.

## For Wispr Bharat / hackathon judges

**Ph2AI is a telephony-first Voice AI prototype. There is no product web UI to click through.**  
The working experience is an **ordinary phone call**. The website at [https://ph2ai.shreejientserv.in](https://ph2ai.shreejientserv.in) is only an informational briefing about the solution.

### How to experience the live demo

1. Dial **+91 79485 04917** (Exotel India number already wired to this submission).
2. Accept the call and follow the spoken prompts (Voice Assist, Translated Call, Siebel CRM Sales, Vodacom Care).
3. Optionally open [https://ph2ai.shreejientserv.in](https://ph2ai.shreejientserv.in) for background / pitch context only.

### What Docker is for in this repo

```bash
docker build -t ph2ai .
docker run --rm -p 8080:8080 ph2ai
# or: docker compose up --build
```

- `GET /health` → automated review / smoke check (`{"status":"ok","service":"ph2ai"}`).
- `GET /` → judge briefing page (dial number + link to the live portal).

**Docker alone cannot place or receive real phone calls.**  
A live PSTN / VoIP number from a telephony provider (for example **Exotel**, **Twilio**, or similar) must stream call audio into the service WebSocket (`/voice/inbound/<token>`). Judges do **not** need to buy their own number — use the dial number above. Reproducing the full stack yourself requires your own provider number, WebSocket wiring, and Google Gemini/Vertex credentials.

## Current state

The local product service includes a prerecorded disclosure that Exotel records demonstration calls and Google processes audio in the United States for regular AI assistance. Caller audio processing starts only after the caller presses 1; otherwise the call ends. A translated call uses Google's global Gemini endpoint and asks for separate spoken consent before any translation call is placed. Gemini replies in the caller's language and supports interruptions. SMS and translated outbound calling remain separate, disabled-by-default features. No Ph2AI phone call, SMS exchange, or translated call has passed end-to-end acceptance. Exotel trial-account and DLT restrictions still block SMS activation. See [MVP implementation status](docs/MVP_IMPLEMENTATION_STATUS.md) for evidence and blockers.

The authenticated voice transport, prerecorded greeting, SMS consent/idempotency and bridge logic have a local automated test suite. Run it and follow the staged provider acceptance steps in the [MVP test runbook](docs/MVP_TEST_RUNBOOK.md):

```powershell
python -m pytest -q
```

## Local setup

Use Python 3.11 or 3.12. `audioop`, used by the current PCM resampler, was removed in Python 3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .[voice,dev]
Copy-Item .env.example .env
```

Fill the private `.env` using your own project/service credentials. Use Google Cloud Application Default Credentials for local Vertex AI and Firestore access. Keep SMS disabled until the Exotel inbound route, webhook authentication, DLT configuration, and AI-generated reply eligibility are verified. Set unique random voice and bridge tokens before starting:

```powershell
.\.venv\Scripts\python.exe -m uvicorn motabhai.server:app --env-file .env --host 127.0.0.1 --port 8080 --workers 1 --no-access-log
```

The application exposes `/health`, `/readiness`, and the Exotel voice WebSocket `/voice/inbound/{MOTABHAI_VOICE_TOKEN}`. Caller audio is held until the caller presses 1 to consent to Exotel recording and US processing. Live translated calls separately disclose global processing and require spoken consent. Firestore preferences are written only after a separate save-consent step. The secret-bearing WebSocket URL must not be exposed through retained request logs. Deployments need an explicit Cloud Run request-log exclusion or equivalent before live calls.

## MVP claim

Do not claim the MVP is end-to-end complete until each path passes the real-provider acceptance criteria in `docs/MVP_IMPLEMENTATION_STATUS.md`. Starting implementation before the November 20–21 event does not itself prove event eligibility; use the organizer's rules for code reuse and advancement.

## Practice code

`practice/exotel-lab` retains only the source and tests for a separate Exotel transport test service. It is isolated from the Ph2AI product code under `src/motabhai`. The unrelated legacy website and bot files have been removed. See [the lab overview](practice/README.md). Local credentials, virtual environments, caches, and generated exports are excluded from Git.
