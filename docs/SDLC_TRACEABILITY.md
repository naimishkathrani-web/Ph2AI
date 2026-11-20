# Ph2AI SDLC Traceability Matrix (RTM / BRD / FDD / TDD)

**Project**: Ph2AI – Real-Time Bidirectional Multilingual Telephone Bridge & Voice Assistant  
**GCP Project**: `motabhai-514305` | **Cloud Run Service**: `ph2ai-mvp`  
**Latest Revision Baseline**: `ph2ai-mvp-00058-gb4` (2 vCPU, 2 GiB RAM, concurrency 10, `--no-cpu-throttling`)  
**Main Branch**: `main`  

---

## 1. System Overview & Architecture Boundary

```mermaid
flowchart LR
    Caller[Caller: Naimish] -->|Inbound Audio 8kHz| LegA[Exotel Leg A: Caller]
    LegA <-->|WebSocket wss://.../voice| CloudRun[Cloud Run: ph2ai-mvp]
    
    subgraph CloudRunRelay [Cloud Run Dual-Stream Isolated Audio Bridge]
        Router[Deterministic Router & Floor Manager]
        SilenceTail[300ms Silence Tail Injector]
        ComfortGen[Rhodes Comfort Music Generator]
        LiveA2B[Gemini Live Translate: Leg A -> Leg B]
        LiveB2A[Gemini Live Translate: Leg B -> Leg A]
    end

    CloudRun <-->|WebSocket wss://.../leg-b| LegB[Exotel Leg B: Recipient]
    LegB -->|Outbound Audio 8kHz| Recipient[Recipient: Son / Wife]
```

### Key Architectural Constraints
1. **Isolated Dual-Leg Audio**: No raw audio is ever cross-forwarded between legs. Caller hears only translated voice & comfort music; Recipient hears only translated voice & comfort music.
2. **Floor Control & 300ms Silence Tail**: Only the active speaker streams to Gemini; on speech pause, 300ms of zero PCM frames are injected to conclude Gemini's VAD turn immediately without starvation lag.
3. **Deterministic Routing**: Python FastAPI routing operates with <1ms latency, 0 inference cost, and zero hallucination risk.

---

## 2. Requirements Traceability Matrix (RTM)

| Feature ID | BRD (Business Need) | FDD (Functional Requirement) | Code Implementation (File & Symbols) | TDD (Test Verification) |
|---|---|---|---|---|
| **FEAT-01** | **Inbound Service Choice & IVR Menu** | Dual-mode menu: Option 1 (AI Assistant) and Option 2 (Direct Keypad Translated Call). Voice prompt: "say or press 1 / 2". | `src/motabhai/google_voice.py`<br>• `_wait_for_service_choice()`<br>• `serve_google_call()` | `tests/test_translation.py`<br>• `test_spoken_consent_accepts_dtmf_keypad_input`<br>`tests/test_core.py` |
| **FEAT-02** | **Recipient Consent & Screening** | Deterministic screening: outbound leg plays caller name, explains AI recording/processing, requires DTMF 1 to connect. | `src/motabhai/translation.py`<br>• `serve_recipient()`<br>• `_collect_digits()` | `tests/test_translation.py`<br>• `test_spoken_consent_accepts_dtmf_keypad_input`<br>• `test_unanswered_call_restores_test_flags_for_retry` |
| **FEAT-03** | **Dual-Stream Isolated Audio Bridge** | Complete audio isolation eliminating echo, double-voice, and clicks. No raw PCM pass-through. | `src/motabhai/translation.py`<br>• `_serve_audio()`<br>• `audio_sender_worker()`<br>• `send_source_audio()` | `tests/test_translation.py`<br>• `test_earcon_and_floor_locking_fields`<br>• `test_ai_speaking_duration_calculation` |
| **FEAT-04** | **Turn-Taking Comfort Music & Earcons** | Soft pentatonic chords during translation lag; pleasant chime earcon on connection; stops cleanly on 8s idle. | `src/motabhai/translation.py`<br>• `_COMFORT_MUSIC`<br>• `_generate_comfort_music()`<br>• `_generate_chime_earcon()`<br>• `audio_sender_worker()` | `tests/test_translation.py`<br>• `test_comfort_music_generation_and_mix`<br>• `test_earcon_and_floor_locking_fields` |
| **FEAT-05** | **Low-Latency 300ms Silence Tail** | Eliminate 1.5–2s Gemini VAD hang by injecting 3 zeroed frames upon voice stop. | `src/motabhai/translation.py`<br>• `send_source_audio()`<br>• `TranslationCall.silence_frames_sent` | `tests/test_translation.py`<br>• `test_has_speech_detection`<br>• `test_earcon_and_floor_locking_fields` |
| **FEAT-06** | **Family Contact Directory & Quick Dial** | Spoken and keypad resolution for Son (+918320556026), Wife (+919110829693), Caller (+917016899689). Multilingual auto-detection. | `src/motabhai/profiles.py`<br>• `FAMILY_CONTACTS`<br>• `lookup_contact_by_query()`<br>`src/motabhai/translation.py`<br>• `_parse_spoken_call_command()`<br>• `is_call_request()` | `tests/test_translation.py`<br>• `test_family_contacts_and_spoken_command_lookup`<br>• `test_parse_spoken_call_command` |
| **FEAT-07** | **Multilingual Code-Switching & Anti-Hallucination** | Gemini Live prompt for code-switching (EN, HI, GU, FR, DE, PA, MR) with strict anti-babbling constraints. | `src/motabhai/translation.py`<br>• `_serve_audio()` (`translation_prompt`)<br>• `greetings` dict (including Punjabi) | `tests/test_translation.py`<br>• `test_recipient_greetings_by_language`<br>• `test_language_detection_normalizes_supported_live_translate_tags` |

---

## 3. Contact & Profile Directory Reference

| Relationship / Tag | Target Phone (E.164) | Primary / Default Language | Supported Code-Switching Languages |
|---|---|---|---|
| **Son** (`son`, `dikro`, `beta`, `putra`) | `+918320556026` | `fr-FR` (French) | EN, HI, GU, FR, DE, PA, MR |
| **Wife** (`wife`, `biwi`, `patni`, `bayko`) | `+919110829693` | `gu-IN` (Gujarati) | GU, HI, EN |
| **Caller / Self** (Naimish) | `+917016899689` | `en-IN` (English) | EN, HI, GU |

---

## 4. Code File & Function Index

| Source File | Primary Responsibility | Critical Functions / Data Structures |
|---|---|---|
| `src/motabhai/translation.py` | Dual-stream bridge, floor locking, silence tail, Exotel outbound dialing, Gemini Live Translate session. | `TranslationCall`, `TranslationCallManager`, `start_keypad_demo()`, `collect_and_start()`, `serve_recipient()`, `_serve_audio()`, `_parse_spoken_call_command()`, `_generate_comfort_music()`, `_generate_chime_earcon()` |
| `src/motabhai/profiles.py` | Contact directory, caller profile loader, E.164 normalization, relationship resolution. | `FAMILY_CONTACTS`, `lookup_contact_by_query()`, `normalize_e164()`, `CallerProfileStore` |
| `src/motabhai/google_voice.py` | Inbound call lifecycle, initial consent IVR, service menu routing, TTS caching. | `serve_google_call()`, `_wait_for_service_choice()`, `_google_speech()`, `_phone_greeting_audio()` |
| `src/motabhai/audio.py` | PCM resampling between 8 kHz (Exotel telephony), 16 kHz (Gemini VAD input), and 24 kHz (Gemini audio output). | `Resampler`, `_pcm_from_wav()` |
| `src/motabhai/server.py` | Exotel WebSocket framing, JSON-RPC event protocol, audio pacing clock. | `ExotelLeg`, `ProtocolError` |
| `tests/test_translation.py` | Comprehensive unit & regression tests (37 test functions). | Tests for all RTM features (FEAT-01 to FEAT-07). |

---

## 5. Deployment & Runtime Operations

* **Cloud Run Configuration**:
  * Minimum Instances: 1
  * CPU: 2 vCPU
  * Memory: 2 GiB
  * Concurrency: 10
  * CPU Allocation: `--no-cpu-throttling` (ensures background async tasks and audio queues are never starved)
* **Health & Diagnostics Endpoints**:
  * `/health` – Basic liveness check.
  * `/readiness` – Checks Google GenAI credentials and environment validity.
