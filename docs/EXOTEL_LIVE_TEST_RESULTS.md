# MotaBhai transport validation

Updated 10 November 2026 (IST). These are feasibility results before the buildathon, not event-built product claims.

## Confirmed

- Separate Cloud Run service motabhai-exotel-lab deployed in asia-south1 (Mumbai), project motabhai-514305.
- Container build succeeded; 110 local tests passed.
- Synthetic remote WebSocket participants passed A-to-B and B-to-A original-audio routing and peer cleanup through Cloud Run.
- Exotel credentials authenticated successfully against its read-only balance endpoint (HTTP 200).
- Local caller-ID formatting was normalized to international form. The destination allowlist was corrected to the explicitly designated test recipient. Outbound configuration dry-run passes.
- With user authorization, changed Voicebot in existing flow 1374581 from the BadaBhai endpoint to the private MotaBhai single-call echo endpoint. Exotel displayed 'Flow has been saved'; reload confirmed the new value persisted. The original URL is backed up locally in the ignored .lab-private folder.
- Browser control ended after verifying the saved endpoint. No recording checkbox was changed.

## Not confirmed

Update after the user's disconnected incoming-call test: Exotel's balance API confirmed Balance.Amount = -36.433331. Its official zero/negative-balance guidance states that incoming calls, outgoing calls and SMS are discontinued. The current account therefore has a confirmed credit restriction to resolve before assessing real transport behavior. No recharge, payment or paid-account conversion was performed. The lab status showed no active stream when checked; the recent call list did not yet show the new attempt. These point-in-time observations do not replace provider diagnostics.

Balance guidance: https://support.exotel.com/support/solutions/articles/109409-what-happens-when-my-exotel-credit-balance-becomes-zero-negative-

- An actual outbound request was rejected with HTTP 403. No successful ring or telephone audio is established. Dashboard showed -36 credits; precise API rejection reason remains unresolved.
- User reports the incoming echo test disconnects. A successful incoming telephone audio exchange remains unconfirmed. Synthetic audio success is not proof of an actual Exotel telephone call.
- No Google model, translation or independent SMS implementation is established by these transport tests.
- No change was pushed to BadaBhai GitHub or its original checkout.

## Hosting and runtime

- Lab service uses the provided MotaBhaiSA as its runtime identity. Its broad Owner/key-management project roles were removed; access is granted to the two lab secrets specifically. The CLI deployer remains the signed-in user.
- Secrets hold only the lab token and bridge ID. Exotel API credentials remain local for manual probes.
- Cloud Run is limited to one instance, one worker, concurrency 4, minimum instances 0 and a 120-second timeout. No conversation content is recorded by the lab.
- A service-specific logging exclusion prevents retaining its Cloud Run request URLs in the default logging sink. Uvicorn runs at warning level with access logs disabled.

## Custom hostname

User confirmed motabhai.shreejientserv.in for the website and backend, hosted on Google. DNS lookup found dns-parking.com nameservers and no current A record for the subdomain.

Cloud Run native domain mapping is not available in Mumbai. An appropriate Google-managed front end, such as an external Application Load Balancer with a serverless NEG, and a DNS record are still needed. Do not claim the custom domain is live. No DNS changes were made.

Reference: https://docs.cloud.google.com/run/docs/mapping-custom-domains
