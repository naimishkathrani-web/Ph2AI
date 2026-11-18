# BadaBhai source review and MotaBhai lab

Source reviewed 9 November 2026; validation updated 10 November 2026 (IST). This records source inspection and local tests, not live Exotel account verification.

## Source and preservation

- Source repository: https://github.com/naimishkathrani-web/BadaBhai
- GitHub main: 6635af8 (hackathon-submission tag).
- Latest available branch: post-deadline-improvements, five commits ahead, fe86518f04bf45e4824288a372cc759387730f1e.
- Clone: D:/Dev/MotaBhai/practice/exotel-lab. Its local main is based on the latest branch, with no upstream tracking branch.
- Clone's push URL: disabled://BadaBhai-protected. No push, remote merge, remote branch update, original-checkout change or live-server deployment was performed.
- Application code has an MIT LICENSE, retained in the clone. Model and telephony services have separate terms.

## Reuse and replacement decisions

| Existing piece | Decision |
|---|---|
| app/audio.py PCM16 resampling | Reuse in the standalone model-free lab. Requires Python 3.11/3.12. |
| Exotel start/media/mark/clear/stop handling | Reuse the protocol understanding; a small separate adapter avoids the legacy chatbot's model and dashboard coupling. |
| Existing echo capability | Reuse as a validation pattern; test the separate service before adding AI. |
| Single-call Call object and global live_state | Do not treat as a two-person session. Add a parent session with distinct A/B leg identities and queues. |
| Meta ASR/model and edge/MMS speech | Retain as predecessor reference; do not import into the active transport lab. Replace with tested Google integrations in MotaBhai. |
| Meta-era site, promises and demo videos | Reference only. Do not serve as the MotaBhai product or pitch. |
| Archive tombstones and stale PostgreSQL example settings | Not active functionality. Do not import or configure them in the lab. |
| Outbound dialer, SMS and Google adapters | Absent from the cloned predecessor. New components/tests are needed. |

The latest branch has full-duplex listening and finalized-transcript barge-in. The earlier finding about suppressing input during speech applied to the older local checkout and is superseded. Active main.py has no call-archive import, initialization or save operation, but it still maintains in-memory conversation state and a public live transcript dashboard. Provider-side recording settings remain a separate account/flow check.

The latest app still defaults to one concurrent connection and shared single-call status. Merely raising the connection limit does not correlate A/B or deliver translated speech to the correct recipient.

The existing default speech path uses edge-tts and FFmpeg with optional MMS fallback. edge-tts is missing from the inspected dependency manifests. The model-free lab deliberately avoids that dependency path; it is not silently presented as a Google speech implementation.

## Local baseline result

The 21 inherited tests in tests/test_app.py and tests/test_streaming.py passed with base dependencies in a fresh Python 3.11 virtual environment. AI/network calls in those checks are mocked. No real provider/model call or phone conversation was made. Local environment warnings concern audioop deprecation and the test client's httpx compatibility path.

## Added lab scope

Validation on 10 November: all 110 tests passed (21 inherited tests and 89 lab checks), including two subtests. A real localhost Uvicorn/WebSocket rehearsal also passed A-to-B audio, B-to-A audio and peer disconnection/registry cleanup. That temporary process was stopped afterward. Exotel API requests in tests use mock transport; no live call, SMS, model request or cloud deployment was executed.

The outbound probe is implemented in lab/exotel_probe.py. It defaults to validation without an HTTP client and requires both an explicit execution switch and a locally enabled outbound flag for a real call. It enforces a configured destination allowlist, approved API host, short duration and sanitized output. Provider-side unanswered-call cancellation and terminal billing state remain unverified.

New files are under lab/ and tests/test_lab_*.py in the practice clone. The service is intentionally independent of app.main. It provides authenticated echo, paired original-audio forwarding, bounded session cleanup and a manually gated outbound API probe. It neither stores conversations nor exposes the predecessor dashboard. New private lab configuration is separate from production.

The runbook is practice/exotel-lab/lab/README.md. The complete validation and event preparation plan is EXOTEL_PRACTICE_PLAN.md. Live account tests, Google integration, independent SMS and provider-side lifecycle verification remain outstanding.
