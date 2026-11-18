# Translated outbound calls: streaming model and deployment gate

The translated-call manager keeps its call record, consent state, and both media-leg handles in process memory. Cloud Run can route the caller WebSocket and Exotel's separate recipient WebSocket to different instances. If that happens, the recipient instance cannot find the call record created by the caller instance, so setup fails or the legs cannot be joined. Session affinity is not a correctness guarantee for separate WebSocket requests.

## Model path

The local implementation now opens two independent Gemini Live API sessions using `gemini-3.5-live-translate-preview`: caller-to-recipient and recipient-to-caller. Each session receives 16 kHz mono PCM in 100 ms chunks and streams 24 kHz translated audio back to the other Exotel leg. Google documents over 70 supported languages, including Urdu. The code does not send transcripts to the application and does not use a separate Gemini TTS request for translated speech.

This is a **Preview** model available only at the `global` endpoint. Model processing is not restricted to the United States or India. Both the caller and recipient hear this processing location before consent. The route is fail-closed unless `MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK=1`; the feature also remains disabled by default. Preview availability, quota, account access, language quality, and real call latency have not been verified for this project.

## Controlled Buildathon mode

The user has explicitly accepted the global-processing endpoint and the single-instance constraint for a low-volume Buildathon demo. The Cloud Run service is expected to use one warm instance, a one-instance maximum, concurrency 80, and session affinity. These settings reduce the chance that separate Exotel WebSocket legs land on different containers; they do not provide a distributed relay or a strict multi-instance guarantee. Keep traffic low and retain a known-good rollback revision.

Cloud Run must set `MOTABHAI_TRANSLATION_SESSION_MODE=single_instance` and `MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK=1`. For the requested public test mode, `MOTABHAI_TRANSLATION_CALLER_ALLOWLIST=*` accepts any inbound caller with a valid caller ID. Outbound destinations are limited in code to India `+91` and the North American `+1` numbering plan, and the ExoPhone is rejected. The `+1` plan also covers Canada and some territories; the current check does not distinguish US area codes from the rest of that plan.

The caller asks for a translated call conversationally. The assistant collects the caller name if it is not in a consented profile, the recipient's name and full phone number, detects the caller's language and voice presentation, and asks the caller to confirm. `00` dialing prefixes are normalized to `+`. When the recipient answers, Ph2AI immediately gives an English disclosure using the caller's name. It waits for spoken consent and a short language/voice sample before connecting the legs. A supported female/male voice is selected for each translation session from the temporary voice-presentation classification; no voice sample or transcript is persisted. Per-leg voice activity reduces playback over a person who is already speaking; it is not studio noise cancellation, and speech during overlap may be delayed or dropped.

Gemini Live Translate accepts a speech voice configuration in the Live session. The project uses `Kore` for female-presenting speech and `Puck` for male-presenting speech when the setup sample is clear. This does not clone the caller's voice, and the preview model may not honor voice selection consistently; a live test is required before claiming reliable voice-gender preservation. The voice choice does not add a TTS model call to each translated turn.

Do not mark this feature production-ready based on unit tests or configuration checks. It still needs a complete authorized live call to verify Exotel's outbound permission, recipient greeting/consent, language detection, both translation directions, overlap behavior, and teardown. A failed recipient consent or language check must leave the caller disconnected from the recipient.

## Scaling beyond the MVP

Before enabling across instances, replace the process-local call map and direct cross-leg audio writes with shared call coordination and a low-latency relay. A private Redis Pub/Sub or equivalent broker can carry consent/readiness/close events and translated audio between the instance owning each Exotel WebSocket. Keep audio in transit only; do not persist recordings or transcripts. Add bounded queues, backpressure, timeouts, owner leases, and cleanup for abandoned calls before enabling that mode.

Memorystore's API is currently disabled in the Google Cloud project. No broker was provisioned and no infrastructure was changed. Provisioning a broker would introduce network configuration and ongoing cost. The current single-instance acknowledgement is only a constrained rehearsal mode and does not meet a strict cross-instance correctness requirement.
