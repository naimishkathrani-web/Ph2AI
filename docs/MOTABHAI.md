# MotaBhai — historical concept draft

> Superseded on 9 November 2026. This file preserves the earlier baseline and contains unverified present-tense capability claims and an outdated outbound-call description. Do not paste its answers into submissions or treat its instructions as implementation requirements. Use PRODUCT_VERSIONS.md, ARCHITECTURE.md, CALLING_SCENARIOS.md, CALL_FLOW.md, BUILDATHON_SUBMISSION.md and STARTUP_PROJECT_DETAILS.md for the current proposal. V0 includes voice, independent two-way SMS and translated external voice; the outbound adapter may use Exotel or another provider. Declare V1 smartphone-app intention in both entries, with implementation later.

Early MVP: phone-first Google AI for India. Assist on a normal call or SMS. Translated person-to-person calls by dialing Motabhai first. No app required for either.

Do not name the telephony vendor in Buildathon or Scaler submissions.

## Locked call flow

Prompts stay to a few words, in the caller’s preferred language. No long menus.

Remember only the caller number and preferred language. Do not open with “which language?” Detect it from the first words.

### First call

1. “Motabhai.” Then listen.
2. If they speak and the language is recognized, ask in that language: “Use this language?” Yes saves it. The first sentence is kept: if it was already a question, answer it next; if it was a call request, continue the call setup. They do not repeat themselves.
3. If they say no, one short “Which language?” in the language just detected, then save the answer.
4. If nothing is heard: Hindi for India numbers (+91), English for every other country. Then listen again and follow step 2.

### Every call after language is set

“Assistance, or a call?”

- They ask a question, or say assistance → Assist. Answer in the preferred language.
- They say call → Translate.

If an Assist question is in another language, one short check before the answer:

“Switch language to this?”

- No → answer the question already heard, in the current preferred language.
- Yes → save the new language, then answer that same question in it.

### Translate

“Number, then hash.”

They dial the number and press `#`, or speak the number and press `#`.

“Their language?”

Read the number back in a few words. On yes, ring them and translate both ways. Caller hears their preferred language. The other person hears the language just chosen.

A question never starts a call. A call starts only after they choose call and end the number with `#`.

## Preference store

PostgreSQL 18 is already running on this server (`postgresql-x64-18`). Use it. Do not store call audio, transcripts, or destination numbers in this table.

Table `caller_language`:

| Column | Purpose |
|---|---|
| `caller_e164` | Primary key. Inbound calling number. |
| `preferred_language` | BCP-47 code (`gu`, `hi`, `ta`, `en`, …). |
| `created_at` | First call. |
| `updated_at` | Last language change. |
| `last_seen_at` | Last inbound call. |

`psql` is at `C:\Program Files\PostgreSQL\18\bin\psql.exe` and is not on PATH. Keep the database private. Language preference is the only caller data kept.

## Where each path sits

- Assist: caller ↔ Motabhai. Google speech with language detect → Gemini → speech out in the preferred language. SMS: native-language text → Gemini → SMS reply in that language.
- Translate: caller ↔ Motabhai ↔ other phone. Caller dials Motabhai, then the other number. Gemini Live Translate sits on the two audio legs. No app. No carrier intercept. Both sides can be feature phones.
- Pressing a code on a normal Jio/Airtel call that never reaches Motabhai needs a telco deal. That is not this flow.
- A smartphone VoIP app is a later extra, not required for the locked flow.

## Potential (problem → solution)

India’s services and trade still break on language. Government localisation notes say more than 90% of Indians are non-English speakers, while many public sites and apps stay English-first; checks of central sites have found only a few available in multiple regional languages. People who speak Tamil, Telugu, Bengali, Gujarati, Marathi, Kannada, Malayalam, Punjabi, Odia, and other languages miss schemes, helplines, and forms, especially when typing or reading is hard. A Gujarati shop cannot talk cleanly to a Tamil supplier, or to a French, German, or Chinese buyer. Premium phones and a few foreign networks already translate calls. Feature phones and most mid-range Androids in India do not.

Motabhai covers that on one number, with Google Gemini and Google Cloud:

1. Assist now: call or SMS in the user’s language, auto-detected on calls, native script on SMS, short answers, no app, no Aadhaar, OTP, PIN, or eligibility decision.
2. Translate next: dial Motabhai, enter the other number, live speech-to-speech across Indian languages and global languages (French, German, Chinese, and the rest of Gemini Live Translate). Feature phone to feature phone.
3. Beyond: more Indian languages as Google speech allows; SMS for the same brain; prepaid packs for small shops; a VoIP app only where data calls are cheaper; a handset or Android partnership only if a platform wants the India pattern. Motabhai does not claim an empty market. It reaches the phones those products miss, at call-bridge cost instead of a premium handset.

## Paste — Google Buildathon (each field ≤1024)

**Challenge:** Open Innovation

**Stage:** Minimal Viable Product (MVP)

**One-sentence summary**

Motabhai is an early MVP that puts Google Gemini on a normal phone call and SMS so people can get help in their own Indian language, and can also place a second call through Gemini Live Translate so two people talk across languages—no app required.

**Problem**

More than 90% of Indians are non-English speakers, yet many government websites and support flows stay English-first. Schemes, helplines, and forms therefore miss people who speak Tamil, Telugu, Bengali, Gujarati, Marathi, Kannada, Malayalam, Punjabi, Odia and other languages—especially when typing or reading is hard. The same barrier blocks small businesses: a Gujarati seller calling a Tamil supplier, or an Indian trader calling a French, German or Chinese buyer, still needs English in the middle. Live call translation exists on some premium phones and a few overseas networks, but not on a typical feature phone or mid-range handset. Motabhai is the phone-first layer for both gaps: language access to everyday guidance, and person-to-person talk across languages.

**Who would be a typical user/customer?**

Primary users: feature-phone and mid-range smartphone users across India who need scheme, work, office or everyday answers in their own language without an app—farmers, gig and daily-wage workers, elders, and first-generation students. Secondary users: small shop owners and traders who must call suppliers or buyers in another Indian state or another country. Paying customers later: prepaid packs for those users, MSME packs for translated business calls, and optional partners such as NGOs, state helplines or handset makers who want India-language voice without building it themselves. Judges and pilots dial the same public number.

**Solution**

First call: “Motabhai,” then listen. Language comes from the caller’s first sentence and is confirmed in that language with one short yes. Silence falls back to Hindi for India numbers and English for other countries. The choice is saved against the phone number. Later calls ask: “Assistance, or a call?” A question gets a short Gemini answer in the preferred language; if they spoke another language, one yes/no can switch it. For a call they enter the other number (dial or speak, then #) and that person’s language; Gemini Live Translate bridges both phones. SMS uses the same Gemini brain in the sender’s script. No app for this flow. Safety: no Aadhaar, OTP, PIN or bank details; no eligibility decisions; consent before a translated call. Stack: Google Gemini, Google speech, Gemini Live Translate, Google Cloud.

**Potential business model**

Prepaid call and SMS packs for Assist (pay-as-you-go minutes for language help). Per-minute or monthly packs for Translate when a small business bridges a second call. Pilot fees from NGOs, civic partners or state helplines that want a voice front door in Indian languages. Later: wholesale minutes to handset or dialer partners, and a low-cost VoIP app for data calls. Early revenue is prepaid India usage; B2B packs and partnerships scale after the live line proves retention. Google AI and Cloud costs sit inside the minute price. No ads on the call. No sale of call content.

**Primary competitors and how Motabhai is different**

Competitors: Google Pixel Voice/Live Translate and Samsung Galaxy call translate (premium smartphones only); Apple Live Translation on newer iPhones; JioTranslate for call translation as an app; overseas network products such as T-Mobile Live Translation; chatbots and IVRs that assume English or keypad menus. Motabhai is different because it works on a normal phone call and SMS with no app, serves feature phones and mid-range handsets, auto-detects the caller’s Indian language, and offers two products on one number—Gemini Assist for schemes and everyday help, and Gemini Live Translate when the caller bridges a second person. We do not claim an empty market; we reach the phones and users those products miss.

**Primary and secondary target countries**

Primary: India. Secondary later: countries with large Indian-language and diaspora calling needs (UAE, USA, UK, Canada, Singapore) and other multilingual markets where feature-phone or mid-range users still need phone-first Assist and call translation. Launch and City Buildathon focus stay India-only.

**How are you planning to use AI for this solution?**

AI is the product core, not a side feature. On Assist calls, Google speech hears the caller, detects language, and Gemini returns a short safe answer that is spoken back; on SMS the same Gemini brain answers in the sender’s script. On Translate, Gemini Live Translate turns both sides of a bridged call into speech-to-speech across Indian and global languages. Language preference is confirmed once and stored; later turns stay in that language unless the caller switches. Safety rules block identity secrets and eligibility decisions. No ads and no sale of call content.

**Google AI model(s) to select**

Tick: Gemini API, Gemini Live. Leave Omni, Gemma, Nano Banana, Lyria unticked unless a later feature needs them.

**How will you leverage the selected Google AI models?**

Gemini API powers Assist: understand the question, keep answers short, stay in the preferred language, and refuse Aadhaar, OTP, PIN or eligibility claims. Google speech (with Gemini) detects language from the first sentence and drives TTS replies. Gemini Live handles real-time audio for natural Assist turns where needed. Gemini Live Translate powers the person-to-person path: after the caller enters another number, both audio legs stream through Live Translate so each hears the other in their language. Prototyping and prompts start in Google AI Studio; production calls hit the Gemini APIs from our Motabhai service on Google Cloud.

**Development platforms**

Tick: Google AI Studio, Others. Others = Motabhai voice/SMS gateway, Postgres for language preference, and the India phone bridge for inbound and outbound legs.

**How do you intend to deploy and scale on Google Cloud?**

Run Motabhai as containerised services on Google Cloud (Cloud Run or GKE) behind HTTPS load balancing. Gemini and Live Translate via Google APIs; speech in and out on the same path. Cloud SQL (Postgres) stores only caller number and preferred language. Secrets in Secret Manager; logs and metrics in Cloud Logging/Monitoring; autoscaling on concurrent calls. Start with one region in India (asia-south1), then add capacity and a second region as call volume grows. Phone minutes stay on the telephony bridge; AI and app scale on GCP so Assist and Translate share one stack.

**How did you hear about the Buildathon?**

Through Google / startup ecosystem channels and Hack2Skill listings while researching AI startup programmes in India for a phone-first Gemini product.

## Paste — Scaler × Wispr

Voice-first Motabhai for India. People dial a number. Motabhai hears the first sentence, detects the language, and asks in that language if it should be saved. India callers who stay silent are greeted in Hindi; callers from other countries in English. Then they either ask Gemini for help or place a translated call to another phone. SMS can be typed in the user’s own script. Feature phones included. Wispr Flow is how we write and build. The product brain is Google Gemini, including Gemini Live Translate on the person-to-person path.
