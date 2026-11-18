# Startup Buildathon India 2026 — MotaBhai idea-submission draft

Prepared 9 November 2026. Local draft only; not submitted. The answers describe proposed MotaBhai capabilities, not a completed Google implementation. Each field answer is below 1,024 characters.

Challenge, if offered: Open Innovation. Stage: Idea / proposed solution with a previously demonstrated predecessor prototype. Choose the closest truthful option in the actual form; BadaBhai working does not establish an implemented MotaBhai MVP.

## One-sentence summary

MotaBhai V0 proposes Google AI assistance through ordinary calls and independent two-way SMS, plus translated voice calls to people who need no app; V1 will extend the service to smartphone chat, optional @Gemini and translated app voice/video.

## Problem

Our target users need understandable assistance and cross-language conversations across different phones. A feature-phone user cannot install a typical smartphone AI app; some need spoken guidance, while others can use SMS. Smartphone users already have apps and AI access, but our target shop owners, workers and families need convenient translated conversations and contextual AI help across app and non-app contacts. A Gujarati trader, for example, may need to speak with a Tamil supplier who has only an ordinary phone. V0 addresses assistance and voice reach through calls and independent SMS. V1 will add an app for chat, optional AI participation and translated voice/video, while retaining voice calls to ordinary numbers. These user needs and language pairs will be validated in pilots.

## Who would be a typical user/customer?

V0 users: feature-phone owners needing spoken AI help, SMS-capable users preferring text, and shop owners, workers or families needing translated voice calls across languages. Smartphone owners may also use these V0 phone/SMS channels. Initial tests will focus on Gujarati/Hindi assistance and Gujarati/Tamil conversations. V1 users: smartphone-owning traders, workers and families who want translated app voice/video, chat with optional @Gemini assistance, and voice reach to contacts without the app. Potential payers include individual users, MSMEs and organizations sponsoring an assistance line; willingness to pay remains untested.

## Solution

V0 includes three paths in both competition proposals. Voice Assist connects an incoming Exotel call to Google AI for short spoken answers. SMS Assist lets users initiate and continue an AI conversation entirely by SMS; account-specific receipt and custom reply delivery will be verified. Translate keeps the incoming caller connected while an outbound adapter rings the confirmed destination; this may use Exotel API/SIP or another enabled provider. MotaBhai translates the two isolated audio directions; the recipient needs no app. V1, planned after the events, adds smartphone chat, optional @Gemini participation and app-to-app translated voice/video. App calls to ordinary telephone numbers remain voice-only. Development is planned in Google Antigravity, with Google Cloud CLI for testing and deployment.

## Potential business model

We will test prepaid assistance usage, MSME translated-call packs and sponsored pilot lines. Pricing must cover incoming telephony where charged, outbound telephone minutes for translated calls, SMS, Google AI and hosting. These are business hypotheses, not existing revenue or working payment features. A feature-phone-accessible payment or sponsored-access journey will be validated before charging users. Future app-to-app plans could fund internet calling and translation, while external phone calls would include provider termination costs. We do not propose selling call content or inserting advertisements into conversations.

## Primary competitors and how MotaBhai is different

Alternatives include multilingual voicebot platforms, phone helplines, messaging AI assistants, and smartphone or app-based translation products. MotaBhai's proposed distinction is combining ordinary-phone voice assistance, independently initiated SMS assistance and translated dial-through voice calls without requiring the recipient to install an app. Its future app would share the assistance and translation backend while supporting app voice/video and external voice calling. Existing components make the technical idea feasible in principle; differentiation must be demonstrated through useful task completion, tested language behavior, reliability and accessible pricing. We do not claim to be the first or only service in these categories.

## Primary and secondary target countries

Primary: India, with an initial pilot around specific users, tasks and tested language pairs. Secondary, later: multilingual and Indian-diaspora calling needs in markets such as the UAE, UK, USA, Canada and Singapore, subject to demand, language support and provider-approved telephone routes. International expansion and the smartphone app are future plans, not commitments for the two-day city buildathon.

## How are you planning to use AI for this solution?

Google AI would power spoken assistance, SMS question answering and live speech translation. We will evaluate language detection, confirm the caller's preferred language and retain the initial question so it need not be repeated. SMS will have its own text conversation flow. Translated calls will keep each speaker's original audio separate and return translated speech to the other person. Public-service guidance will use a limited set of current official sources, with uncertainty stated when information cannot be verified. The future app would make @Gemini participation explicit and disclose when audio or selected messages are processed by AI. No fixed latency or untested language coverage is promised.

## Google AI model(s) to select

Gemini API and Gemini Live, where offered by the form, as planned components subject to account access and testing. The proposed translated-call model is the Preview model `gemini-3.5-live-translate-preview`; it is documented as global-only and is not enabled or validated for live calls.

## How will you leverage the selected Google AI models?

We will evaluate a suitable Gemini model for concise Assist answers and SMS conversations, and Gemini Live or Google speech services for spoken interaction. Gemini 3.5 Live Translate Preview is the proposed person-to-person speech translation component; its global endpoint is not restricted to India or the US, and access, latency, and selected language pairs must be tested before any live call. MotaBhai will coordinate inbound Exotel audio and an outbound adapter using Exotel or another provider, keeping two translation directions distinct. Language preferences and call-control decisions remain application responsibilities. V1 will share the AI services for explicitly requested chat assistance and translated audio during app voice/video. These are planned integrations; the confirmed predecessor uses Meta models.

## Development platforms

Google Antigravity is the planned primary development environment. We intend to use Google Cloud CLI to build, test and deploy MotaBhai on Google Cloud. Google AI Studio may be used for prompt and model experiments. The application will connect Google AI services to inbound voice, an independent SMS channel and a separately provided outbound telephone route.

## How do you intend to deploy and scale on Google Cloud?

We plan containerized MotaBhai services on Google Cloud, starting with Cloud Run for the gateway and application APIs, subject to testing the duration and concurrency needs of live audio sessions. Secret Manager would protect credentials; Cloud Logging and Monitoring would record operational metrics without unnecessary conversation content. PostgreSQL/Cloud SQL would hold confirmed language preferences, with limited temporary session context handled separately. Separate adapters would connect inbound voice, independent SMS and outbound telephone routing. A future WebRTC app would share identity, messaging and AI services. Hosting the gateway in India does not establish that every model processes data there; model endpoints and telephone-route requirements must be checked together.

## How did you hear about the Buildathon?

[USER TO CONFIRM: enter the actual discovery channel, such as the Startup Grants India listing, Google communication or Hack2skill.]

## Upload

Use the corrected PDF made from the organizer's resource template, after checking that its status statements and diagrams match these answers. The template specifies PDF only and a maximum file size of 5 MB. The existing deck still needs revision and review.

# Verification notes — do not paste into form fields

## Demonstrated predecessor and proposed work

- BadaBhai already accepts incoming Exotel calls and connects them to Meta models. The user reports this works and was submitted to a Meta hackathon. It has no SMS feature.
- The reviewed material does not establish completed MotaBhai Google, independent SMS or translated-call functionality. Update status only after actual tests.
- The user plans implementation during the Ahmedabad city buildathon on 20–21 November. The public programme describes those building days but does not explicitly settle a from-scratch rule or reuse eligibility. Disclose the predecessor and confirm round-specific requirements.
- The existing Exotel trial number is the intended inbound voice entry point. Its working voice path does not establish SMS support or another provider's outbound permissions.

## Transport and identity conditions

- Exotel provides outgoing SMS; the user supplied screenshots of an SMS outbox and default transactional test template. Published incoming-SMS guidance conflicts: the trial guide describes SMS-triggered flows with a PIN, while an older feature article marks incoming messaging deprecated. Verify the actual incoming webhook and permitted custom AI replies. SMS remains mandatory V0 scope; another route is an alternative only if needed. A single voice/SMS number is not assumed.
- Exotel does not have to originate the translated call's second leg, but its programmable outbound API/SIP offering is a candidate. Another provider is optional. MotaBhai needs isolated bidirectional media interfaces and control of both call lifecycles. No physical VoIP phone or extra SIM is inherently required.
- The recipient should see the outbound provider-approved MotaBhai caller ID, as delivered by the route. Neither the initiating caller's number nor the Exotel inbound number is guaranteed as outbound caller ID.
- Provider selection must cover destination countries, the permitted use case, media path, caller ID and actual account entitlements. Software design alone does not establish route approval.
- Gemini Live Translate is a real preview offering. The candidate gemini-3.5-live-translate-preview requires access and language-pair tests; its documented Cloud endpoint is global. Do not claim India-only AI processing from India app hosting.

## Submission checks still needed

- Confirm actual stage/challenge options, field limits and tool selections in the live portal.
- Select the corresponding development-tool options actually offered. List Google Cloud CLI and provider integrations under Others when needed; do not paste these selection instructions into an answer field.
- Confirm the founder's registered email, LinkedIn, professional background, solo-project duration and discovery channel in STARTUP_PROJECT_DETAILS.md.
- Keep smartphone chat, optional @Gemini participation, app voice/video and possible guest-browser video explicitly in the future roadmap. A normal external telephone call is voice-only in this design.
- Recheck answers and the deck together after scope or transport decisions change.

## Official references

- Programme: https://startupbuildathon.com/
- Exotel incoming SMS: https://support.exotel.com/support/solutions/articles/3000121074-how-to-get-response-from-your-customer-using-incoming-sms-2-way-messaging-deprecated
- Exotel media protocol: https://developer.exotel.com/docs/agentstream/websocket-protocol
- Exotel outbound AI call API: https://developer.exotel.com/docs/agentstream/connect-voice-ai
- Exotel trial/SMS guide: https://docs.exotel.com/business-phone-system/create-a-trial-account
- Exotel SIP guide: https://docs.exotel.com/dynamic-sip-trunking/exotel-sip-trunking-quick-start
- Live Translate model: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate
- WebRTC: https://webrtc.org/getting-started/peer-connections
- Outbound telephone trunk: https://docs.livekit.io/telephony/making-calls/outbound-trunk/
