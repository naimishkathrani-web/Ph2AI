# MotaBhai product versions and shared problem

Prepared 9 November 2026. This document defines the proposal for both Google Startup Buildathon and Scaler x Wispr. It does not claim that MotaBhai has been implemented or that these customer hypotheses have been validated.

## Shared problem

People need useful help and understandable conversations in their own language, including when the other person uses a different kind of phone. The access barrier differs by user:

- Some feature-phone users cannot use the relevant AI apps. Voice offers an access route; independent SMS offers another route for people who can read and type messages. Feature-phone ownership does not imply illiteracy, and SMS does not solve a reading barrier.
- Smartphone users already have access to AI. The proposed opportunity is less switching between chat, AI help and translation, plus communication with people who use another language or do not use the same app.
- A conversation can cross both boundaries: a smartphone-using shopkeeper may need help understanding a supplier on an ordinary phone. A common app cannot be assumed at both ends.

The product hypothesis is one service for language assistance and communication across these routes. It is not evidence that every listed group wants the service or will pay for it.

## What both submissions must say

1. **V0 is the proposed buildathon scope:** incoming voice Assist, independent two-way SMS Assist, and translated outgoing voice through a controlled call bridge. All three are required parts of the product proposal, rather than optional SMS or translation add-ons.
2. **V1 is an explicit future intention:** an own-brand smartphone app with chat, an optional @Gemini AI participant, translated app-to-app voice/video, and app-to-ordinary-phone voice. State this intention in both entries and connect it to the smartphone user's problems above.
3. **V1 is outside the current buildathon implementation plan.** Describe its role in the problem, solution and architecture as future work rather than as a demonstrated feature.
4. **Prior evidence is BadaBhai:** user-confirmed inbound Exotel calls to Meta models, without SMS. The Google backend, SMS Assist, translated calling and smartphone app are not established by that predecessor.
5. Adapt each submission to its real activity brief and limits. Product scope does not establish eligibility, permission to reuse code or permission to enter the same work in multiple events.

## Specific users and task hypotheses

These examples are illustrative personas, not existing customers or adoption claims. A person can move between routes; device ownership does not define a permanent customer category.

| Illustrative user | Concrete situation | Relevant V0 path | Relevant future V1 path |
|---|---|---|---|
| Gujarati-speaking small shopkeeper and Tamil-speaking supplier | They need to clarify stock, quantity or delivery details without sharing a comfortable language. Either may have an ordinary phone. | Translated voice bridge; voice or SMS Assist for a separate question. | Chat with optional AI help; translated app voice/video when both use the app; external voice when the supplier does not. |
| Migrant worker using a basic handset | They want everyday guidance in their own language, such as finding the appropriate local office or understanding a published instruction. | Incoming voice Assist; independent SMS Assist if they prefer and can use text. | If they later use a smartphone, chat with optional AI and translated communication with app and non-app contacts. |
| Older family member on an ordinary phone and relatives on smartphones | Relatives need understandable conversations while keeping the older person's familiar telephone route. | The ordinary-phone user calls for assistance or initiates a translated voice call. SMS is useful only when appropriate for that person. | Relatives use app voice/video with other app users and app-to-phone voice with the older person. |
| Smartphone-using worker or trader who already uses AI | They want help within a conversation and translation without repeatedly moving information between tools. Their contact may not use the app. | They can still use telephone or independent SMS Assist and translated external voice. | App chat with optional @Gemini, translated app-to-app calls, and an explicit external-phone voice route. |

## V0: proposed telephone and SMS product

| Required path | Intended behavior | What must be demonstrated before calling it working |
|---|---|---|
| Incoming voice Assist | A user calls the service; Google AI provides spoken help in an intended supported language. | Inbound call, usable two-way audio, model response and reliable call ending. |
| Independent SMS Assist | A user starts by texting; the service receives the text, obtains an AI answer and sends an SMS reply. No prior voice call is required. | Actual inbound SMS reception and outbound reply on the chosen account/route. An outgoing-SMS screen alone does not prove inbound access. |
| Translated outgoing voice | The caller remains on the incoming call while MotaBhai creates an outbound leg to the receiver and translates each person's speech for the other. | Enabled outbound route, receiver answer, separate audio for each speaker, translation in both directions and clean teardown. |

### V0 architecture intent

Incoming call -> telephony ingress -> MotaBhai application -> Google AI -> audio back to the caller.

Incoming SMS -> SMS ingress -> MotaBhai application -> Google AI -> outbound SMS reply.

For a translated call, the original inbound leg stays connected. MotaBhai controls an outbound leg through an enabled provider API or SIP route. This may be Exotel if the required account features and route are available, or another suitable provider; the choice is pending. A separate provider is not intrinsically required, and no extra physical handset is inherently needed to originate a server-controlled outbound call.

Keep the translation directions isolated: caller's original audio -> translation -> receiver playback; receiver's original audio -> translation -> caller playback. Do not feed a conference mix or translated playback back into either translation input.

The existing free-tier number does not establish inbound SMS, outbound SMS, outbound voice or destination availability. Validate the actual account capabilities. The reply sender identity, outbound caller ID and whether voice/SMS can share a number remain route-dependent.

## V1: intended smartphone app after the buildathon

| Future feature | Smartphone-user problem it is intended to address | Architecture intent |
|---|---|---|
| App chat | Keep a conversation and its relevant context together. | App accounts, contacts and messaging service. |
| Optional @Gemini AI participant | Obtain help on selected conversation content without manually carrying it into a separate AI session. | Visible optional AI participation, with an explicit decision about what context is shared. Do not assume every message is sent to AI. |
| Translated app-to-app voice and video | Let two app users speak their own languages during a call. | App signaling and audio/video transport; separate translation directions. Video translation means translated call audio alongside video, unless another capability is explicitly designed later. |
| App-to-ordinary-phone voice | Reach someone who does not use the app, including a basic-phone user. | App audio -> MotaBhai -> enabled outbound telephone route -> ordinary phone. This external route is voice, not app video. |

Phone contacts and app contacts are sources of addresses, not automatic network routes. A person may have both an app account and an external phone number. The user chooses the actual destination: app call, app video or external telephone voice. If an app call fails, external voice fallback should be an explicit choice rather than a silent route change.

App calls display app identity/contact information. External telephone calls use the outbound route's authorized caller identity as delivered by the receiving network; do not promise that the original caller's number or the inbound service number will appear. An incoming telephone number identifies a line, not necessarily the individual using a shared handset.

## Initial market hypothesis

Start by testing one bounded task with one reachable group, such as a small group of traders who regularly speak with suppliers in another language. A local business association, cooperative or community organization is a proposed introduction route, not an agreed partner.

Possible early payers to test are businesses paying for useful translated calls or organizations sponsoring assistance for their members. Determine repeat use, task success, call/message costs and willingness to pay before choosing prices or projecting adoption.

The future app should grow from those same useful interactions. Its proposed value is contextual AI help and communication across languages and phone/app endpoints. Chat supports that purpose; generic messaging features alone do not establish a reason to switch services. Do not claim that every feature-phone user is unable to read, every smartphone user lacks AI, or that illustrative personas are validated customers.

## Pasteable problem sample

This is a draft to adapt to the actual form and limit. It includes the future app intention without claiming current implementation.

> People need everyday help and clear conversations across languages and different kinds of phones. Feature-phone users often cannot use app-based AI, while reading or typing can make services harder to use. Smartphone users already have access to AI; our target users still face friction when moving between chats, AI help and translation, or contacting someone who uses another language or an ordinary phone. Examples include a Gujarati shopkeeper speaking to a Tamil supplier, a migrant worker seeking local guidance, and an elder relying on a basic handset. The shared problem is getting useful help and understanding another person in one's own language across a mixed-device community. MotaBhai addresses basic-phone access first and intends to extend the same service through a smartphone app.

## Pasteable solution sample

This is a proposed product scope, not a list of already working capabilities.

> V0 is the planned buildathon version of MotaBhai: Google-powered assistance on incoming calls, independent two-way AI by SMS, and translated outgoing voice. The caller stays connected while MotaBhai creates an outbound leg and translates both ways. V1, planned after the buildathon, adds our own smartphone app: chat with an optional @Gemini participant for contextual help; translated app-to-app voice and video; and app-to-ordinary-phone voice when the receiver does not use the app. App and external phone destinations remain explicit choices. V0 serves people without suitable apps; V1 reduces switching for smartphone users and connects app and non-app contacts. Current proof is BadaBhai's Meta-based inbound voice path; MotaBhai's Google, SMS, translation and app capabilities remain planned until demonstrated.
