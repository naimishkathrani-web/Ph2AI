# Ph2AI MVP test runbook

Updated 18 November 2026. This runbook separates local checks from tests that send paid model requests, real SMS, or telephone calls. Use synthetic audio and allowlisted test numbers only. Never put message text, phone numbers, call IDs, audio, or the token-bearing WebSocket URL in screenshots or logs.

## 1. Prepare the local environment

From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .[voice,dev]
```

Python 3.11 or 3.12 is required by the current PCM resampler. Python 3.13 is not supported. The command installs the app, VAD support, pytest, and the WebSocket client used by the synthetic echo probe.

## 2. Run the free, local test suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The suite uses synthetic data and mocks. It checks:

| Test | What it covers |
|---|---|
| Audio resampling / chunking | PCM16 alignment, resampling and provider-sized packets |
| Provider protocol | Exotel event metadata, bounded base64 audio, outbound packet shape |
| Welcome | A fixed Ph2AI greeting and Google US-processing disclosure plays when the Exotel media stream starts; no setup questions are asked |
| Live voice | Bidirectional audio stream, interruption handling, no spoken transcript echo, and grounded Google Search for current questions |
| Model response parser | JSON/plain-text responses and empty-answer rejection |
| Readiness | Voice setup state and truthful disabled-translation status |
| Bridge | Ordered audio in each direction and cleanup of both legs |
| Translation configuration | Feature disabled by default, allowlist checks, API request shape with recording off |
| SMS duplicate | One model/reply for a repeated provider message ID |
| SMS auth and consent | Authentication, message ID requirement, YES gate and STOP opt-out |

Expected result: all tests pass. A failing local test is a stop; fix it before deploying or placing a call.

## 3. Start the service locally

Create a private `.env` from `.env.example` and set random values for `MOTABHAI_VOICE_TOKEN` and `MOTABHAI_BRIDGE_ID`. Use Google Cloud Application Default Credentials if you enable Firestore or model calls. Keep `MOTABHAI_SMS_ENABLED=0` unless the SMS account route and DLT setup have already passed review.

```powershell
Copy-Item .env.example .env
# Edit .env locally; do not paste secrets into chat or commit the file.
.\.venv\Scripts\python.exe -m uvicorn motabhai.server:app --env-file .env --host 127.0.0.1 --port 8080 --workers 1 --no-access-log
```

In a second PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
Invoke-RestMethod http://127.0.0.1:8080/readiness
```

Expected: health is `ok`; readiness reports whether voice/SMS/profile configuration is present. Translated calls remain `false` until Exotel credentials, caller ID, public WSS URL, and both test numbers are allowlisted.

## 4. Exercise the audio transport without a phone or AI request

Set `PH2AI_ECHO_WSS_URL` privately to the service's `/internal/transport/echo/<MOTABHAI_VOICE_TOKEN>` URL, using `ws://127.0.0.1:8080` locally or `wss://` for Cloud Run. Do not print or share the URL; it contains the access token.

```powershell
$env:PH2AI_ECHO_WSS_URL = 'ws://127.0.0.1:8080/internal/transport/echo/<your-token>'
.\.venv\Scripts\python.exe tests\smoke_echo.py
Remove-Item Env:PH2AI_ECHO_WSS_URL
```

Expected: `PASS` and 6,400 bytes returned. This is only a synthetic transport check; it does not validate Gemini, the Exotel flow, or a telephone call.

## 5. Verify the deployed voice path

First check the deployed service's `/health` and `/readiness` endpoints. Confirm voice is configured and the deployment is the intended revision. Confirm Exotel has enough test credit, the flow is enabled, the approved AI-processing disclosure is correct, and only a consenting allowlisted test phone will call.

Place one short test call and proceed in this order:

1. **Consent decline:** do not press 1. Confirm no AI conversation starts and the call ends safely.
2. **Consent accepted:** call again and press 1 only after hearing the prerecorded disclosure. Confirm Gemini begins listening without another greeting or setup question.
3. **Direct conversation:** ask a question immediately, interrupt one answer naturally, and ask a follow-up. Confirm Gemini responds to the follow-up without repeating the question.
4. **Voice persistence:** say “remember this voice” with your selection. Confirm the answer acknowledges saving, then make a later call and verify the selected voice is used. Without that request, confirm no profile is written.
5. **Conversation and search:** ask a short everyday question and a current question such as “find jobs available today near [city].” Confirm the everyday answer starts promptly, does not repeat the question, and the job answer names current sources/listings. Try a natural interruption and follow-up.
6. **Language:** ask one short question in a supported non-English language. Confirm a concise answer in that language.
7. **Fallback / hangup:** hang up during playback on a separate call. Confirm clean close and no continued playback.
8. **Status review:** inspect `/ops/status` with the lab token. Check counts, barge-ins, and sanitized error categories only; do not save or share the secret-bearing request URL.

Stop after any unexplained silence, repeated 429, unexpected audio retention, or wrong processing disclosure. Do not retry paid calls until the cause is understood. A successful synthetic model request or echo probe does not count as a real-call pass.

## 6. SMS acceptance tests

SMS is disabled by default. The open Exotel account is a trial: its dashboard refused new SMS templates, and the sender-ID page says the requested sender ID is still awaiting approval. Exotel's current help page also says incoming SMS is unavailable, so the existing inbound webhook needs a different, provisioned SMS carrier for independent initiation. Verify this against the actual account before enabling the route.

For outbound India SMS, provision the sender as a Principal Entity on a DLT portal, get an approved sender ID/header and registered templates, and configure those IDs on Exotel. Exotel maps service-explicit traffic to `transactional_opt_in`; it maps `promotional` to content actually intended as promotion. Ph2AI's user-requested AI answer is a service response, not a promotion campaign. The generated answer is limited to 30 characters because Exotel's DLT guidance limits each `{#var#}` replacement to 30 characters. The current code uses the fixed prefix `Ph2AI service reply: ` and requires separate DLT template IDs for consent, opt-in, STOP, and reply. Register the matching template with the user's legal entity/brand before sending. TRAI requires at least 30% fixed content and restricts the intent of the variable part, so confirm that a short answer variable is approved for this use case with Exotel/the telecom provider. [Exotel's DLT scrubbing guidance](https://support.exotel.com/support/solutions/articles/3000102659-how-to-send-sms-using-exotel-with-dlt-template-scrubbing-) · [TRAI sender guidance](https://www.trai.gov.in/advice-to-senders).

Configure the verified IDs and credentials in Secret Manager for deployment; do not paste API credentials in a command. Do not switch on the route while the account is trial-only or the inbound path, sender, or templates remain unapproved.

When that gate passes, use one allowlisted test handset and run:

1. Send a first message without opting in. Confirm it receives the disclosure/YES prompt and that its text is not sent to Gemini.
2. Reply `YES`. Confirm the processing disclosure and opt-in state.
3. Send one short English and one supported-script question. Confirm one concise reply each and intact Unicode.
4. Replay the same provider webhook ID once in a provider sandbox or controlled test. Confirm no duplicate model request/reply.
5. Send `STOP`. Confirm a pause message and no further AI processing until the user explicitly opts in again.
6. Verify Exotel's delivery state and DLT-approved template for every outbound message. Do not treat an HTTP success alone as delivery proof.

The actual carrier's callback shape and message ID field must be confirmed before it is connected; the service currently accepts common provider ID keys (`SmsSid`, `MessageSid`, `MessageId`, `message_id`, or `id`). Firestore TTL cleanup should be enabled on `sms_webhook_events.expires_at`.

## 7. Translation and remaining release gates

Translated calling now has a local implementation behind a disabled-by-default gate. It uses two streaming sessions of the [Gemini 3.5 Live Translate preview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate), which is available only at Google's global endpoint and is not restricted to US or India processing. The flow starts only when a caller presses 9, chooses their language, enters a number, chooses the recipient's language, and confirms; both numbers must be allowlisted. Both people hear the global-processing disclosure and must consent before their audio is sent to Live Translate. Exotel's [Connect Voice AI API](https://developer.exotel.com/docs/agentstream/connect-voice-ai) supplies the outbound recipient stream. No model stream or real call has been tested. Keep the flag off until a shared relay/isolated service design is complete, Google model access and latency are checked, credentials and caller ID are stored in Secret Manager, the allowlist is restricted to consented test phones, and both-leg consent/teardown pass an end-to-end call.

Other provider-dependent tests still needing live evidence:

| Test area | Required result before calling it passed |
|---|---|
| Vertex/model | Synthetic English and Hindi requests through the deployed US-region Vertex configuration; bounded answers, measured latency, and no repeated quota failures |
| First/returning voice call | The numbered call steps above pass on Exotel with no content saved in logs |
| SMS | Independent inbound route, explicit opt-in, generated reply delivery, duplicate suppression, Unicode, STOP, and DLT approval |
| Operations/security | Correct Cloud Run revision, one-instance limit for in-memory call state, no secret/request-path logging, runtime IAM and budget reviewed |

Record evidence as test ID, date, environment, revision, model/region, timings, counts, and sanitized result only. Never include message bodies, transcripts, phone numbers, stream IDs, or credentials.
