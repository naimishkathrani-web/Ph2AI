# Ph2AI first-call setup and returning-caller greetings

Version 1.0 | Prepared November 11, 2026 | Applies to the voice MVP

## Intended experience

Ph2AI starts with the phone number provided by the inbound telephony event as a provisional profile key. The number is not proof of a person's identity, and callers may share a phone.

For a new number, create an in-memory onboarding session. Do not write a Firestore profile until the caller agrees to save preferences. Initialize the session like this:

| Field | Initial value | Set when |
|---|---|---|
| Caller phone number | Normalized inbound caller ID, if available | Call start; used as lookup key only |
| Caller name | `NULL` | Caller states and confirms a name |
| Preferred language | `NULL` | Language detection plus caller confirmation |
| Assistant name | `Phone AI Assistant` | Caller optionally chooses a custom name |
| Onboarding complete | `false` | Caller confirms setup |
| Save consent | `pending` | Caller explicitly agrees or declines |

If the number is blocked, withheld, or unavailable, use a guest session. Do not infer identity from caller ID.

## First call

1. Before sending caller speech to Google, disclose that call audio will be processed in the US and ask the caller to press 1 to continue. The service discards incoming audio until DTMF 1 is received. If the caller hangs up, does not consent within 30 seconds, or presses another key, do not send their speech to the AI service.
2. Begin with a short, clear English prompt: “Hello, I am your Phone AI Assistant. Which language would you like to use? You can answer in any language, and you may give me a name.” The generic assistant name is the default unless the caller chooses a custom one.
3. Listen to the caller's response and detect the language. If confidence is low or the response is ambiguous, ask the caller to repeat or choose a language.
4. Repeat the greeting in the detected language. Confirm the preferred language before saving it.
5. Ask what name to use for the caller. Optionally ask what name the caller would like to use for the assistant; skipping this keeps the assistant name as “Phone AI Assistant.”
6. Read the profile choices back in the preferred language. Ask permission to remember them for future calls.
7. If the caller agrees, save the normalized caller number, confirmed caller name, preferred language, assistant name (default or caller-chosen), consent state and timestamps. Do not save audio or call transcripts. If the caller declines, keep the details only in the active call and clear them at hangup.

When the caller does not choose a custom assistant name, introduce as “I am your Phone AI Assistant.” Do not block assistance if the caller skips a name, language selection or custom assistant name; use the current session's detected language where possible and continue as a guest. `onboarding_complete` remains false in the active session until the caller confirms setup. If the caller declines profile storage, do not create a Firestore profile; clear session details at hangup.

## Returning calls

When an existing consented profile matches the inbound number, use its confirmed preferred language and caller name. If the caller supplied an assistant nickname, use it in the greeting. Example:

> “Kem cho, Naimishbhai? Bolo Motabhai, tamari su seva kari shaku aaje?”

This example uses “Motabhai” only as a nickname chosen by this caller. Ph2AI remains the product name. If no nickname is saved, use the generic assistant identity, for example: “Hello, I am your Phone AI Assistant. How can I help you today?”

If a saved preference fails to match the caller's current speech, offer to change the language. On shared lines, let the person correct or bypass personalization. Provide a way to update or delete saved preferences.

## Database and MVP profile schema

Use **Cloud Firestore** as the durable profile store for the MVP, with the Cloud Run service and database in the same US region (initial target: `us-central1`). For this small profile lookup, Firestore is the fastest practical managed choice: it avoids database-server startup and connection-pool overhead. It is not Google's lowest-latency datastore in every workload; Memorystore for Redis can be faster for hot in-memory reads, but adds cache and persistence complexity. Add Redis only if measurements show Firestore lookup time is a real call-start bottleneck.

Create one Firestore database in the Google Cloud project and one collection named `caller_profiles`. Firestore is a document database, so these are document fields rather than relational table columns. For the MVP, use the normalized E.164 number as the document ID:

```text
caller_profiles/{phone_number}
```

This gives a direct profile lookup without a separate query or another table. Never print the number to logs. Treat caller ID as a lookup hint, not proof of identity, because numbers may be shared or spoofed. A production hardening step can replace the raw number document ID with an HMAC-derived key. Do not retain audio or transcripts.

Store only the values needed for the returning-call experience:

```text
caller_name                 string | null; set only after caller confirms
preferred_language          string | null; BCP-47 tag, e.g. hi-IN, gu-IN, en-IN
assistant_name              string; default "Phone AI Assistant"; caller may choose a custom name
onboarding_complete         boolean; true after setup is confirmed and saved
profile_consent             "granted"; a document is created only after permission to save
consent_version             string; identifies the notice the caller accepted
consented_at                timestamp
created_at                  timestamp
updated_at                  timestamp
```

`phone_number` is the Firestore document ID, not a second field. A missing profile means new or guest caller. `onboarding_complete=false` is the first-ring/session default; do not persist a false profile just to mark that the number called. After consent and confirmed setup, write the profile with `onboarding_complete=true`. If the caller declines saving, no profile document is created. One collection is enough for the MVP; call state stays in memory, and no separate calls, transcripts, or message-history collection is needed.

Keep `assistant_name` set to the standard "Phone AI Assistant" unless the caller chooses a custom name. If they do, save that chosen name only after they consent to profile storage. If they skip setting one, the spoken self-introduction must be: “I am your Phone AI Assistant.”

Protect the record with database access controls and encryption at rest and in transit. Keep model prompts and operational logs free of caller numbers, names and transcripts. Apply a defined retention period and support deletion. Because the MVP uses US-region AI services, disclose US audio processing before live calls and obtain the required consent for processing.

## Acceptance criteria

- A first-time caller starts with `onboarding_complete=false` in session state, caller name and preferred language unset, and assistant name set to “Phone AI Assistant.”
- The US audio-processing disclosure and consent check happen before caller speech is sent to Google.
- The English opening prompt plays once, then the system detects the caller's spoken language and repeats a greeting in that language.
- The system confirms language, caller name and optional custom assistant name before writing preferences to the profile.
- No profile document is created when the caller declines saving; the call still continues where AI-processing consent allows it.
- A returning caller receives a greeting in the saved language with the saved caller name and assistant name.
- If the caller never chose a custom assistant name, the assistant introduces itself as “I am your Phone AI Assistant.”
- Hidden caller ID, low-confidence language detection, shared-phone correction, preference update, opt-out and profile deletion have explicit handling.
- Audio and transcripts are not persisted by this feature.
