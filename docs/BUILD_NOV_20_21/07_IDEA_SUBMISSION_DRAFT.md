# Startup Buildathon Idea Submission - Review Draft

Prepared 11 November 2026 | Participation: Solo | Team size: 1 | Portal status: **Not submitted**

The stage is described as **MVP** for a narrow initial voice-assistant prototype: one live test call completed a short conversation. Reliability, the correct MotaBhai voice identity, and migration from the predecessor Meta stack to Google are still in progress. Independent SMS and translated external calls are Buildathon targets, not current features. A MotaBhai smartphone app prototype is a stretch goal. Review the wording before submission; do not treat the portal's saved form as submitted.

## Portal fields

**Challenge**  
Open Innovation

**One-sentence product summary**  
MotaBhai is a phone-first multilingual assistant, starting with a tested voice prototype and expanding to independent AI assistance by SMS and translated calls, with a smartphone app prototype as a stretch goal.

**Main problem**  
People need everyday help and clear conversations across languages and different kinds of phones. App-based AI is not available during an ordinary phone call, and people cannot assume that both sides of a conversation share a smartphone app. This can make it harder to clarify an order, understand local information, or speak with family across languages. MotaBhai will test whether phone-first voice, SMS, and translated calling can reduce that friction in multilingual communities in India. These user needs are hypotheses to validate; people with feature phones do not all have the same reading, language, or service needs.

**Typical user/customer**  
Initial user hypotheses include a shopkeeper and supplier who need to clarify orders across languages; a worker seeking understandable local guidance; and a family where an older relative uses an ordinary phone while others use smartphones. The first discovery group should be one reachable community, such as local traders who regularly speak with suppliers in another language. These are target hypotheses, not validated customers.

**Proposed solution**  
MotaBhai has an early phone-assistant prototype; one live test call reached a short conversation, but response reliability and the MotaBhai voice identity still need work. The current test uses a predecessor Meta-based voice stack; Google migration is in progress and is not yet demonstrated end to end. The Buildathon target is to make Google-powered incoming voice assistance reliable, add an independently initiated two-way SMS path, and build a translated outgoing voice call with separate audio directions. SMS depends on verified account delivery and DLT setup; translated calls depend on an India-region model and an authorized outbound route. A MotaBhai smartphone app prototype with chat and optional @Gemini assistance is a stretch goal if the three phone paths are on track. Future app-to-app translated voice/video and app-to-ordinary-phone voice remain later work.

**Stage**  
Select **Minimal Viable Product (MVP)**. Clarifying scope: an early voice-assistant prototype has completed a short live conversation in a test call. This is not a claim that SMS, translated calls, Google migration, or a polished app already work. Reliability and branding remain in progress.

**Potential business model**  
Test pay-per-use pricing for AI-assisted calls and messages, translated-minute bundles for small businesses, and organization-sponsored access for trader groups or community organizations. First validate per-minute and model costs, repeat use, and willingness to pay. No commercial partner, price, or payment flow is confirmed.

**Competitors and differentiation**  
Alternatives include general AI assistants, translation apps, human interpreters, and phone-based help lines. MotaBhai's hypothesis is that one phone-first service can combine spoken assistance, independent SMS assistance, and translated calls that reach people on ordinary phones. A future app could add contextual AI help and translated app calls. This distinction must be validated through task success, language quality, reliability, and cost; no exclusivity claim is made.

**Target countries**  
India first, with an initial pilot around a reachable user group and a small number of tested languages. Other multilingual markets may be considered later, subject to demand, language coverage, data policy, telephony access, and cost.

**How are you planning to use AI?**  
Use Google Gemini through Vertex AI for concise spoken answers and SMS question answering, with a local text-to-speech engine for phone audio. Keep the first caller question available so the user does not need to repeat it, and give a clear fallback if the model is unavailable or uncertain. The Buildathon will test an India-region model endpoint and live account quota before connecting caller data. A translated-call path would process each speaker separately and return translated speech to the other person; it will only be enabled after a suitable India-region model is verified. App @Gemini participation will be explicit and share only the context the user selects.

**Google AI model(s)**  
Select **Gemini API**. Describe Gemini 3.5 Flash through Vertex AI at `asia-south1` as the intended model path, subject to account access and quota. Do not select Gemini Live for translated calls until regional availability is confirmed. Local Mithi text-to-speech is not a Google model.

**How will you leverage the selected models?**  
Gemini through Vertex AI will interpret caller speech and produce concise answers, then the service will synthesize speech for the call. The same answer service will process an independent SMS conversation. For translated calls, the application will keep each speaker's audio separate, translate each direction, and send synthesized speech to the other participant. These are planned integrations; the current prototype has not demonstrated the Google model path, SMS, or translated calling end to end. No participant audio will be sent to a global-only translation endpoint.

**Development platforms**  
Select **Google AI Studio** and **Google Antigravity**. Use AI Studio to explore prompts and models with synthetic examples; use Antigravity to implement and review the application. Google Cloud CLI will support build, test, and deployment work. Do not send real caller audio or private conversations to AI Studio experiments.

**How do you intend to deploy and scale on Google Cloud?**  
Build a containerized service on Cloud Run in `asia-south1`, using Vertex AI for Gemini, Secret Manager for provider credentials, and Cloud Build plus Artifact Registry for controlled deployments. Start with one instance and low concurrency while measuring response delay, errors, and cost. Keep audio and transcripts out of logs and do not retain them by default. Cloud hosting in India does not itself prove that a model endpoint or phone provider processes every request in India; verify each route before live use.

**How did you hear about the Buildathon?**  
Social media.

## Deck and review checklist

- Upload the matching PDF deck only; the portal limit shown is 5 MB.
- The deck and the text above distinguish the current voice prototype from Buildathon targets and the optional app prototype.
- Check that **MVP** is still the stage you want to submit after reviewing the limitation wording above.
- The portal has not been submitted by Codex; review every field and submit yourself.
