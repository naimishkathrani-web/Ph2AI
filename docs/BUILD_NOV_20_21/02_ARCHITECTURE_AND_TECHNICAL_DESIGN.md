# MotaBhai Architecture and Technical Design

Version 1.0 | Prepared November 11, 2026 | Revalidate model and provider details November 19

This design keeps voice, SMS, and translated calls as separate product paths over shared safety, model, telemetry, and deployment services. It recommends one regional Google Cloud application for the two-day demonstration and makes unresolved account or data-location dependencies visible before implementation.

## Design goals

1. Build one testable vertical slice at a time, with contracts between telephony, session control, model, and speech layers.
2. Keep production model requests explicitly pinned to Vertex AI `asia-south1` while India-region processing is required.
3. Keep audio and transcript content transient; persist only necessary, consented preferences after a separate decision.
4. Prevent caller-turn fragmentation, dropped replies, audio feedback loops, repeated model charges, and unexplained silence.
5. Use provider adapters so Exotel account limits do not become product logic.
6. Make every capability status measurable and honest: planned, local, cloud, account, or event-tested.

## Recommended deployment shape

Start with a modular Python/FastAPI application in one container on Cloud Run in Mumbai. Use one worker and a maximum of one instance during the demo while call and bridge state stays in memory. Use Artifact Registry for the image, Cloud Build for a repeatable build, Secret Manager for credentials, and Cloud Logging/Monitoring for content-free operations. A separate service per feature is not necessary for a two-day vertical slice; keep clean internal modules so SMS or translation can be split later.

```mermaid
flowchart LR
    Caller[Caller phone] <-->|8 kHz PCM over WSS| Exotel[Exotel Voicebot / AgentStream]
    Exotel <-->|WSS| Ingress[Cloud Run regional service<br/>asia-south1]
    Ingress --> Session[Session controller<br/>VAD, endpointing, state]
    Session --> Assist[Voice Assist adapter]
    Assist --> Vertex[Vertex AI Gemini 3.5 Flash<br/>regional endpoint, audio in / text out]
    Assist --> TTS[Local Mithi TTS<br/>Hindi/English at launch]
    TTS --> Session
    Session --> Exotel

    SMSPhone[SMS user] --> SMSProvider[Provisioned inbound SMS route]
    SMSProvider --> SMSAdapter[SMS adapter / webhook]
    SMSAdapter --> Vertex
    Vertex --> SMSAdapter
    SMSAdapter --> SMSProvider

    Caller -->|explicit call request| CallControl[Outbound call controller]
    CallControl --> Carrier[Approved outbound carrier]
    Carrier --> Recipient[Recipient phone]
    CallControl -. blocked until model/data region and provider pass .-> Translate[Two isolated translation directions]
    Translate -. regional model required .-> Vertex

    Build[Antigravity workspace + Git] --> CI[Cloud Build]
    CI --> Registry[Artifact Registry]
    Registry --> Ingress
    Secrets[Secret Manager] --> Ingress
    Ingress --> Telemetry[Content-free logs and metrics]
```

The translation arrows are intentionally dashed: the current Google Live Translate candidate is documented as global-only. Do not activate that path when India-only model processing is required.

## Runtime layers

| Layer | Responsibility | Boundary and invariant |
|---|---|---|
| 1. Telephony ingress | Exotel applet connects the inbound phone call and streams PCM over authenticated WSS. | Validate event order, stream ID, sample rate, bit depth, channels, and payload size. Do not log stream/call IDs or caller number. |
| 2. Audio transport | Convert Exotel 8 kHz mono PCM16 to the model's required audio sample rate and convert speech output back to 8 kHz. | Use explicit resampler state; keep audio frames in memory only; validate even byte count and supported formats. |
| 3. Turn/session controller | Greeting, VAD, endpointing, queueing, caller interruption policy, timeouts, and per-call lifecycle. | One logical user turn should cause at most one model request in the normal case. A new input while a reply is being generated must not discard that reply. |
| 4. Product adapters | Voice Assist, independent SMS Assist, and gated two-leg call control. | Keep intents and call state separate; a question must never start a telephone call. |
| 5. Model gateway | Vertex AI Gemini request, model/version choice, regional endpoint, bounded retries, output validation, and safe error classification. | Set `project` and `location=asia-south1` explicitly. Do not silently fall back to `global`, US, or AI Studio API-key routing. |
| 6. Speech generation | Local Mithi TTS for selected response language, including pre-rendered greetings and error phrases. | The model returns text; TTS failure must be observable and must trigger a short fallback or clean termination. Do not claim all 11 model-card languages until speech and model input pass tests. |
| 7. Outbound media/call control | Return speech on Exotel's current WSS; use a separately approved API/provider adapter for a second phone leg. | Keep source audio A-to-B and B-to-A isolated; no conference mix, translated-audio feedback, or caller-ID promise without provider evidence. |
| 8. Messaging | Provider webhook authentication, inbound message validation, idempotency, model response, DLT-compliant send, and delivery status. | SMS is an independent entry path. Store no message body by default; retain provider IDs only as long as required for idempotency. |
| 9. Data and preferences | Ephemeral call/message context; optional language preference only after consent and privacy review. | No audio/transcript storage for the event build. A number is not a verified user identity. |
| 10. Platform and operations | Cloud Run, Cloud Build, Artifact Registry, Secret Manager, IAM, budgets, and content-free telemetry. | Least privilege, explicit region, one demo instance while state is in memory, revision-based rollback. |

## Regional processing design

### Voice Assist and SMS

- Candidate: Vertex AI Gemini 3.5 Flash, model `gemini-3.5-flash`, location `asia-south1`.
- Input: one caller turn as mono PCM audio; output: short text response.
- Speech output: local Mithi v1 Flash inside a Mumbai-hosted container. Mithi outputs 24 kHz mono; convert to the Exotel media format.
- Model and region were tested with synthetic input before this document was prepared. The newest actual phone tests still exposed turn-taking and provider-error behavior; they are not a successful acceptance test.
- The supported-model list is time-sensitive. Recheck the exact model, audio modality, endpoint, data-location controls, usage/quota, and rate limits on November 19.

### Translated external voice

The proposed model `gemini-3.5-live-translate-preview` is documented as preview and global-only. It is not a Mumbai route. The product must not send either participant's phone audio to this endpoint unless the owner explicitly approves the processing location after reviewing the event/user promise. Under the current India-only design, mark the feature blocked until a Mumbai/India-region speech-to-speech option passes the same synthetic and real-call checks.

### AI Studio and Antigravity

- **Google Antigravity:** source workspace, agent planning, isolated worktrees, implementation, test execution, and diff review. Agents may not push, deploy, rotate secrets, change IAM, or place paid calls without a human review step.
- **Google AI Studio:** prompt iteration, model behavior comparison, and small prototype experiments using generated sample text/audio. A generated app must be reviewed and moved into the event Git repository before it becomes a deployable service.
- **Production requests:** use the Vertex AI server-side client with a regional location. Do not put a Gemini key in a browser or use AI Studio as a proxy for a phone call. The terms for unpaid Gemini API/AI Studio use can allow submitted content to be used to improve services; never put caller content or secrets in unpaid experiments. See [Gemini API terms](https://ai.google.dev/gemini-api/terms) and [Google Cloud AI trust and transparency](https://cloud.google.com/security/compliance/ai-trust-and-transparency).

## Voice turn sequence

```mermaid
sequenceDiagram
    participant P as Caller
    participant E as Exotel Voicebot
    participant S as MotaBhai session
    participant V as Vertex Gemini (Mumbai)
    participant T as Local TTS
    S->>E: Accept WSS and validate start
    S->>T: Load cached short greeting
    T-->>S: PCM speech
    S->>E: Greeting audio
    E-->>S: Caller audio frames
    S->>S: VAD + silence endpoint + combine nearby segments
    S->>V: One synthetic-safe audio turn / production caller turn
    V-->>S: Validated text response
    S->>T: Synthesize while preserving answer state
    T-->>S: PCM speech
    S->>E: Pace audio; ignore playback echo in inbound turn detector
    E-->>P: Spoken response
    S->>S: Return to listening or play a spoken fallback
```

### Voice call state machine

`CONNECTING → GREETING → LISTENING → ENDPOINTING → THINKING → SPEAKING → LISTENING`

Error transitions go through `RECOVERING` and attempt one short spoken fallback. `CALL_END` is terminal and must close the app socket and Exotel leg. Session timeout should be shorter than the Cloud Run request timeout; send a brief warning before timeout and confirm the provider hangup. The current prototype uses a ten-minute Cloud Run timeout and a slightly shorter bot cap; re-evaluate the cap against event/demo needs and cost.

### Turn-control invariants

1. A caller turn is assembled with VAD and a silence endpoint. Nearby segments are combined before a model request.
2. Only the Exotel reader task receives from the WebSocket; only the session's send path writes outgoing media.
3. While generated audio is playing, suppress inbound playback echo and its tail. The demo is half-duplex unless a tested echo-cancellation/barge-in design replaces this policy.
4. A reply that finishes generation is not discarded because the caller repeats a question while the model is working. Wait for caller silence, play the saved reply, then process queued follow-up speech.
5. A 429, malformed text, timeout, or TTS failure does not leave the caller in unexplained silence. Back off, produce one bounded fallback, and avoid repeated model calls for fragments of one turn.
6. Diagnostics may include model latency, synthesis latency, speech-segment count, queue drops, audio packet count, model error code/category, and disconnect reason. They must not contain content or direct identifiers.

## Provider contracts

### Exotel AgentStream

Use the Voicebot applet for bidirectional audio, not the one-way Stream applet. Handle `connected`, `start`, receive `media`, `dtmf` if used, `mark`, and `stop`; send `media`, `mark`, and `clear` only where the applet supports them. Exotel documents raw PCM16 mono, normally 8 kHz, transported as base64, with send payload chunks at least 3,200 bytes and a maximum session duration of 60 minutes. Confirm the account's actual event cadence and format from a sanitized test. Reference: [Exotel WebSocket protocol](https://developer.exotel.com/docs/agentstream/websocket-protocol).

### SMS provider

Define a provider-neutral webhook: authenticated sender, provider message ID, destination/sender identity, message text, receive timestamp, and delivery state. Reject unauthenticated callbacks, dedupe on provider ID, cap message size, and do not log body or phone numbers. For India, verify DLT entity, header, and template requirements with the selected provider. Exotel's SMS API documents Mumbai regional endpoints and DLT requirements: [Exotel SMS API](https://developer.exotel.com/docs/sms-api/overview). Account-level inbound SMS behavior remains unverified.

### Outbound voice provider

Define operations for `create_leg`, `answer/status`, `start_media`, `hangup`, and callback verification. Require an explicit allowlist during tests. Do not use the end user's original number as caller ID unless the provider explicitly authorizes and demonstrates it. Keep the incoming leg connected while the outbound leg is created. Confirm caller ID, destinations, account balance, concurrency, media location, and cancellation before any live test.

## Data objects and retention

| Object | Fields kept in memory | Persist? |
|---|---|---|
| Voice session | random internal session key, language, call state, timestamps, bounded turn buffer, model/speech timing | No after call. No raw audio/transcript. |
| SMS request | provider message ID for dedupe, sanitized route state, bounded message/response in memory | No body by default. Provider ID retention only if required and documented. |
| Language preference | caller line and preferred BCP-47 language | Not in the two-day baseline. If added later, obtain consent, document TTL/access/deletion, and recognize shared-line risk. |
| Operational metric | region, model/version, latency, request count, sanitized error category, audio-byte/chunk counts, close reason | Yes, content-free only, with a short retention period. |

## Security and operational controls

- Use a dedicated Cloud Run runtime service account. Grant `roles/aiplatform.user` for model calls and `roles/secretmanager.secretAccessor` only on required secrets. Do not grant Owner or Editor to runtime services.
- Cloud Build needs artifact write permission; keep build identity separate from runtime identity. Use Artifact Registry and Cloud Build rather than uploading local credentials.
- Store Exotel tokens, lab auth, and other credentials in Secret Manager. Rotate only with a written rollback plan.
- Require authenticated Exotel WebSocket URLs/tokens and validate event shape and stream ID before processing audio.
- Set Cloud Run maximum instances to one for the in-memory event demo. Increase only after state handling, idempotency, quotas, and concurrent call tests pass.
- Logs and metrics must be content-free. Disable request logging for paths that embed tokens; do not include URL paths in exported logs.
- Set budget alerts and a strict test-recipient allowlist. Do not create load tests against paid model or phone routes without a cost bound.

## Key decisions and open architecture records

| ID | Decision or open item | Current position | Revisit when |
|---|---|---|---|
| ADR-01 | Production model integration | Vertex AI regional client, `asia-south1`; no global fallback. | Recheck model availability/quota before event. |
| ADR-02 | Live speech output | Local Mithi TTS for first verified languages. | If measured p95 latency or quality fails, evaluate another India-hosted TTS route. |
| ADR-03 | State for demo | In-memory, one Cloud Run instance. | Before more than one instance/concurrent call. |
| ADR-04 | Translated-call model | Global-only Live Translate is blocked by India processing requirement. | Only after regional alternative and privacy approval. |
| ADR-05 | SMS route | Provider adapter is required; account path unresolved. | Before SMS implementation/integration. |
| ADR-06 | Outbound carrier | Provider remains open; Exotel is a candidate only if its account supports the route. | Before translated call build. |
| ADR-07 | Persistent caller preferences | Excluded from event baseline. | After consent, privacy, deletion, and shared-line design. |

## References checked November 11, 2026

- [Gemini 3.5 Flash model page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash) — supported input/output and regions.
- [Gemini 3.5 Live Translate model page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate) — preview and global-only region listing.
- [Mithi v1 Flash model card](https://huggingface.co/Oomni/mithi-v1-flash) — 11 listed languages, 24 kHz output, CPU support, Apache 2.0 license, and speed/quality limitations.
- [Google Antigravity getting started](https://antigravity.google/docs/getting-started), [rules](https://antigravity.google/docs/rules/), and [permissions](https://antigravity.google/docs/permissions/).
- [Exotel AgentStream WebSocket protocol](https://developer.exotel.com/docs/agentstream/websocket-protocol).
- [Cloud Run WebSockets](https://docs.cloud.google.com/run/docs/triggering/websockets) and [request timeout](https://docs.cloud.google.com/run/docs/configuring/request-timeout).
