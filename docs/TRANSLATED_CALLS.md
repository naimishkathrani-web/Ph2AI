# Translated outbound calls: streaming model and deployment gate

The translated-call manager keeps its call record, consent state, and both media-leg handles in process memory. Cloud Run can route the caller WebSocket and Exotel's separate recipient WebSocket to different instances. If that happens, the recipient instance cannot find the call record created by the caller instance, so setup fails or the legs cannot be joined. Session affinity is not a correctness guarantee for separate WebSocket requests.

## Model path

The local implementation now opens two independent Gemini Live API sessions using `gemini-3.5-live-translate-preview`: caller-to-recipient and recipient-to-caller. Each session receives 16 kHz mono PCM in 100 ms chunks and streams 24 kHz translated audio back to the other Exotel leg. Google documents over 70 supported languages, including Urdu. The code does not send transcripts to the application and does not use a separate Gemini TTS request for translated speech.

This is a **Preview** model available only at the `global` endpoint. Model processing is not restricted to the United States or India. Both the caller and recipient hear this processing location before consent. The route is fail-closed unless `MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK=1`; the feature also remains disabled by default. Preview availability, quota, account access, language quality, and real call latency have not been verified for this project.

## MVP mode

For a controlled, low-volume rehearsal, a one-instance/one-worker topology reduces the chance that the two legs split across containers. It is not a correctness guarantee: Cloud Run documents temporary maximum-instance overruns during traffic spikes or replacements, and old/new revisions can overlap during deployment. This setting should not be applied to the live Ph2AI service without a separate rollout decision.

The application fails closed on Cloud Run unless `MOTABHAI_TRANSLATION_SESSION_MODE=single_instance` is explicitly set. That flag is an operator acknowledgement; it does **not** inspect Cloud Run's scaling configuration or prevent Cloud Run's documented temporary overruns. The model also requires `MOTABHAI_TRANSLATION_GLOBAL_PROCESSING_ACK=1` before readiness succeeds. Keep `MOTABHAI_TRANSLATION_ENABLED=0` until a shared relay or isolated service topology has been completed, the model and endpoint verified, the deployment settings and allowlist checked, Exotel outbound permission confirmed, and both-party consent/teardown tested.

A read-only check on 19 November found the active service at revision `ph2ai-mvp-00008-6mw`, 100% traffic, concurrency 4, and a 600-second timeout. No explicit maximum-instance limit is configured. The caller-facing language menu includes English, Hindi, Gujarati, Tamil, Telugu, Marathi, French, German, and Urdu, based on the Live Translate model's documented support; none of these translated pairs has been tested in a live call.

Current Cloud Run state was not changed as part of this work. The production inbound assistant remains on its existing revision and configuration.

## Scaling beyond the MVP

Before enabling across instances, replace the process-local call map and direct cross-leg audio writes with shared call coordination and a low-latency relay. A private Redis Pub/Sub or equivalent broker can carry consent/readiness/close events and translated audio between the instance owning each Exotel WebSocket. Keep audio in transit only; do not persist recordings or transcripts. Add bounded queues, backpressure, timeouts, owner leases, and cleanup for abandoned calls before enabling that mode.

Memorystore's API is currently disabled in the Google Cloud project. No broker was provisioned and no infrastructure was changed. Provisioning a broker would introduce network configuration and ongoing cost. The current single-instance acknowledgement is only a constrained rehearsal mode and does not meet a strict cross-instance correctness requirement.
