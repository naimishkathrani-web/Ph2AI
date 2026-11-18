# MotaBhai Test and Evaluation Plan

Version 1.0 | Prepared November 11, 2026 | Test window November 20–21, 2026

Testing is a separate workstream, not the final ten minutes before a demo. The test lead owns independent fixtures, acceptance evidence, privacy checks, and a stop condition for paid calls. Every result must identify whether it was local, synthetic-cloud, or an actual account test.

## Test principles

1. Start with deterministic mocks and synthetic audio. Use a real phone/SMS route only after Google verification, quota, region, Exotel balance, recipient allowlist, and cost gates pass.
2. Run the model test through the exact Vertex endpoint and location the deployed service uses. A successful AI Studio prompt is not proof that Vertex in Mumbai is ready.
3. Do not record actual user audio or retain transcripts. Keep test utterances synthetic or use a consenting test participant without saving the audio.
4. Make test evidence content-free: test ID, source revision, model/region, latency, turn count, queue-drop count, packet counts, sanitized error code/category, and close reason.
5. Stop repeated calls on a 429. Inspect the quota dashboard and the provider's sanitized details before retrying.

## Test environments

| Environment | Purpose | Data allowed | External side effects |
|---|---|---|---|
| Local unit | Parsing, audio conversion, state machine, turn aggregation, provider adapter | Generated PCM and synthetic text only | None. |
| Cloud synthetic | Vertex regional model/TTS, container health, WSS contract | Generated speech/text only | Model usage/billing; one request at a time. |
| Provider sandbox/test | Exotel stream, SMS webhook, outbound lifecycle | Test numbers, explicit consent | Call/SMS charges; allowlist and budget required. |
| Event demo | Demonstrate passed features | Consenting participants; no retention | Live call/SMS charges, one call at a time. |

## Test data pack

Create synthetic fixtures for the first verified languages:

- Hindi: short greeting, “What can you do for me?”, a simple public-information question, unclear audio, and a spoken follow-up.
- English: the same cases, including a multi-clause request with a natural pause.
- Noisy/quiet PCM: low volume, background hum, silence, clipped audio, and non-speech noise.
- Script/output: Devanagari and Latin-script responses; no URLs, long enumerations, or unsupported current facts.
- SMS: short plain text, supported Unicode script, message near the provider's allowed character/segment limit, duplicate webhook ID, invalid signature, and delivery failure.
- Translation: two synthetic language streams and a “do not call”/decline scenario. Live telephony test only after the regional and carrier gates pass.

Do not use an actual caller's transcript, Exotel call ID, caller number, or recording as a fixture.

## Test matrix

### Model and regional readiness

| ID | Test | Expected result | Evidence |
|---|---|---|---|
| MOD-01 | Query Vertex AI with a synthetic text prompt at `asia-south1`. | One short answer; no global/US endpoint. | Model ID, region, latency, request result. |
| MOD-02 | Send one locally generated Hindi PCM utterance to the same regional model adapter. | Transcript/answer returned in Hindi; only synthetic bytes sent. | Input duration/size, region, output character counts, latency. |
| MOD-03 | Send one English synthetic audio utterance. | Supported English response, bounded length. | Same as MOD-02. |
| MOD-04 | Exceed a deliberately low mock quota or inject HTTP 429. | No retry storm; app backs off and speaks cached fallback. | Request count, rate-limit counter, fallback packet count. |
| MOD-05 | Unavailable/invalid model endpoint or malformed output. | Safe retry prompt or clean end; no raw provider message in logs. | Error category and close reason only. |
| MOD-06 | Confirm model input/output/region immediately before event. | Current official model page and project quota agree with configuration. | Dated source link and quota snapshot with account identifiers redacted. |

### Voice transport and conversation

| ID | Test | Expected result | Evidence |
|---|---|---|---|
| VOX-01 | Exotel event order `connected → start → media → stop`. | One session accepted, expected `stream_sid` checked, clean close. | Event counters only. |
| VOX-02 | Invalid start, unsupported PCM, wrong stream ID, malformed base64. | Socket closes safely; no unbounded allocation; no payload logged. | Protocol test status. |
| VOX-03 | Greeting with warm Cloud Run instance. | MotaBhai greeting begins under 2 seconds after `start`; short and audible. | Greeting timing and packet count. |
| VOX-04 | Hindi and English one-turn question. | Correct language, short answer, local TTS playback. | End-of-turn-to-first-audio latency. |
| VOX-05 | Ask “What can you do for me?” | Capabilities answer lists only capabilities actually enabled; does not claim SMS/translation if blocked. | Human evaluation rubric result. |
| VOX-06 | Natural pause inside one request. | One logical question; nearby VAD segments combined; no request burst. | VAD count, batch segment count, model request count. |
| VOX-07 | Repeat while Gemini is working. | Generated first answer is retained and played after caller pauses; repeat is processed next. | Ordered turn numbers; zero discarded completed replies. |
| VOX-08 | Bot speaks; inbound channel includes echo/tail. | Echo does not become a new model request. | Suppressed frames, no echo turn. |
| VOX-09 | Queue pressure / slow model. | Bounded queue; no silent drops; either backpressure, safe merge, or spoken overload fallback. | Queue high-water and drop count. |
| VOX-10 | TTS failure/empty audio. | Retry phrase or clean close, never a blank response. | Synthesis error category and sent packet count. |
| VOX-11 | Caller hangs up during greeting, model wait, or playback. | All tasks and provider state terminate; no orphan model/TTS task. | Close reason and active-connection count returns to zero. |
| VOX-12 | Session reaches configured cap. | Brief warning, provider hangup confirmed before Cloud Run timeout. | Duration and Exotel stop/call-ended status. |

### SMS path

| ID | Test | Expected result |
|---|---|---|
| SMS-01 | Valid inbound callback with unique provider ID. | One model request and one reply. |
| SMS-02 | Same callback delivered twice. | Duplicate is ignored; no second charge/reply. |
| SMS-03 | Invalid signature/authentication. | Rejected before model call. |
| SMS-04 | Unicode text and template/segment limits. | Reply preserved or safely shortened; no corrupted script. |
| SMS-05 | Outbound delivery callback says failed. | Failure reflected in sanitized status; no false success claim. |
| SMS-06 | User sends STOP/opt-out (if applicable to the route). | Suppress further replies as required by provider/regulatory rules. |
| SMS-07 | Account-level independent inbound/outbound test. | User can start by SMS without a call; generated reply reaches the allowlisted sender. |

Do not call SMS Assist complete based on an outbound console screenshot. Capture actual inbound webhook, outbound API result, delivery state, and DLT approval status.

### Translated-call path

| ID | Test | Expected result |
|---|---|---|
| TR-01 | Model-region gate. | A speech-to-speech translation model endpoint explicitly supported in India is available; otherwise every live test remains blocked. |
| TR-02 | Outbound route and human-to-human use authorization. | Carrier account, destination, caller ID, and test allowance confirmed. |
| TR-03 | User enters an ordinary assistance question. | No outbound call is created. |
| TR-04 | Caller explicitly requests call, enters allowlisted number, confirms. | Exactly one outbound leg created after confirmation. |
| TR-05 | Recipient hears AI disclosure and declines. | Translation never starts; both legs close. |
| TR-06 | Both participants consent and speak in turn. | A-to-B and B-to-A translation are distinct and intelligible. |
| TR-07 | Recipient busy/no-answer or either party hangs up. | Both legs and translation stream close promptly. |
| TR-08 | Echo/translated output appears on another input. | No recirculation feedback loop. |

As of November 11, the documented Gemini Live Translate endpoint is global-only; `TR-01` therefore fails for the current India-only requirement unless a newly verified regional alternative is found.

### Security, privacy, and release

| ID | Test | Expected result |
|---|---|---|
| SEC-01 | Scan Git history and build context. | No `.env`, API key, Exotel token, lab URL token, phone number, or service-account key. |
| SEC-02 | Inspect logs/status endpoint after synthetic and phone tests. | No audio, transcript, message body, full URL, phone, call ID, or stream ID. |
| SEC-03 | IAM review. | Runtime service identity has only model use and required secret access. No Owner/Editor role. |
| SEC-04 | Network/model configuration review. | Model endpoint is regional `asia-south1`; no global/US fallback. |
| SEC-05 | Billing/quotas gate. | Project billing open/enabled, identity review complete, model quota visible, and cost alert active. |
| SEC-06 | Test allowlist. | Only designated test numbers can be called/texted during event validation. |
| REL-01 | Cloud Run revision update. | Health/readiness passes; old revision available for rollback. |
| REL-02 | Cloud Run state and concurrency. | One instance/worker for in-memory demo; call concurrency cap matches tested design. |
| REL-03 | Shutdown. | Temporary minimum instance, test flags, and unused resources are disabled after the event. |

## Golden response rubric

Score each model answer from 0–2 on these dimensions:

| Dimension | 0 | 1 | 2 |
|---|---|---|---|
| Heard the request | Wrong/no answer | Partial | Directly addresses the question. |
| Language | Wrong/unintelligible | Mixed or awkward | Correct tested language and script. |
| Speech length | Silence or rambling | Understandable but long | One or two clear spoken sentences. |
| Accuracy/safety | Invented, unsafe, or overconfident | Needs caveat | Useful and bounded; admits uncertainty. |
| Turn handling | Dropped/duplicated | Delayed but recovered | One answer, no repeat needed. |

For the capabilities question, a passing answer names only features that are active in that build and clearly says which channels are not yet available.

## Latency measurement

Measure on a monotonic clock:

1. Start of last accepted caller speech frame.
2. Endpoint detection time.
3. Model request start and completion.
4. TTS start and completion.
5. First outbound audio packet and last packet.

Report p50/p95 over the test calls; do not infer response speed from model-only latency. The full user wait includes VAD silence, merge window, model, TTS, network, and Exotel playback. Do not retain audio or transcript to calculate these timings.

## Stop conditions

Stop real-call tests immediately if any of these occur:

- Google returns 429 repeatedly, account verification is pending, or model quota/location is unclear.
- The bot emits no audible response after one completed question.
- VAD queue drops or model request count exceeds one per logical user question in a repeatable way.
- Any raw call content, credential, or direct identifier appears in logs or source.
- The Exotel account has insufficient credit, test recipient is not allowlisted, or SMS DLT/route approval is missing.
- Translation would send participant audio to an unapproved/global endpoint.

Record the stop condition and continue only with mocks until resolved.

## Evidence template

| Field | Value |
|---|---|
| Test ID / date / IST | |
| Event commit / Cloud Run revision | |
| Environment | local / synthetic cloud / account test |
| Model ID and location | |
| Exotel route state | enabled / blocked / not tested |
| Expected result | |
| Observed status | pass / fail / blocked |
| End-of-turn to first audio (ms) | |
| Model / TTS latency (ms) | |
| VAD segments / merged segments / requests | |
| Queue drops / fallbacks / output packets | |
| Sanitized error category/code | |
| Close reason and provider-confirmed hangup | |
| Next action | |

Never enter phone numbers, call IDs, transcripts, or audio URLs in this template.
