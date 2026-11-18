# Ph2AI MVP implementation status

Updated 18 November 2026. The inbound voice path now uses Gemini 3.8 Live with Google Search grounding, deployed to Cloud Run revision `ph2ai-mvp-00006-jc9` in `us-central1`, with 100% of service traffic. Health and readiness pass. Authenticated model checks connected, returned streamed audio, and received Google Search grounding for a current-jobs query; no real Exotel acceptance call has passed. SMS and translated calls remain outside this update.

| Path | Current implementation | Passing evidence | Remaining gate |
|---|---|---|---|
| Inbound voice assistant | Exotel WebSocket audio adapter, a fixed prerecorded Ph2AI welcome and US-processing disclosure, press-1 consent, then a direct US-region Gemini Live conversation with Google Search grounding for current questions. No caller name, assistant name, language, or voice setup is requested. Gemini handles speech activity and interruptions in the live session; replies do not require a separate TTS request. | Local tests cover voice transport and the packaged recording. Authenticated Gemini Live checks returned streamed audio and Google Search grounding for a current-jobs query. Revision `ph2ai-mvp-00006-jc9` was ready and received 100% of traffic before this update. No Exotel telephone audio has been tested with the prerecorded greeting. | Deploy this revision, then place a real test call. Measure time to first answer, search delay, interruption, and phone audio quality. |
| Independent SMS assistance | Inbound webhook, US Gemini reply adapter, Exotel sender, opt-in/STOP state, and Firestore-backed duplicate-event suppression are implemented locally. A first message is not sent to AI until the sender replies YES. Disabled by default. | Local tests cover opt-in, STOP, webhook authentication, and duplicate suppression. No account SMS route, message delivery, reply, or follow-up has passed. | Verify actual inbound webhook shape/authentication, DLT sender/template and generated-reply permission; configure Exotel and test delivery plus follow-ups. |
| Translated outbound call | Local, disabled implementation opens two streaming `gemini-3.5-live-translate-preview` sessions, one per direction, after caller and recipient consent. The model endpoint is global-only and the app requires an explicit acknowledgement of that processing location. Urdu is in the keypad menu based on documented model support. | Code and protocol unit tests only. Model access, streaming audio, language quality, latency, Cloud Run cross-instance routing, and a real translated call are unverified. | Add shared call coordination/audio relay or isolated service routing, verify model access and the global processing disclosure, then test with consented allowlisted phones. Keep translated calling disabled and do not apply its scaling settings to the live inbound service. See [translated-call deployment gate](TRANSLATED_CALLS.md). |

## Google account check

On 12 November, the active account could access the configured Google Cloud project. Vertex AI is enabled and billing is linked. A low-token Gemini 3.5 Flash request and a short Gemini 3.8 Flash TTS request succeeded in the US multi-region. This verifies basic model access at that point in time, not production quota, concurrency, call latency, or audio quality. See [Google model verification](GOOGLE_MODEL_VERIFICATION.md).

## Remaining deployment work

- Firestore is enabled with a `us-central1` database. The dedicated Ph2AI runtime identity has Vertex AI User and Datastore User roles.
- Ph2AI is deployed at `https://ph2ai-mvp-jqrcwks25q-uc.a.run.app` in `us-central1`; revision `ph2ai-mvp-00006-jc9` receives 100% of traffic. The existing Mumbai Exotel practice service remains separate.
- The Exotel voice URL was saved in `badabhai1 Landing Flow` on 12 November. The update showed a saved confirmation; the flow still needs an end-to-end test call.
- The Exotel account remains a trial account. It blocks new SMS templates and its requested SMS sender ID is not yet approved. No payment or account upgrade was made.
- Recheck Exotel account balance, flow status, outbound destination permissions, and SMS/DLT setup before any real call or message.

## Product boundaries

- Ph2AI owns the session orchestration, onboarding, profile consent, AI experience and translation control.
- Exotel or another authorized carrier must provide PSTN connectivity for ordinary phone numbers.
- Translation code now targets Gemini 3.5 Live Translate Preview at the global endpoint. It is not enabled or deployed; its regional processing and preview status are documented in [translated-call deployment gate](TRANSLATED_CALLS.md).
- Firestore stores only caller preferences after explicit consent; call audio and transcripts are not persisted.
- Buildathon forms and submission deck/documents remain pending the user's slide review.
