# MotaBhai proposed call and SMS flows

Planning baseline: 9 November 2026. Proposed Google implementation, not proof of a working MotaBhai service. BadaBhai's inbound Exotel-to-Meta voice path is the confirmed predecessor.

## First inbound voice call

1. Say MotaBhai, then listen. Keep the first request in temporary session context.
2. Detect a supported language and briefly confirm it in that language. Yes saves the preference. No requests another language; it never selects an external call.
3. If speech is unclear or absent, use a brief accessible retry/fallback. Hindi for +91 and English otherwise is only a proposed fallback, not reliable language identification. Test it with target users and allow override.
4. Answer an already asked assistance question after language confirmation, without requiring repetition. A request to call someone moves to explicit call setup.

## Returning voice call

Use the saved language as a convenience default. Accept an assistance question directly or an explicit translated-call request. If another language is detected, ask briefly whether to switch, then answer the original question in the selected language. A shared line's saved preference is not proof of a person's identity.

## AI Assist

The original caller remains on the inbound Exotel call. Google AI answers through the same bidirectional media connection. Public-service guidance needs current authoritative source material. This mode does not dial another telephone number.

## External translated call

1. Explicit call intent -> collect destination number -> end input with #.
2. Ask intended recipient language; confirm number and intent before dialing.
3. Keep Exotel's inbound leg connected. MotaBhai asks an outbound programmable voice/SIP adapter to ring the destination. Exotel can be the outbound carrier if enabled; otherwise use another provider. No separate physical telephone is required.
4. On answer, introduce the initiating caller to the extent actually known, explain AI translation, and let the recipient accept/confirm language.
5. Translate isolated A-source audio into B playback and B-source audio into A playback. Do not translate a mixed conference or recirculate generated speech.
6. Handle busy, unanswered, declined, interrupted and disconnected calls. Close both telephone and AI sessions when the conversation ends.

The recipient's normal phone displays the outbound route's approved MotaBhai caller ID, not automatically the original caller's number or Exotel number. The outbound provider, destinations and exact caller ID remain to be selected and tested.

## Independent SMS Assist

1. User sends a message without making a call first.
2. An enabled incoming SMS route delivers sender, recipient and message to MotaBhai.
3. Google AI answers in an appropriate supported language/script; keep replies short enough for the chosen SMS route.
4. Deliver the reply through a valid outbound SMS route and handle delivery outcomes.
5. Subsequent messages use limited temporary thread context, with an explicit expiry/reset design. Do not claim permanent transcript storage is required.

Exotel provides outgoing SMS, as shown in the user's screenshots. Its trial guide also mentions SMS-triggered flows, while another help page marks incoming SMS deprecated. Verify the actual incoming route and permitted dynamic replies on this account. SMS is required V0 scope in both entries. Voice and SMS need not share a number or sender identity.

## Storage and future app

Persist only necessary language preferences and timestamps for the initial phone proposal. Keep transient audio, destination and conversation state separate; do not promise the AI endpoint never receives the audio it translates. Future app messaging and accounts will need their own retention/identity design.

The smartphone app is outside the buildathon implementation. Its future paths are direct chat with explicit @Gemini participation, app-to-app voice/video, and app-to-external-phone voice. See ARCHITECTURE.md and CALLING_SCENARIOS.md.
