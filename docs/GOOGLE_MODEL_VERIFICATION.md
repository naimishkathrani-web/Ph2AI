# Ph2AI Google model access check

Checked 12 November 2026, using the already authenticated Google Cloud account for project `motabhai-514305`.

## Results

- Google Cloud project lookup succeeded, Vertex AI is enabled, and billing is linked.
- An authenticated, low-token Gemini 3.5 Flash `generateContent` request returned a candidate from the US multi-region (`locations/us`). This verifies model access and a nonzero usable request allowance at the time of the check; it is not a sustained-rate, concurrency, or production-capacity quota measurement.
- A short Gemini 3.8 Flash TTS request returned an audio payload from the US multi-region. This verifies model access for the voice synthesis step.
- The SDK pipeline generated synthetic 24 kHz speech, sent that synthetic audio to Gemini 3.5 Flash, received a transcription and reply, and completed successfully.
- Firestore was enabled and a standard database was created in `us-central1`. A synthetic, reserved test number was written to `caller_profiles`, read back with consent fields, and deleted afterward.
- No caller audio, real phone call, SMS, or translated call was sent or tested.

## Selected voice path

- Audio understanding and reply: `gemini-3.5-flash`, US multi-region. The model accepts audio input and returns text; it does not support Gemini Live API.
- Speech output: `gemini-3.8-flash-tts`, US multi-region. The current model page lists 132 supported languages.
- Profile storage: Cloud Firestore database in `us-central1`. The dedicated Ph2AI runtime identity has Vertex AI User and Datastore User project roles.
- Runtime region must remain configured as `us`. The voice and SMS adapters refuse another Vertex region.

## Translation gate

The current Gemini 3.5 Live Translate preview is available only in the global location. That does not satisfy the US-only processing plan, so no translated audio is routed through it and `MOTABHAI_TRANSLATION_ENABLED` remains off. An authorized carrier and usable outbound route are also required for ordinary phone numbers.

## References

- [Gemini 3.5 Flash model details](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash)
- [Gemini 3.8 Flash TTS model details](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash-tts)
- [Gemini 3.5 Live Translate model details](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-live-translate)
