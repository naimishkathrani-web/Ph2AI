# Exotel validation and buildathon preparation

Prepared 9 November 2026. Planning document, not a test report or an organizer permission statement.

## Purpose and source boundary

Use a separate copy of the currently deployed BadaBhai application to determine which telephone and SMS interfaces the actual Exotel account supports. Then select the smallest credible MotaBhai architecture, update the proposal using evidence, and prepare a reproducible build plan.

The user confirmed that the deployed server contains newer code than D:/Dev/BadaBhai, then identified GitHub as the source to use. The post-deadline-improvements branch was cloned at fe86518f04bf45e4824288a372cc759387730f1e into the lab. See BADABHAI_CODE_REVIEW.md for the current audit. No live server revision was independently queried.

Lab source location: D:/Dev/MotaBhai/practice/exotel-lab/.

The original BadaBhai checkout and deployed service are not lab mutation targets. Do not delete inherited code merely because it is not in the intended product; first establish a baseline, then remove or replace components in the lab with a clear reason.

## What is already known

| Item | Evidence and status |
|---|---|
| Inbound Exotel call to Meta assistance | User reports the deployed BadaBhai service works. Not independently retested here. |
| Latest deployed source matches local checkout | No: user says the deployed server is newer. |
| Google voice assistance, independent SMS and two-person translation | Proposed MotaBhai scope; not established by the existing inbound Meta demonstration. |
| Exotel outbound bidirectional WSS | Documented API capability; account entitlement and complete two-leg operation remain untested. |
| Original A mobile number displayed to B | Not established for this Exotel route. Record actual delivered caller ID separately from backend caller metadata. |

## Historical findings from the older local checkout (superseded where stated)

The latest GitHub audit supersedes the older half-duplex and archive observations below: it forwards actual audio during playback, implements voice interruption, and removes active call archiving. One-call/shared-status and absent outbound/SMS constraints remain. Keep this historical record separate from the latest-source findings:

- app/main.py exposes authenticated /exotel and /exotel/{connection_token} WebSocket routes.
- CALL_MODE=echo loops received audio back without invoking the AI pipeline. It can support a first transport check if preserved in the latest source.
- MAX_CONCURRENT_CALLS defaults to 1. Two telephone legs need sufficient application and provider capacity; increasing the variable alone does not implement a paired call.
- Call state and the dashboard include shared single-call state. A paired call needs distinct leg IDs and one parent session.
- The chatbot suppresses recognition input while it plays an answer. Reusing that half-duplex behavior unchanged would lose speech in a two-person translated call.
- Audio is PCM16 with recognized input rates of 8/16/24 kHz, and the existing adapter resamples for Meta recognition. Recheck actual provider metadata and Google model audio requirements.
- The inherited application has public transcript/dashboard behavior and optional PostgreSQL archiving. The lab must explicitly choose its disclosure and recording behavior, use no production database, and avoid invoking inherited archive/deployment code accidentally.
- No outbound origination or independent SMS handler was found in the older tracked application.

## Test sequence and evidence

Update 10 November 2026: local protocol, bidirectional routing, resampling, authentication, cleanup and mocked outbound-request checks have passed in the standalone lab (110 total tests, including inherited checks). A real localhost WebSocket rehearsal passed in both directions. These results cover the software part of step 1 only. All real Exotel account, phone, SMS, Google model and cloud-deployment tests below remain NOT RUN. Use designated consenting test participants and explicitly selected destinations. Start with short, bounded calls; never dial arbitrary numbers from speech recognition without confirmation.

| Step | Test | Evidence required before marking it passed |
|---|---|---|
| 0 | Audit latest source and establish lab configuration | Dated source/version record; startup behavior understood; separate port/endpoint; no production archive/database connection. |
| 1 | Local audio-protocol checks | Correct start/media/mark/clear/stop handling and supported audio format. Local simulation proves software behavior only, not Exotel entitlement. |
| 2 | Actual incoming A call in echo/tone mode | Incoming audio received and generated audio heard on A; actual format and lifecycle recorded without secret-bearing URLs. |
| 3 | Standalone outbound B call through Exotel | Request accepted, B rings, B hears generated audio, B speech returns to the backend, actual presented caller ID recorded. A call API success alone is insufficient. |
| 4 | Concurrent A and B legs | A remains connected while B rings/answers; two distinct streams are correlated to one session and independently controlled. |
| 5 | Two-way audio routing without translation | A speech is heard by B and B speech by A, without cross-session leakage or a mixed source fed back into itself. |
| 6 | Google voice Assist | One real phone call completes an assistance exchange using the selected Google services; codecs, interruption behavior and measured delays are recorded. |
| 7 | Two-person translated call | Both language directions work; each recipient hears intended translated speech; inputs use original speaker audio; no recursive translation of generated playback. |
| 8 | Independently initiated SMS | User starts by SMS without calling; backend receives sender/text; an actual custom AI reply arrives; a follow-up continues context. Verify account/template permissions, Unicode and message segmentation. |
| 9 | Lifecycle and failure handling | Busy/no-answer, caller cancellation while ringing, either participant hanging up, timeout and model disconnection stop/clean up the correct streams and calls. |
| 10 | Google Cloud rehearsal | The chosen Google Cloud deployment accepts real provider traffic, supports both legs, keeps secrets local, and has a documented restart/deploy process. |

Do not infer account-wide failure from a single negative test. Distinguish authentication/configuration, account entitlement, trial/KYC limits, telephone routing and application defects. Record the relevant sanitized provider error and the change needed to retest.

An initial SMS test that only sends the default provider template is not a pass for independent AI SMS. Receiving an SMS without delivering a permitted AI response is also incomplete.

## Architecture decisions after testing

1. If Exotel's inbound and outbound WSS paths pass the two-leg tests, implement the media controller directly. SIP and LiveKit are optional, not prerequisites.
2. If the API path lacks required control but the account offers a suitable SIP trunk, compare a self-hosted SIP/media component on Google Compute Engine with another enabled API route. Do not implement a complete SIP stack from scratch for the event.
3. If Exotel cannot supply the required second leg, add another provider only for the missing route. Verify the complete path, caller ID and use case with that provider.
4. If independent SMS or custom AI replies are unavailable on this account, investigate provisioning or a separate SMS route. SMS stays required V0 scope; it is not silently replaced with post-call notifications or moved to V1.
5. Keep the V1 smartphone app as future work in both entries. LiveKit may provide its app voice/video foundation and optional telephone bridge; ordinary chat storage, user accounts and explicit @Gemini participation remain application work.

Caller ID is a separate acceptance item. A working audio bridge does not prove that A's mobile number may be presented to B. Likewise, a provider's call-forwarding feature does not prove it works through the translation path.

## Evidence record format

For each test retain: date, source revision, account state (trial/KYC/paid as applicable), configuration names without values, test ID, expected result, observed result, sanitized error if any, measured timing and the next action. Keep participant numbers, credentials, recordings and full provider responses private.

Use statuses: user-reported, documented by provider, tested locally, tested on this account, failed with stated cause, or unresolved. Record pre-event results as pre-event work even if a later event implementation is rebuilt from an empty directory.

## Idea and startup/project submissions

Before 13 November, describe BadaBhai as disclosed prior work and state the actual preparation status of MotaBhai. If the lab proves something before submission, name that pre-event feasibility result and its limits; do not imply it was produced during the city buildathon.

The proposed V0 remains inbound Google voice assistance, independent two-way AI SMS and translated external voice calls. Scope is a proposal until tested; if a required route is still unresolved, state the dependency and planned route honestly. V1 app chat, optional @Gemini and translated app voice/video are future plans.

After evidence is available, update BUILDATHON_SUBMISSION.md, STARTUP_PROJECT_DETAILS.md, ARCHITECTURE.md and the organizer-template deck together. The earlier deck remains unsuitable for upload until revised.

## What preparation is established by published rules

The official programme requires advance idea, solution, architecture and pitch-deck submission and schedules city buildathons on 20–21 November. It accepts existing early-stage startups with a new product idea. The public page and linked general terms do not explicitly settle prior hackathon code reuse, pre-event prototyping, or which reference materials may be brought onsite.

Therefore documentation/architecture preparation is explicitly part of the application process, but permission to consult all prepared documents or code during the event has not been confirmed. Rebuilding in a new repository does not itself settle eligibility. Follow the organizer's detailed participant instructions when supplied.

Organizer clarification to obtain:

> I have a working Meta/Exotel prototype from an earlier hackathon. May I use it for private telephony feasibility tests before this event, then build the Google-based product onsite? What prior code, architecture notes and test documentation may I bring or reuse, and how should I disclose this work?

No organizer message has been sent by this preparation.

## Proposed preparation pack

Prepare these now, then use onsite only as permitted by the event instructions:

- Problem, user scenarios, V0 acceptance criteria and future V1 roadmap.
- Architecture and actual provider/model API references.
- Sanitized test evidence and confirmed account prerequisites.
- Fresh-implementation task list, dependency versions and deployment checklist.
- Demo script, sample non-sensitive prompts/SMS, failure-handling plan and presentation.
- Prior-work disclosure and a record of what was done before versus during the event.

Do not assume prewritten application code, generated implementation prompts, deployment scripts or prepared containers are permitted merely because they are packaged as documentation or templates. Ask the organizer about these if intending to bring them.

## Provisional 20–21 November build order

Subject to selection and event instructions; this is a work sequence, not a claim about the organizer's detailed hourly schedule.

20 November: confirm rules and allowed materials, establish the event baseline, build the Google Cloud gateway, complete inbound Google voice, bring up the independent SMS route, and establish the outbound second-leg connection.

21 November: integrate the two translation directions, finish lifecycle/error handling, run real phone/SMS acceptance checks, record a clearly dated demo, and reconcile the architecture, pitch and actual product status before submission.

Complete telephony/model account provisioning before the event where permitted; a two-day implementation plan should not depend on an unconfirmed same-day provider activation. Do not move required SMS to V1 if the schedule becomes tight: revise the plan or clearly report the incomplete result.

## Official references checked

- https://startupbuildathon.com/
- https://hack2skill.com/event/buildathon/tnc
- https://developer.exotel.com/docs/agentstream/connect-voice-ai
- https://developer.exotel.com/docs/agentstream/connect-voice-ai-flow
- https://developer.exotel.com/docs/agentstream/websocket-protocol
- https://docs.exotel.com/business-phone-system/create-a-trial-account
- https://support.exotel.com/support/solutions/articles/3000121074-how-to-get-response-from-your-customer-using-incoming-sms-2-way-messaging-deprecated
