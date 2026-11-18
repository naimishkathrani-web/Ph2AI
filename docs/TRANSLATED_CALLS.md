# Translated outbound calls: safe deployment gate

The translated-call manager currently keeps its call record, consent state, and both media-leg handles in process memory. Cloud Run can route the caller WebSocket and Exotel's separate recipient WebSocket to different instances. If that happens, the recipient instance cannot find the call record created by the caller instance, so setup fails or the legs cannot be joined. Session affinity is not a correctness guarantee for separate WebSocket requests.

## MVP mode

For a controlled, low-volume rehearsal, the simplest safe topology is one Cloud Run instance and one application worker for the service handling both legs. This constrains capacity and availability, so it should not be applied to the live Ph2AI service without a separate rollout decision.

The application now fails closed on Cloud Run unless `MOTABHAI_TRANSLATION_SESSION_MODE=single_instance` is explicitly set. That flag is an operator acknowledgement; it does **not** inspect Cloud Run's scaling configuration. Before setting it, verify that the deployed service has a maximum of one instance and starts one Uvicorn worker. Keep `MOTABHAI_TRANSLATION_ENABLED=0` until the deployment settings, allowlist, Exotel outbound permission, and both-party consent flow are checked. Local tests do not require the Cloud Run mode.

A read-only check on 19 November found the active service at revision `ph2ai-mvp-00008-6mw`, 100% traffic, concurrency 4, and a 600-second timeout. No explicit maximum-instance limit is configured, so this service does not meet the in-memory MVP condition. The caller-facing language menu now includes French (`fr-FR`) and German (`de-DE`) in addition to the existing six choices. Urdu remains out of the menu until speech output is verified for the exact deployed TTS model and route.

Current Cloud Run state was not changed as part of this work. The production inbound assistant remains on its existing revision and configuration.

## Scaling beyond the MVP

For multiple instances, replace the process-local call map and direct cross-leg audio writes with shared call coordination and a low-latency relay. A private Redis Pub/Sub or equivalent broker can carry consent/readiness/close events and translated audio between the instance owning each Exotel WebSocket. Keep audio in transit only; do not persist recordings or transcripts. Add bounded queues, backpressure, timeouts, owner leases, and cleanup for abandoned calls before enabling that mode.

Memorystore's API is currently disabled in the Google Cloud project. No broker was provisioned and no infrastructure was changed. Provisioning a broker would introduce network configuration and ongoing cost, so the one-instance rehearsal mode is the nearer MVP path; distributed mode remains future work.
