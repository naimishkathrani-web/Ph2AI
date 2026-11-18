# MotaBhai Product Requirements

Version 1.0 | Prepared November 11, 2026 | Build target November 20–21, 2026

This document defines the product users should experience and the evidence required to call it working. MotaBhai helps people get useful assistance and communicate across languages through the phone routes they already use. The buildathon target is an honest, testable voice product with SMS and translated calling tracked as separate end-to-end paths.

## Product intent

**Product statement:** MotaBhai is a phone-first language assistant for India. A caller can ask a short question in a supported language and hear a concise answer. Independent SMS assistance and translated person-to-person calls extend the service where the account and India-region model routes support them.

**Primary users:** People who want spoken assistance in a familiar language without installing an app, including workers, elders, students, and small-business owners. These are target hypotheses, not validated customer segments.

**Secondary users:** Small businesses and families who need a conversation across languages or between app and ordinary-phone users.

**Product principle:** A phone number identifies a line, not necessarily the individual using a shared handset. Do not treat caller ID as identity verification.

## Product versions and two-day scope

### V0 telephone and SMS product

The proposal includes three independent paths:

1. **Incoming voice Assist:** the caller asks MotaBhai for help on the existing inbound call.
2. **Independent SMS Assist:** a user starts a conversation by texting; no call is required.
3. **Translated external voice:** the caller explicitly requests a call, MotaBhai connects an outbound leg, and both parties hear the other person's speech translated.

These are three separate acceptance tracks. An outgoing-SMS console screen does not prove inbound SMS. A phone-to-AI conversation does not prove a translated human-to-human call. If a route is unavailable, report it as blocked or incomplete; do not quietly substitute a different feature.

### V1 future smartphone application

V1 is outside the two-day implementation. It is an intended future product: chat, an optional visible `@Gemini` participant with selected context, translated app-to-app voice/video, and app-to-ordinary-phone voice. Video means video alongside translated call audio; it does not imply translation of visual content. Do not describe V1 as implemented.

### Buildathon delivery priority

| Priority | Deliverable | Rule |
|---|---|---|
| P0 | Reliable inbound voice Assist in at least one tested language, with no-silence error handling | Required demo path. |
| P1 | Independent SMS Assist on a provisioned inbound route | Build in parallel; release only after inbound and outbound account tests pass. |
| P1 / gated | Two-leg translated voice call | Build only if an India-region translation model and a permitted outbound carrier route are available. No global endpoint without explicit approval. |
| Future | Smartphone app and V1 features | Document only; do not divert the two-day critical path. |

If event rules or time require a narrower result, preserve clear evidence and mark incomplete features honestly. Do not claim the full V0 proposal was delivered if a required path did not pass.

## Feature requirements

### Voice Assist

| ID | Requirement | Acceptance evidence |
|---|---|---|
| VA-01 | An inbound Exotel Voicebot connection reaches the MotaBhai service over secure WebSocket. | A real test call receives `connected` and `start`; the app accepts the stream and records only content-free counters. |
| VA-02 | MotaBhai gives a short greeting, identifies itself as MotaBhai, then listens. | Hindi and English greeting fixtures; no BadaBhai/Meta branding; first audible greeting target under 2 seconds on a warm instance. |
| VA-03 | Caller audio is framed and endpointed into one logical turn; short pauses inside a question do not create a burst of model requests. | Unit and phone tests show one model request per completed question in the normal case. |
| VA-04 | Gemini understands supported caller audio and returns a concise answer in the caller's language. | Golden questions pass in each claimed language; store model response lengths and latency, not transcripts. |
| VA-05 | A caller repeat during model processing does not silently discard an already generated answer. | Race test: submit a follow-up while the first request is running; the first answer is played after the caller pauses and the follow-up is processed next. |
| VA-06 | Speech is synthesized locally for the initial supported languages and returned as Exotel-compatible PCM. | Playback is audible on a phone; no empty audio or unsupported frame sizes. |
| VA-07 | Model errors, rate limits, malformed responses, and TTS failures produce a spoken fallback where possible and a safe call ending. | Fault injection for 429, timeout, empty output, invalid JSON, and TTS error; caller never receives unexplained silence. |
| VA-08 | Caller may ask “What can you do for me?” and receive a plain-language capabilities answer. | Golden scenario names supported tasks, languages, and limitations without claiming unbuilt SMS/translation features as live. |
| VA-09 | Conversation state lasts only for the active call unless a separate, consented preference store is approved. | No transcript/audio persisted; status endpoint exposes counts and timings only. |
| VA-10 | A call reaches a defined session limit and ends with a brief warning or graceful wrap-up. | Timeout test below service timeout; Exotel hangup is confirmed. |

**Current technical baseline:** Vertex AI Gemini 3.5 Flash in `asia-south1` can accept audio input and return text. Mithi v1 Flash can synthesize speech locally. This supports a collect-a-turn → Gemini → local-TTS design; it is not a native streaming conversation. The caller will hear a turn-based assistant, not a zero-latency live model. Recheck model availability and quotas before the event.

### SMS Assist

| ID | Requirement | Acceptance evidence |
|---|---|---|
| SMS-01 | A user can initiate a text conversation without first calling. | An inbound SMS webhook arrives on the selected account/route. |
| SMS-02 | MotaBhai replies in an appropriate supported language and script. | Test common Unicode scripts, emoji policy, encoding, segmentation, and delivery receipt. |
| SMS-03 | Duplicate provider webhooks do not produce duplicate model charges or replies. | Idempotency test on provider message ID. |
| SMS-04 | Delivery failure, unsupported route, opt-out, and rate limits are handled explicitly. | Simulated failure and account test evidence. |
| SMS-05 | India DLT entity, header, template, and route obligations are satisfied before production SMS. | Provider/account shows approved sender and message template where required. |
| SMS-06 | Context is time-limited and minimal; no permanent transcript store is introduced by default. | Retention test and privacy review. |

**Unresolved account dependency:** Exotel inbound SMS and generated/custom replies were not confirmed in the lab. Verify actual inbound delivery, dynamic reply permission, DLT requirements, and whether SMS can use the voice number. Use another route only after account, compliance, cost, and data-location review.

### Translated external voice

| ID | Requirement | Acceptance evidence |
|---|---|---|
| TR-01 | A normal assistance question never starts an outbound call. | Intent tests; only explicit call intent enters call setup. |
| TR-02 | The caller confirms the destination and the recipient language before dialing. | DTMF/speech input tests and confirmation step. |
| TR-03 | The outbound provider is authorized for the destination and human-to-human translated use case. | Account and carrier approval; test call reaches an allowlisted test recipient. |
| TR-04 | The recipient hears a brief AI-translation disclosure and consents before translation begins. | Recipient acceptance/decline tests; declined call ends cleanly. |
| TR-05 | A-source speech is translated only to B; B-source speech is translated only to A. | Two-channel tests prove no mixed-audio feedback. |
| TR-06 | Busy, no-answer, decline, interruption, hangup, and provider failures close both legs. | Lifecycle and cleanup tests. |
| TR-07 | Processing uses an approved India-region model path if India-only processing is required. | Exact model endpoint and data-location verified; no global fallback. |

**Regional blocker:** As of November 11, the Google Gemini 3.5 Live Translate model page lists `global` as its supported region and marks the model preview. It is not an approved Mumbai-region path for this product. The translated-call track remains blocked unless a regional alternative is rechecked and explicitly approved. Model page: [Gemini 3.5 Live Translate](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate).

## Cross-cutting requirements

### Safety, privacy, and trust

- Tell callers when they are interacting with an AI assistant and, for translated calls, tell and obtain consent from both parties before translation.
- Never request Aadhaar numbers, OTPs, PINs, bank credentials, or unnecessary personal details. Do not make medical diagnoses, financial approvals, or government eligibility decisions.
- Do not claim the assistant has checked a current public fact unless it has a verified source. For a two-day build, prefer clearly bounded everyday explanations over unsupported live facts.
- Do not record or persist call audio or transcripts for the demo. Do not place content in logs, Antigravity prompts, AI Studio, test screenshots, or build artifacts.
- Use generated/synthetic speech for offline and cloud model tests. Use test participants only with clear consent and an allowlisted number.
- Keep secrets in Secret Manager. Never put keys in prompts, source, command history, screenshots, or a browser client.

### Performance and reliability targets

These are build targets to validate, not current performance claims.

| Measure | Target |
|---|---|
| Warm-instance greeting start | Under 2 seconds after Exotel `start`. |
| Voice response | Median end-of-turn to first audible answer under 8 seconds; p95 under 15 seconds for short supported requests. |
| Model request rate | Normally one request per caller turn; no VAD-generated burst for a single question. |
| Model failure | Spoken fallback for 429, timeout, malformed output, or unavailable service; call remains usable for a retry when safe. |
| Call cleanup | Both media and provider leg closed on caller hangup, timeout, or error. |
| Demo concurrency | One active call unless multi-call state, quota, and billing have been tested. |

## Non-goals for the two-day build

- Public launch, paid customer onboarding, app-store release, or large-scale production reliability.
- Identity verification of callers, permanent call history, transcripts, recordings, or a CRM.
- Arbitrary medical/legal/financial advice, benefit eligibility decisions, emergency dispatch, or guaranteed real-time facts.
- Silent call routing, impersonation of the original caller ID, recording of a translated call, or global-region model fallback.
- V1 app chat, accounts, @Gemini participation, app video, browser guest calls, or app-to-phone calling.

## Product success measures

Report actual measurements from the event rather than vanity counts:

1. Voice: successful calls / attempts, response latency distribution, answer task success, language identification/response quality, fallbacks, unexplained silence (target zero), and clean hangup rate.
2. SMS: inbound receipts, unique replies, delivery rate, duplicates prevented, and encoding failures.
3. Translation: eligible completed two-leg calls, mutual consent, both-direction translation success, delay, and clean teardown; report zero if blocked.
4. Safety: no content in logs, no unauthorized outbound destination, and no unconsented translation.
5. Product learning: which real task users completed, where they repeated themselves, and whether they would use the path again. Collect feedback without retaining call content.

## Source notes

Product scope is aligned to `docs/PRODUCT_VERSIONS.md`, `docs/ARCHITECTURE.md`, and `docs/CALL_FLOW.md`. Model and account claims are time-sensitive; recheck the sources in the architecture and prerequisite documents before use.
