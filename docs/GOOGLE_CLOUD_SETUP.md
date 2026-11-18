# Google Cloud setup and model claim checks

Updated 10 November 2026 (IST).

- User-selected project: motabhai-514305, newly created by the user.
- User reports a new account with $300 welcome credit. Project billing is verified enabled and the linked billing account is open; remaining promotional balance and model inference access are not yet independently verified.
- Google Cloud CLI 592.0.0 is installed. Browser sign-in succeeded; current CLI project is motabhai-514305. The project is ACTIVE and named MotaBhai.
- Enabled the Cloud Run, Cloud Build, Artifact Registry, Secret Manager and Vertex AI APIs successfully. No application, build, database, VM or secret was created and no paid model request was executed by this setup work.

## Model claims

Gemini 1.5 Flash accepted audio input but generated text; it is not the native streaming audio-output model described in the supplied passage. Evaluate a currently supported Gemini Live native-audio model through the intended Google Cloud endpoint, then pin the exact tested model ID.

Native audio can simplify the speech pipeline and reduce overhead. It does not guarantee instant responses: endpointing, telephone buffering, network transit, model processing and tool calls contribute delay. Measure real end-of-speech to first audible response.

A large context window does not prevent hallucinations or guarantee application state. Keep destination numbers, confirmed languages, call IDs and execution state in application data; validate tool arguments and ground changing factual answers in checked sources.

The supplied Dubai Championship judging claim has not been verified against a named official event/rubric. Do not import it into Google Startup Buildathon or Scaler submission claims.

## Billing route

Google's current Gemini API billing guidance excludes newly issued $300 Google Cloud Welcome/Free Trial credits from Gemini API/AI Studio usage. Google Cloud model services and infrastructure have their own eligibility, account requirements and quotas. Verify those on this project rather than assuming an AI Studio API key spends the welcome balance.

After browser sign-in, inspect project access, lifecycle, billing linkage/account state and enabled APIs first. Then determine the minimal APIs and deployment/model configuration needed for the separate Exotel lab. Do not upgrade billing or purchase commitments automatically.

## Sources

- https://storage.googleapis.com/deepmind-media/gemini/gemini_v1_5_report.pdf (model card: text output)
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api
- https://publicpolicy.google/article/answering-the-biggest-questions-about-generative-ai-at-google/
- https://ai.google.dev/gemini-api/docs/billing
- https://docs.cloud.google.com/free/docs/free-cloud-features
- https://docs.cloud.google.com/sdk/docs/authenticate
