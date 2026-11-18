# Prerequisites and Readiness Checklist

Version 1.0 | Prepared November 11, 2026 | Complete the final review on November 19

Use this checklist to decide whether MotaBhai can be built and which paths can be tested live on November 20–21. A red item blocks only the dependent live path: continue with mocks and local work where possible. Do not put account IDs, tokens, phone numbers, recordings, transcripts, or screenshots containing personal data in this checklist.

## How to record a check

For each item, record `PASS`, `BLOCKED`, or `N/A`, the date, and a short sanitized note. Add an owner if the team has multiple people. Never record secret values. Record exact model and region names only after checking the current official console or docs.

| Status | Meaning |
|---|---|
| PASS | Verified with current evidence and the exact account/project/route intended for the event. |
| BLOCKED | Missing, restricted, unverified, or not tested. Use a mock or omit the dependent live demo. |
| N/A | Explicitly excluded from this event's agreed scope. |

## A. Event and preparation rules — hard gate

- [ ] Organizers' November 20–21 instructions and eligibility rules checked.
- [ ] Explicitly determined whether prewritten product requirements, architecture, prompts, generated code, cloud resources, prior prototype code, and AI assistance may be used.
- [ ] Confirmed whether parallel agents/worktrees and work prepared before the event are permitted.
- [ ] If any prior material is disallowed, created a clean workspace and recorded what was excluded; do not assume a clean checkout alone resolves eligibility.
- [ ] Confirmed the approved demo scope and how prior work must be disclosed.

**Record:** Status ____ Date ____ Owner ____ Notes ___________________________________

## B. Google account, billing, model, and quota — hard gate for live Gemini

- [ ] Event Google account can sign in to Cloud Console, Cloud Shell/gcloud, AI Studio, and Antigravity as needed.
- [ ] Billing account is linked to the intended event project and can incur the planned demo cost.
- [ ] Billing identity verification/review is complete. User reported a verification review in progress on November 11; check the actual billing console again. A linked or `open` billing account does not itself establish that review or model quota has cleared.
- [ ] The intended Vertex AI API is enabled and the project/account is approved for the exact Gemini model.
- [ ] Gemini 3.5 Flash model ID, supported API, audio-input behavior, and regional endpoint are rechecked in official docs on November 19.
- [ ] Exact live request succeeds using the same project, model, API, and `asia-south1` location planned for deployment.
- [ ] Quota dashboard shows usable capacity for a short test; one 429 is a stop-and-investigate signal, not a reason to loop retries.
- [ ] A budget alert and spending limit/owner are agreed. Estimate Cloud Run warm-instance, Vertex, Exotel minutes, and model-load costs.
- [ ] Synthetic audio/text is used for AI Studio and account setup. Do not paste caller audio, phone numbers, personal data, or private transcripts into AI Studio or any unpaid API workflow.
- [ ] Runtime service account and least-privilege roles are ready; no downloaded key file is needed.

**Current known state:** The user reported billing review and earlier requests that failed or went silent. Treat live Gemini readiness as BLOCKED until the exact regional request passes. Do not assume the review is causing a 429 without provider evidence; confirm current quota and sanitized error details.

**Record:** Status ____ Date ____ Owner ____ Model/region checked ____ Notes _____________

## C. Region and privacy — hard gate for every live path

- [ ] The production service pins Vertex AI requests to `asia-south1`; config, logs, and a synthetic request confirm it.
- [ ] No automatic fallback to global, US, AI Studio API-key, or another unapproved processing location exists.
- [ ] Data flow, log fields, retention, and consent language are reviewed. Audio and transcript content are not logged or retained by default.
- [ ] Consent is obtained before each test call; a tester knows the call may use speech recognition, a model, and synthesized speech.
- [ ] Gemini 3.5 Live Translate's current region is verified. The candidate documented on November 11 is global-only and preview; mark translated calling BLOCKED unless a supported India-region option is verified and approved.
- [ ] Exotel's processing/telephony route and any cross-border forwarding are understood for the paths being tested.

**Record:** Status ____ Date ____ Owner ____ Notes ___________________________________

## D. Exotel telephone route — hard gate for live phone test

- [ ] Exotel account has sufficient positive balance, active voice service, and permission to use the intended test flow.
- [ ] Correct inbound test number, applet/flow, WebSocket address, and allowed destination are confirmed in the account.
- [ ] WebSocket authentication method is verified and the secret is stored in Secret Manager or the approved provider configuration.
- [ ] Cloud Run public ingress/auth behavior is tested with Exotel's actual connection method; no unauthenticated media endpoint is left open.
- [ ] Synthetic client validates Exotel message order, stream start/stop, PCM16 mono payloads, 8 kHz conversion, chunk sizes, keepalive, and close handling.
- [ ] A complete cloud synthetic test produces greeting audio and a spoken reply before placing a phone call.
- [ ] One consenting phone test confirms greeting, one question/answer, interruption/repeat behavior, audible error fallback, and normal close.
- [ ] A one-second disconnect, silence, 429, empty output, or queue drop is investigated before another live call.
- [ ] Outbound phone call permissions, caller ID, destination allowlist, consent, and cost are confirmed separately if that feature is in scope.

**Record:** Status ____ Date ____ Owner ____ Notes ___________________________________

## E. SMS route — independent hard gate

- [ ] Inbound SMS webhook or polling path is enabled and confirmed for this account; do not infer it from outbound API access.
- [ ] India DLT entity, header, and approved template requirements are satisfied for the intended message type.
- [ ] Outbound sender/header, callback delivery reports, and opt-out/help handling are tested.
- [ ] Webhook signature/authentication, idempotency, retry policy, Unicode, and duplicate handling pass synthetic tests.
- [ ] One consented end-to-end test passes without logging message content or phone numbers.

If incoming SMS is not supported by the account, mark SMS N/A or BLOCKED and keep it out of the live demo. Do not describe a mocked webhook as account-tested SMS.

**Record:** Status ____ Date ____ Owner ____ Notes ___________________________________

## F. Build workstation and tools

- [ ] Antigravity installed, signed in, and a fresh project/workspace can be opened.
- [ ] Current Antigravity permissions, agent controls, worktree behavior, and event restrictions reviewed.
- [ ] Git works; clean repository initialized; event branch and commit convention agreed.
- [ ] Required runtime, package manager, container tooling, gcloud CLI, and local test dependencies are installed and version-checked.
- [ ] `.gitignore`, secret handling, synthetic fixtures, and content-free logging rules are in place before agents or tools see the repository.
- [ ] Workstream owners, module/file boundaries, interface freeze, integration owner, and merge sequence are understood.
- [ ] AI Studio is used for synthetic prompt experiments only; production uses the verified Vertex AI regional integration.
- [ ] Backup network access, power, account recovery, and a no-live-model mock/demo path are ready.

**Record:** Status ____ Date ____ Owner ____ Notes ___________________________________

## G. Cloud Run deployment readiness

- [ ] Dedicated project, region `asia-south1`, billing state, and budget alert confirmed.
- [ ] Run, Cloud Build, Artifact Registry, Secret Manager, and Vertex AI APIs are enabled.
- [ ] Artifact Registry repository and Cloud Run runtime service account use least privilege.
- [ ] Image build excludes secrets, local caches, recordings, and personal test data.
- [ ] Cloud Run memory/CPU and startup behavior measured with Mithi loaded; initial 4 CPU/4 GiB is a lab estimate, not a fixed requirement.
- [ ] WebSocket timeout, concurrency, max instances, authentication, and state handling are validated for the actual session model.
- [ ] `/health`, synthetic WSS, content-free logs, alerting, revision pinning, and rollback are demonstrated.
- [ ] Exotel flow is pointed at the final revision only after the unrouted Cloud Run revision passes checks.
- [ ] Teardown, token rotation, traffic removal, and cost review owners are assigned.

**Record:** Status ____ Date ____ Owner ____ Revision/image _____________________________

## H. Mithi voice package readiness

- [ ] License and model card rechecked; model weights and dependencies are obtained from the intended source.
- [ ] Target runtime image can load Mithi in the chosen region and memory limit without a long unbounded cold start.
- [ ] Hindi/English voice quality and pronunciation are listened to by a consenting reviewer using synthetic text.
- [ ] Every additional language is marked supported only after end-to-end recognition, response, and speech tests pass.
- [ ] TTS latency and audio chunk framing are measured; fallback speech remains available for provider/model errors.

The model card's published performance is not a guarantee for this Cloud Run container. Measure in the exact runtime.

**Record:** Status ____ Date ____ Owner ____ Languages passed __________________________

## I. November 19 final go/no-go

Complete this final review the day before the event. Recheck organizer rules, Google billing review, model ID/region/quota, Exotel route, SMS prerequisites, and current docs. Record what is actually green:

| Path | Ready? | Evidence reference (no PII) | Decision |
|---|---|---|---|
| Local/mock build | ____ | ____ | ____ |
| Gemini in Vertex `asia-south1` | ____ | ____ | ____ |
| Inbound Exotel voice | ____ | ____ | ____ |
| Independent SMS | ____ | ____ | ____ |
| Translated external call | ____ | ____ | ____ |
| Cloud Run deployment/rollback | ____ | ____ | ____ |

Any red account/model/region gate means use mocks for that path. Never bypass the gate with a global endpoint, a personal API key, repeated paid retries, or an unapproved data route.

## Official references to recheck

- [Antigravity getting started](https://antigravity.google/docs/getting-started)
- [Antigravity permissions](https://antigravity.google/docs/permissions/)
- [Google AI Studio](https://ai.google.dev/aistudio)
- [Gemini API key safety](https://ai.google.dev/gemini-api/docs/api-key)
- [Gemini API terms](https://ai.google.dev/gemini-api/terms)
- [Gemini 3.5 Flash in Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash)
- [Gemini 3.5 Live Translate in Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate)
- [Google Cloud billing account setup and verification](https://docs.cloud.google.com/billing/docs/how-to/create-billing-account)
- [View and manage quotas](https://docs.cloud.google.com/docs/quotas/view-manage)
- [Exotel AgentStream WebSocket protocol](https://developer.exotel.com/docs/agentstream/websocket-protocol)
- [Exotel SMS API overview](https://developer.exotel.com/docs/sms-api/overview)
- [Mithi v1 Flash model card](https://huggingface.co/Oomni/mithi-v1-flash)
