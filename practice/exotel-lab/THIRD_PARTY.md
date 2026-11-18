# Lab dependencies and attribution

The retained Exotel transport lab is a separate experiment from the Ph2AI product service.

- The lab calls Google Gemini through the Google Gen AI SDK.
- The optional Hindi/English lab voice path uses Mithi TTS; the lab Dockerfile pins its model snapshot and installs that package's own requirements. See the [Mithi model page](https://huggingface.co/Oomni/mithi-v1-flash) for current terms.
- PyTorch, FastAPI, Uvicorn, and other installed packages retain their respective licenses.
- Exotel supplies the PSTN transport under the account's service terms.

The Ph2AI product code and its dependencies are documented separately. No caller audio, transcript, or model weights are checked into this repository.
