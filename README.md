# Ph2AI

Phone-first language assistance for people using ordinary phones in India. The MVP targets inbound voice assistance with multilingual first-call onboarding, independent SMS assistance, and translated outbound calls to ordinary phone numbers.

## Current state

The local product service includes a US-region Gemini voice path, multilingual speech synthesis, a DTMF processing-consent gate, onboarding, consent-only Firestore profile writes, and an independent SMS opt-in path. Translated outbound calling is implemented as a disabled-by-default, consent-gated turn-based flow using the US-region audio and speech paths; it does not use the global-only Live Translate preview. Google text inference and TTS were verified with short requests, and a temporary consented Firestore write/read/delete was verified. No Ph2AI phone call, SMS exchange, or translated call has passed end-to-end acceptance. Exotel trial-account and DLT restrictions still block SMS activation. See [MVP implementation status](docs/MVP_IMPLEMENTATION_STATUS.md) for evidence and blockers.

The authenticated voice transport, onboarding, SMS consent/idempotency and bridge logic have a local automated test suite. Run it and follow the staged provider acceptance steps in the [MVP test runbook](docs/MVP_TEST_RUNBOOK.md):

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

The application exposes `/health`, `/readiness`, and the Exotel voice WebSocket `/voice/inbound/{MOTABHAI_VOICE_TOKEN}`. Caller audio is held until the caller presses 1 to agree to US processing. Firestore preferences are written only after a separate save-consent step. The secret-bearing WebSocket URL must not be exposed through retained request logs. Deployments need an explicit Cloud Run request-log exclusion or equivalent before live calls.

## MVP claim

Do not claim the MVP is end-to-end complete until each path passes the real-provider acceptance criteria in `docs/MVP_IMPLEMENTATION_STATUS.md`. Starting implementation before the November 20–21 event does not itself prove event eligibility; use the organizer's rules for code reuse and advancement.

## Practice code

`practice/exotel-lab` keeps the separate Exotel voice prototype and its experiments in this repository. It is isolated from the production package under `src/motabhai`; it has its own requirements and tests. Run its offline suite from that directory with `python -m pytest -q`. Local credentials, virtual environments, caches, and generated exports are excluded from Git.
