# Exotel transport lab

This is the source for the separate `motabhai-exotel-lab` Cloud Run service in `asia-south1`. It is retained as a reproducible transport test harness; it is not the Ph2AI demo line or production assistant. The active Ph2AI product code lives under `src/motabhai`.

## What it contains

- Authenticated echo and Gemini test endpoints.
- A bounded A/B PCM audio bridge with independent resampling and cleanup.
- A manually gated Exotel outbound-call probe; dry-run is the default.
- Offline protocol tests. These do not establish live Exotel call delivery.

The Cloud Run image copies only `requirements.txt`, `app/__init__.py`, `app/audio.py`, and the required `lab/` modules. Legacy website pages, Meta bot code, and old Windows deployment scripts have been removed from this repository because the lab does not use them.

## Local checks

Use Python 3.11 or 3.12. Keep `.env.lab` and `.lab-private/` local; both are ignored by Git. Never paste or print their contents, tokens, call URLs, or phone numbers.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_google_live.py tests/test_lab_*.py
```

The remote service uses one Cloud Run instance and one Uvicorn worker because the lab registry is in memory. This limits its scaling and is only a lab constraint; it does not solve multi-instance session routing for translated calls in the Ph2AI service. A scaled bridge needs shared coordination and audio relay.

The manual Exotel probe requires a designated, consenting test recipient and explicit `--execute`; do not enable automated retries. Account permission, call billing, caller ID, both-leg audio, consent, and terminal teardown must be verified separately before describing a real call as working.
