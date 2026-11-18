# MotaBhai calling scenarios

Decision record: 9 November 2026. Proposed capabilities, not implementation evidence.

## Routing and receiver experience

| Scenario | Route | What the receiver sees/hears | Video | Phase |
|---|---|---|---|---|
| Phone -> AI | Exotel inbound -> Google Assist | AI answers on the existing call; no second recipient | No | Buildathon proposal |
| SMS -> AI | Inbound SMS -> Google -> outbound reply | Provisioned SMS sender identity, not necessarily the voice number | No | Buildathon proposal; provisioning unresolved |
| Feature phone -> external phone | Exotel leg A -> MotaBhai -> outbound adapter (Exotel or another provider) -> leg B | Normal call from provider-approved MotaBhai number; spoken caller/translation introduction | No | V0 buildathon/hackathon proposal |
| App -> external non-app phone | App internet audio -> outbound provider -> telephone | Normal voice call; no app required at receiver | No at telephone endpoint | Future |
| App -> app | App accounts -> signaling/WebRTC | MotaBhai incoming call with app identity or matched contact name | Yes if both enable it | Future |
| Feature phone -> app | Exotel -> MotaBhai -> reachable app account | App notification with available caller-line identity and MotaBhai attribution | Caller remains audio-only | Future |
| App -> guest browser | WebRTC invitation link | Browser session; needs internet and supported browser | Yes | Optional future |
| App chat with @Gemini | Messaging -> explicitly selected AI context -> Google reply | Visible AI participation in app chat | Not a phone call | Future |

## Translated external-call sequence

1. A calls Exotel; the inbound call stays connected throughout.
2. Confirm a supported language, preserving the first request temporarily.
3. A explicitly chooses a translated call, supplies B's number and ends input with #.
4. Confirm B's number and intended language. A question alone never dials another person.
5. MotaBhai asks the selected outbound provider to ring B. This may be Exotel programmable voice/SIP if enabled, or another provider. The original Exotel inbound call stays connected.
6. When B answers, identify A to the extent actually known, explain AI translation, and let B accept and confirm the language.
7. A original audio -> translate into B language -> B playback. B original audio -> translate into A language -> A playback. Keep source tracks and playback isolated.
8. If either side hangs up, close both legs and AI sessions. Handle busy, no answer, refusal and failure explicitly.

Exotel must carry two-way audio on the inbound call. Inbound-only call origination does not mean one-way sound. The outbound provider needs suitable receive-and-inject media interfaces and must allow the complete route. This is an application media bridge, not simply a call transfer.

## Caller ID versus app identity

An external telephone recipient should be expected to see the outbound provider's authorized MotaBhai number. This is not automatically A's mobile number or the Exotel inbound number. Displayed names also depend on the receiving network/device. Receiving A's number as metadata does not authorize another carrier to present it.

An app recipient sees app-account identity/contact matching. Feature-phone caller-line identity must not be presented as a verified person's app identity. A shared phone can have several users.

If a selected carrier permits verified original-number presentation on a specific route, treat it as a tested exception, not a default promise.

## Contacts, dialing and fallback

Phone contacts and app contacts are address-book sources, not call routes. Resolve the destination explicitly:

- Call in MotaBhai -> app account endpoint.
- Call phone number -> external telephone endpoint and its provider charges.
- Video -> video-capable app or browser endpoint.

Calls started in the phone's normal dialer generally use the normal carrier route. Translation requires the MotaBhai route; native-dialer integration is separate work. If app calling fails, offer an explicit external VOICE call rather than silently downgrading video or initiating different charges.

## What we build and what we obtain from providers

MotaBhai can own app accounts, chat, signaling, media control, routing, translation and interface design. It can self-host an open-source WebRTC/SIP engine or use managed media infrastructure. No physical VoIP desk phone or extra SIM is inherently required. A cloud software endpoint is sufficient when connected to an approved calling service.

To ring an ordinary mobile/landline number, it still needs an approved PSTN connection from a telecom/SIP/CPaaS provider. Ordinary ISP internet access or a self-hosted SIP server alone does not create that interconnection. The provider controls permitted numbers, caller ID and destinations. No outbound provider has been selected yet.

App-to-app avoids a telephone leg but still costs data, media hosting and AI processing. Feature-phone translated calls have inbound and outbound telephone legs plus translation/infrastructure costs. Trial credits do not establish a free production service.

## No app and video

The ordinary telephone route is voice-only in MotaBhai's scope. A person without the installed app could later join video through a browser link, if they have a suitable smartphone/computer and internet. That is an internet video session, not video delivered through the normal voice call.

## Submission boundary

V0 proposed in both competitions: Google voice Assist, independent two-way SMS Assist and controlled translated external VOICE calls. The distinct outbound leg may use Exotel or another provider. V1 future intention must be included in both entries: smartphone chat, @Gemini, app voice/video and app-to-phone voice; browser guests are optional later. Explain the smartphone problem as cross-language communication and contextual AI help across app and non-app contacts. All wording must distinguish these phases and the demonstrated BadaBhai predecessor. See PRODUCT_VERSIONS.md.

## Sources checked 9 November 2026

- WhatsApp internet voice calls: https://faq.whatsapp.com/1153602608602452/
- Direct versus relayed app calls: https://engineering.fb.com/2023/11/08/security/whatsapp-calls-enhancing-security/
- WebRTC connectivity/signaling: https://webrtc.org/getting-started/peer-connections
- Exotel media: https://developer.exotel.com/docs/agentstream/websocket-protocol
- SIP software and carrier dependency: https://docs.livekit.io/telephony/making-calls/outbound-trunk/
- Provider-specific India caller ID/media conditions: https://www.plivo.com/docs/voice/concepts/india-calling
