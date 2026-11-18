# MotaBhai for Scaler x Wispr: India Runs on Voice

Prepared 9 November 2026 (IST). This is a preparation document, not a submission receipt or a claim that the proposed product is built.

## Product and evidence

MotaBhai is the product being entered in both Scaler and Google Startup Buildathon. Keep the product name consistent; adapt each entry to its actual brief and rules.

| Item | Status as of 9 November |
|---|---|
| BadaBhai predecessor | User-confirmed working inbound calls through Exotel to Meta models; already entered in the Meta hackathon. No SMS. |
| MotaBhai voice Assist | Planned: keep the familiar phone-call experience and replace the Meta backend with Google AI. Not demonstrated by these documents. |
| Independent two-way AI on SMS | Required MotaBhai scope: a user can initiate an AI conversation by SMS and receive SMS replies without making a call first. Planned, not a voice-call summary feature. |
| External translated calls | Required product direction: connect another person through a controlled VoIP/telephony bridge and translate both ways with Google AI. Planned; outbound access, supported destinations and costs need validation. |
| Scaler Activity 1 | An earlier document said the idea was submitted. Current submission text, receipt, editability and review state have not been checked in the account. |

V0 includes voice Assist, independent two-way SMS Assist and translated external voice calls in both competition proposals. The existing free-tier Exotel number is the inbound starting point. A distinct outbound adapter may use Exotel programmable voice/SIP if enabled, or another provider. No separate physical VoIP phone is inherently required. Exotel has outgoing SMS; its incoming-SMS guidance conflicts across published pages, so actual receipt and custom AI replies need verification. SMS stays in V0. V1 smartphone chat, @Gemini and app voice/video are future implementation, but their intention and smartphone-user problem must be stated in both entries. See PRODUCT_VERSIONS.md.

## Proposed Scaler positioning

Suggested starting track: Everyday access. This is our proposal, subject to the activity's actual choices and the eventual common problem.

Proposed short description:

> MotaBhai V0 proposes Google AI assistance through ordinary calls and independent two-way SMS, plus translated voice calls to people who need no app. V1 will add smartphone chat, optional @Gemini and translated app voice/video for traders, workers and families communicating across languages. Smartphone users can reach other app users through internet calls and non-app contacts through ordinary voice calls. V1 is a future intention in both entries, outside the event implementation.

Lead the entry with one concrete everyday task and user, rather than a list of every possible service. Preserve all three product paths in the roadmap; do not describe planned features as tested. Use the existing BadaBhai call prototype only as disclosed prior work.

## Development tools and runtime

- **Google Antigravity:** the user's chosen development environment for MotaBhai.
- **Google Cloud CLI:** the user's chosen command-line tool for future Google Cloud setup and deployment.
- **Wispr Flow:** spoken input to development tools, documents and prompts. Flow is a development workflow tool; it is not MotaBhai's telephony gateway, speech backend or AI engine.
- **Google AI and Google Cloud:** intended product backend and deployment platform; describe actual usage only after it is verified.
- **Exotel:** intended inbound voice provider, preferred SMS account, and a candidate for the outbound voice leg through programmable API/SIP. Account/number enablement and two-leg audio access need validation; another outbound carrier is optional. Disclose dependencies when asked.

This preparation does not install tools, connect accounts, migrate BadaBhai or implement MotaBhai.

## Published event dates

Source checked 9 November: [official Scaler x Wispr event page](https://hackos.scaler.com/wispr/).

| Event | Published date, 2026 |
|---|---|
| Idea opens | 5 November |
| Prompt opens | 13 November |
| Impact opens | 20 November |
| Round 1 closes | 26 November |
| Registration closes | 27 November, 11:59 pm IST |
| Round 2 common problem released | 27 November |
| Round 2 build submission | 29 November |
| Shortlist | 2 December |
| In-person finale | 13 December |

The registration cutoff comes after Round 1 closes; late-entry treatment is unexplained. Plan to finish Round 1 by 26 November. Other exact release/cutoff times are not published here.

## Rules and open questions

The organizer describes voice-first tools for India, built using Wispr Flow, and allows participants' preferred editor and AI tools. Google AI is our choice, not a stated Scaler-only model requirement.

Round-specific submission rules and judging criteria are released with each round. Activity 2's exact fields, limits, required output and rubric are not verified before release. Recheck the live activity, not a prototype dashboard or an older document.

Neither blanket reuse permission nor a fresh-code-only rule is established. Confirm whether BadaBhai code, work prepared for Google, and the same product's entry in both events are allowed, and what work must be new during Round 2. Do not assume a name change resolves those questions.

Follow actual Flow instructions shown for the activity. No promo code, usage threshold, scoring mechanism or Top-10 eligibility formula is established by this plan.

Google city build events have their own rules and dates. They do not set Scaler's build window. Final Scaler scope must answer the common problem released on 27 November.

For the detailed preparation checklist, see [13 November plan](SCALER_13_NOV_PLAN.md).
