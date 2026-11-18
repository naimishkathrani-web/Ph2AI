# MotaBhai Build Pack for November 20 and 21

Prepared November 11, 2026 | Working plan for the November 20–21 build event

This pack is the product and engineering guide for a fresh MotaBhai build. It separates what the product should do from what the current lab has actually demonstrated, and gives build, test, and Google Cloud deployment workstreams that can run in parallel. Review the prerequisites on November 19 and follow the organizer's current event instructions before using any prepared material.

## Read in this order

1. [Prerequisites and readiness](06_PREREQUISITES_AND_READINESS.md) — hard gates before building or calling Google services.
2. [Product requirements](01_PRODUCT_REQUIREMENTS.md) — users, product scope, requirements, and acceptance criteria.
3. [Architecture and technical design](02_ARCHITECTURE_AND_TECHNICAL_DESIGN.md) — system layers, data flow, state, and regional boundaries.
4. [Parallel build plan](03_PARALLEL_BUILD_PLAN.md) — task ownership and the November 20–21 sequence.
5. [Test plan](04_TEST_PLAN.md) — evidence required before calling a feature complete.
6. [Google Cloud deployment runbook](05_GOOGLE_CLOUD_DEPLOYMENT_RUNBOOK.md) — project setup, deploy, verify, rollback, and shutdown.

## Decisions to carry into the event

- Build the telephone and SMS product first. Use Google Antigravity as the code workspace and agent coordinator. Use Google AI Studio for prompt and model experiments with synthetic examples. Use Vertex AI from the production server for regional model requests.
- The current regional model candidate is Gemini 3.5 Flash through Vertex AI in Mumbai (`asia-south1`). It accepts audio input and returns text. The speech response is synthesized locally with Mithi TTS; the first supported launch languages should be limited to the languages that pass end-to-end tests.
- Do not send real caller audio to an endpoint whose processing region has not been verified. The documented Gemini 3.5 Live Translate endpoint is global-only as of this pack's preparation date. Because India-region processing is a product constraint, the translated-call feature is blocked until a supported India-region model or an explicitly approved alternative is verified.
- Independent SMS and a translated external call are part of the product proposal, but their account routes are not yet verified. Do not claim either one works until a real end-to-end test passes.
- The current phone lab is a feasibility prototype, not an event-ready product. It has exposed response timing, turn-taking, account-verification, quota, and SMS/outbound-routing dependencies. Start the event implementation from a clean repository if the rules require it.

## Event rules are a gate

Before using this pack onsite, confirm what the organizers permit participants to prepare, bring, or reuse. In particular, ask whether prewritten requirements, architecture, test cases, prompts, generated code, cloud resources, and prior telephony prototypes are allowed. If the rules restrict any item, follow the rules and disclose pre-event work as required. Rebuilding from an empty repository does not by itself resolve reuse or eligibility questions.

## Status language

Use these labels in the demo and final report:

| Label | Meaning |
|---|---|
| Planned | Product intent; no working evidence yet. |
| Locally tested | Passed with local code or synthetic fixtures. |
| Cloud tested | Passed against the deployed service using synthetic data. |
| Account tested | Passed through the actual enabled Exotel/Google account route. |
| Event build | Implemented during the November 20–21 event and recorded in event commits. |

Pre-event lab evidence is useful for planning and must not be presented as event-built work.

## Recheck before November 20

Model IDs, regional availability, quotas, Antigravity controls, event rules, Exotel SMS features, account verification, and cloud pricing can change. Re-open the linked official references in the prerequisite document on November 19 and record the confirmed values in the readiness checklist. Keep account IDs, tokens, API keys, phone numbers, call IDs, transcripts, and audio out of these documents and source control.
