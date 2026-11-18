# MotaBhai Parallel Build Plan

Version 1.0 | Prepared November 11, 2026 | Execution window November 20–21, 2026

This plan divides a two-day build into work that can proceed independently, with a small integration surface and explicit stop/go gates. Use Antigravity's parallel agents only in separate worktrees or clearly assigned folders; one integrator owns the main branch, model endpoint, and release decisions.

## Before parallel work starts

The team must first pass the event, account, quota, and data-location gates in [Prerequisites and readiness](06_PREREQUISITES_AND_READINESS.md). If event rules do not permit this pack or parallel agent use, follow the rules and start with the required baseline. If Google verification or quota is still blocking live model calls, keep the model adapter behind a deterministic mock and do not place repeated phone calls.

## Workstream model

| Track | Lead role | Owns | Delivers |
|---|---|---|---|
| 0. Product and integration | Human integrator | Main branch, API/event contracts, merge order, scope cuts, release decision | One working product flow and event evidence. |
| A. Voice Assist | Voice builder | `voice/`, audio protocol, session/controller, VAD, Gemini and TTS adapters | One reliable inbound voice turn in a tested language. |
| B. SMS Assist | Messaging builder | `sms/`, webhook contract, idempotency, outbound adapter | Independent inbound-to-reply SMS on a verified route. |
| C. Translate feasibility | Call-control builder | `translate/`, second-leg provider interface, regional model spike | A go/no-go report; implementation only after model-region and provider gates pass. |
| D. Test and evaluation | QA lead | `tests/`, synthetic fixtures, golden prompts, evidence templates | Repeatable pass/fail suite and sanitized evidence. |
| E. Cloud and release | Platform lead | `infra/`, Dockerfile, build/deploy docs, Cloud Run config, health check | A reproducible, rollback-ready Mumbai deployment. |

### Safe Antigravity parallelism

1. Create a clean event repository and commit the initial README, product scope, and contracts before delegation.
2. Give each implementation agent its own worktree and a narrow file/folder ownership. Do not let two agents edit the same entry point, dependency file, or Cloud Run service configuration concurrently.
3. Ask each agent to return: plan, files changed, tests run, unresolved assumptions, and exact acceptance evidence. The human integrator reviews all diffs and merges in dependency order.
4. QA owns tests and fixtures, not product code. Platform owns infrastructure, not IAM policy expansion. The Translate lead may investigate alternatives but cannot use a global endpoint or place an outbound call without explicit approval.
5. Antigravity can edit code and run local tests. Keep cloud mutations, secret changes, IAM changes, model calls that incur cost, and telephone/SMS tests at human-reviewed gates.
6. Before the event, verify that bringing prewritten prompts, plans, code, worktrees, or the lab repo is allowed. Do not treat this plan as event permission.

## Shared contracts to freeze in the first 45 minutes

| Contract | Minimum agreed shape |
|---|---|
| `VoiceSession` | Random internal session key; current state; input language; one bounded turn buffer; close reason; timing counters. No phone number or transcript in generic logs. |
| `VoiceTurn` | PCM bytes, source rate, mono/PCM16 metadata, turn index, optional language hint, start/end monotonic timestamps. Never include caller identifiers in the model-facing object. |
| `ModelResult` | `transcript` (ephemeral only), `reply`, `detected_language`, `model_id`, `latency_ms`, `safe_error_category`. Do not persist transcript. |
| `SpeechOutput` | PCM16 mono bytes, output rate, language, duration, synthesis latency. |
| SMS webhook | Authenticated provider message ID, sender/recipient, body, receive time, provider metadata. Dedupe key is provider message ID; body is not logged. |
| Provider port | Interface methods for receive/start/play/clear/mark/stop for voice; receive/send/status for SMS; create/status/hangup for outbound call. Keep adapters separate from product logic. |
| Health/metrics | readiness, active connections, turn counts, queue depth/drops, model/synthesis latency, safe error categories, media byte counts, disconnect reason. No content or direct identifiers. |

## November 20 work plan

Use event-scheduled hours if supplied. The sequence below is relative to the official kickoff.

### Block 1 — rules, repository, and contracts

- **Integrator:** confirm permitted material, create the new repository, record event commit baseline, choose Python/dependency versions, freeze contracts and feature gates.
- **Platform:** verify selected project, billing, region, required APIs, identity and budget; create only approved infrastructure. Do not grant project-wide Owner/Editor to runtime accounts.
- **QA:** turn acceptance IDs in the PRD into a test checklist and prepare synthetic Hindi/English fixtures and Exotel event fixtures.
- **All tracks:** write one-page implementation plan before editing; report any blocker immediately.

**Gate 1:** clean repository, secrets excluded, project/region confirmed, no unknown global model route, and contracts signed off.

### Block 2 — parallel vertical slices

#### Track A: Voice Assist

1. Implement Exotel AgentStream event validation and one inbound WebSocket session.
2. Add single-reader/single-writer audio handling, supported PCM conversion, VAD endpointing, and nearby-segment combination.
3. Add a Vertex AI adapter with the exact regional model/location in configuration; use a mock if verification/quota is not cleared.
4. Add Mithi local TTS for the first supported language pair; pre-render greeting and fallback phrases during service startup.
5. Add reply-preservation behavior: if a caller repeats while the model works, wait for a pause and play the generated reply before handling the queued next turn.
6. Add a short capabilities answer and safe refusals/fallbacks.

**Track A handoff:** one synthetic local/cloud turn; then an account-level phone test only after QA and platform gates pass.

#### Track B: SMS Assist

1. Confirm the actual account can deliver inbound messages to the proposed webhook.
2. Define provider-authenticated webhook validation and message-ID dedupe.
3. Implement a local/mock SMS adapter and model call, with character/encoding checks.
4. Verify DLT entity/header/template and the account's ability to send generated content.
5. Add delivered/failed status handling and redact message content from logs.

**Track B handoff:** local contract test first; real SMS only after provider and DLT approval. If inbound route is not available, mark the track blocked rather than demonstrating an outgoing console message as AI SMS.

#### Track C: translated-call feasibility

1. Recheck the required translation model endpoint in Mumbai and identify the exact model/version.
2. Verify whether Exotel or another approved provider can create a second leg, isolate media, use an allowed caller ID, and support the intended human-to-human translated use case.
3. Build provider-independent interfaces and lifecycle unit tests using mocks.
4. Implement real translated audio only when both regional-model and outbound-route gates are green.
5. Add recipient disclosure/consent, number confirmation, allowlist, busy/no-answer, decline, and two-leg teardown.

**Track C handoff:** a written regional/provider go/no-go report. With today's documented global-only Live Translate endpoint, the live regional gate is red.

#### Track D: QA and evaluation

1. Create fixtures for Exotel `connected/start/media/stop` and malformed event cases.
2. Add tests for endpointing, segment coalescing, repeated caller input, queue saturation, 429/timeout/invalid-model response, and output conversion.
3. Create a golden prompt set including “What can you do for me?” and short Hindi/English everyday questions.
4. Record only counts, latency, test ID, revision, and sanitized error category.
5. Gate real tests on explicit participant consent, test-recipient allowlist, billing/quota readiness, and a call/SMS cost cap.

**Track D handoff:** run command, pass/fail report, unresolved failures, and privacy review.

#### Track E: cloud foundation

1. Create a Mumbai Artifact Registry repository and least-privilege Cloud Build/runtime identities.
2. Add a health/readiness route and a Docker image that installs only required dependencies.
3. Put Exotel credentials and bot authentication in Secret Manager; set Vertex model, project, and `asia-south1` as explicit deployment configuration.
4. Deploy a model-free smoke-test revision first; verify health and WebSocket connectivity.
5. Configure the service timeout longer than the app session cap, max instances one for in-memory state, and test-only traffic limits.
6. Write rollback to the previous Cloud Run revision and document environment/secret version identifiers without values.

**Track E handoff:** deployed health endpoint, WSS test, build provenance, rollback command, and budget alert status.

### Block 3 — integrate and freeze

- Integrator merges Voice and Platform first, then QA, then SMS, then any translation implementation that passed its gates.
- Resolve dependency lock conflicts once; do not let each agent independently upgrade the same SDK.
- Run all local tests and one synthetic audio turn before any real call.
- Freeze source at the end of day one. Any later change requires a focused regression run.

**Day-one exit gate:** one model/mock configuration is known, one inbound voice path is buildable, no secret is in source, and all blocked routes have an explicit status.

## November 21 work plan

### Block 4 — full acceptance and latency

1. QA runs unit, protocol, model, TTS, SMS, translation mock, and security tests.
2. Platform verifies the deployed revision, region, model ID, active secret versions, service cap, Cloud Run timeout, and rollback.
3. Run a synthetic audio request through the exact Vertex location before a phone test. Check quota dashboard and budget.
4. Place one approved inbound voice test. Verify greeting, one capabilities request, one follow-up, one rate-limit/error fallback, and clean caller hangup.
5. If SMS gates pass, send one allowlisted inbound/outbound test pair. If translation gates pass, use two consenting allowlisted phones and verify both directions.
6. If any live path fails, stop repeated paid retries; inspect safe diagnostics and fix the smallest root cause.

### Block 5 — demo rehearsal and closeout

- Rehearse the shortest path that demonstrates only passed features. Prepare a recorded screen demo only if event rules permit and participant consent is recorded separately.
- State the service's current supported languages, model region, data handling, and limits. Mention blocked SMS/translation if applicable.
- Shut down or scale down resources after judging. Confirm the intended Cloud Run min/max instances, secret access, budgets, and no temporary test feature remains enabled.
- Tag the event commit; keep a separate pre-event evidence log; update product/architecture status and final demo notes.

## Critical-path dependencies

```mermaid
flowchart LR
    Rules[Event reuse rules] --> Repo[Clean event repository]
    Cloud[Billing, verification, quota, region] --> Vertex[Regional Gemini preflight]
    Exotel[Active credit, inbound Voicebot, WSS] --> Voice[Voice account test]
    Repo --> VoiceBuild[Voice adapter]
    Vertex --> VoiceBuild
    VoiceBuild --> Integration[Integrated release candidate]
    Platform[Cloud Run, Secret Manager, IAM] --> Integration
    QA[Fixtures and acceptance suite] --> Integration
    SMSRoute[Inbound/outbound SMS + DLT] --> SMSBuild[SMS real route]
    TranslateRoute[Regional translation + outbound leg] --> TranslateBuild[Translation real route]
    Integration --> Demo[Acceptance and demo]
    SMSBuild --> Demo
    TranslateBuild --> Demo
```

If the prerequisites for SMS or translation are not met, those boxes remain mock/blocked; they do not block the voice-only technical vertical slice, but they do block a claim that the full V0 proposal was delivered.

## Merge and escalation rules

- One owner per shared file: `pyproject/requirements`, `Dockerfile`, main app/router, Cloud Run flags, and model configuration are integrator-owned.
- A workstream cannot merge if it adds a credential, logs message content, changes model region, or triggers an external call without QA/platform review.
- If model access returns 429, stop retry loops. Capture request count, model ID, region, timestamp, quota screenshot/metric, and safe error code; use mock mode until quota review.
- If no clean end-to-end voice path exists by the midpoint of November 21, freeze optional tracks and focus on one voice path plus truthful demo evidence.
- Feature prioritization does not erase V0 commitments. The final report must list incomplete required paths and why they remain incomplete.
