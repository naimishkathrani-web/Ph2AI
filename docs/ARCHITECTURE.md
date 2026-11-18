# MotaBhai architecture

Planning baseline: 9 November 2026. Components below are proposed, not completed implementation. See CALLING_SCENARIOS.md for the route matrix.

## Existing evidence

BadaBhai already accepts inbound Exotel calls and connects callers to Meta models. The user confirms that path works. The Google migration, independent SMS and translated external call have not been established as working.

## Buildathon scope

Version boundary: V0 includes voice Assist, independently initiated two-way SMS Assist and translated external voice calls for both competition proposals. V1 is the later smartphone app; its intention and smartphone-user problem must be published in both entries. See PRODUCT_VERSIONS.md for user groups and problem-to-solution mapping.

Develop with Google Antigravity, using Google Cloud CLI for building, testing and deployment. Google AI Studio can support model experiments. Actual event rules determine permitted advance development and code reuse.

### Inbound voice assistance

Caller -> existing Exotel inbound number -> bidirectional audio adapter -> MotaBhai session controller -> Google AI -> audio returned over the same call.

Inbound describes who originated the telephone call; the audio still travels both ways. An AI-only conversation needs no second telephone call.

### Independent SMS assistance

Incoming SMS -> provisioned SMS endpoint -> MotaBhai SMS adapter -> Google text model -> outbound SMS reply -> user's phone. Further messages continue the conversation without requiring a voice call.

Exotel has SMS features; the user's screenshots show an outgoing SMS outbox and a default transactional test template. Its published guidance is inconsistent: the trial guide describes SMS-triggered flows using a PIN, while a separate incoming-SMS article marks that feature deprecated. Account-specific inbound delivery is therefore unverified, rather than categorically absent. The trial guide limits Indian test SMS to a default template, so custom AI replies also need validation/provisioning. SMS remains required V0 scope. Test inbound receipt, permitted generated replies, Unicode and follow-ups; use another route only if required. Do not assume voice and SMS share a number.

### Translated external voice call

Exotel holds inbound leg A. MotaBhai controls a distinct outbound leg B through a programmable voice or SIP/PSTN adapter. That outbound adapter may use Exotel itself if the account/number supports the necessary calling, concurrency and isolated audio, or another provider. The provider choice is open; a separate carrier is not an architectural requirement. Neither option inherently needs a physical VoIP phone or extra SIM.

    Phone A <-> Exotel inbound leg A <-> MotaBhai media controller
                                              |
                                  Google translation directions
                                              |
    Phone B <-> outbound provider leg B <-> MotaBhai media controller

Keep two logical directions isolated:

1. A's original speech -> translation into B's language -> B playback.
2. B's original speech -> translation into A's language -> A playback.

A mixed conference recording is not a suitable source for this routing. Do not feed translated playback back into the translator as fresh speech. Both providers must expose receive/playback audio and call lifecycle control. Handle codecs, playback queues, interruption, acoustic echo, busy/no-answer, cancellation and cleanup of both legs.

The outbound carrier supplies the approved telephone route and caller ID. Default expectation: B receives an ordinary call from a provider-approved MotaBhai number, which can differ from the Exotel inbound number. A's original mobile number is not automatically available as outbound caller ID.

Gemini Live Translate is a planned component. Pin a model and test account access, language pairs and measured delay before making working-capability claims. Its current documented Cloud endpoint is global/preview. Mumbai app hosting does not establish that all AI processing remains in India. The selected carrier must support the complete media route and translated human-to-human use case.

## Shared components

| Component | Purpose |
|---|---|
| Session controller | Language, mode, destination confirmation and lifecycle |
| Assist adapter | Google text/audio answers and current-source retrieval where required |
| Translation controller | Distinct A-to-B and B-to-A audio paths |
| Exotel adapter | Keep inbound caller connected and return audio |
| Outbound adapter | Separate provider call origination, media and hangup |
| SMS adapter | Independent receipt, replies and temporary thread context |
| Preference store | Persist caller line and preferred language; not identity-based private history |
| Operations | Secrets, limits, timeouts and content-free session metrics |

Start with one containerized Google Cloud application rather than promising both Cloud Run and Kubernetes. Select the deployment during implementation. Persistent preferences can use Cloud SQL. Temporary session context/destination handling is separate from permanent transcript retention. A shared phone number identifies a line, not necessarily a person.

## V1 smartphone app - future roadmap in both submissions

A later MotaBhai app shares the backend and adds:

Its target users already have smartphone access. Their proposed problem is convenient cross-language conversations and contextual AI help across app and non-app contacts, rather than inability to access any AI. V1 is intended for both entries' roadmap, not delivery in the two-day city build.

- User-to-user chat, with an explicit @Gemini AI participant given a visible, selected message/context scope.
- App-to-app WebRTC voice/video, translated audio, app-account identity and incoming-call notifications.
- App-to-non-app ordinary-phone VOICE calls through the same outbound carrier adapter.
- A possible guest-browser audio/video invitation later: no installation, but internet and a supported browser are required.
- An endpoint resolver distinguishing app accounts from telephone numbers. Selecting a device contact, app contact or manually entered number does not itself decide the route.

    Future app clients <-> accounts / chat / call signaling
                                      |
                           WebRTC media and connectivity
                               |                 |
                           Google AI      outbound PSTN adapter -> external phone
                               |
                      app/browser participants

Ordinary telephone fallback is audio-only in this product. Video needs an app or browser media session. Offer an explicit voice fallback rather than silently converting an unavailable app/video call into an external telephone call.

App calls display app-account/contact identity. Telephone calls display the outbound route's supported caller ID. Normal device-dialer calls do not automatically traverse MotaBhai; dialer integration is a separate platform-specific feature.

Cloud translation requires an AI endpoint to receive audio, and @Gemini requires selected messages/context. Describe these AI-assisted modes accurately rather than claiming the AI endpoint cannot access their content. Ordinary app messaging and AI-assisted modes need distinct privacy descriptions.

## Open implementation decisions

- Exotel outbound programmable voice versus SIP versus another provider; allowed destinations, caller ID, media location, concurrent legs and human-to-human translated-call support.
- Independent SMS provisioning and valid generated-message delivery.
- Actual tested languages, interruption behavior and response delay.
- Callee acceptance, return-call behavior and supported app/PSTN fallback.

## Sources checked 9 November 2026

- https://developer.exotel.com/docs/agentstream/websocket-protocol
- https://developer.exotel.com/docs/agentstream/connect-voice-ai
- https://docs.exotel.com/dynamic-sip-trunking/exotel-sip-trunking-quick-start
- https://docs.exotel.com/business-phone-system/create-a-trial-account
- https://support.exotel.com/support/solutions/articles/3000121074-how-to-get-response-from-your-customer-using-incoming-sms-2-way-messaging-deprecated
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate
- https://webrtc.org/getting-started/peer-connections
- https://docs.livekit.io/telephony/making-calls/outbound-trunk/
- https://www.plivo.com/docs/voice/concepts/india-calling (provider-specific example; not a selected route)
