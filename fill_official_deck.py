"""Fill the official Hack2Skill / Google Startup Buildathon template PPTX with Ph2AI content."""
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

PPTX_PATH = Path(r"output\Startup Buildathon _ Idea Submission Deck.pptx")
BACKUP_PATH = Path(r"output\Startup Buildathon _ Idea Submission Deck_ORIGINAL.pptx")

# Colors
NAVY = RGBColor(20, 40, 80)
BLUE = RGBColor(66, 133, 244)
GREEN = RGBColor(16, 185, 129)
DARK = RGBColor(30, 30, 30)
CHARCOAL = RGBColor(50, 50, 50)
MUTED = RGBColor(100, 100, 100)


def format_run(run, text, size=11, bold=False, color=CHARCOAL, font_name="Calibri"):
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font_name


def format_bullet(paragraph, title, body, bullet_char="● ", size=10.5, title_color=NAVY, body_color=CHARCOAL):
    paragraph.space_after = Pt(7)
    paragraph.line_spacing = 1.15
    # Bullet symbol
    r_sym = paragraph.add_run()
    format_run(r_sym, bullet_char, size=size - 1, bold=True, color=BLUE)
    # Title prefix
    r_title = paragraph.add_run()
    format_run(r_title, title + ": ", size=size, bold=True, color=title_color)
    # Body text
    r_body = paragraph.add_run()
    format_run(r_body, body, size=size, bold=False, color=body_color)


def build_deck():
    prs = Presentation(str(BACKUP_PATH))
    print(f"Loaded template with {len(prs.slides)} slides")

    # ==========================================
    # SLIDE 2: COVER SLIDE
    # ==========================================
    s2 = prs.slides[1]
    # Expand Shape 1 for full width
    box2 = s2.shapes[1]
    box2.left = Inches(0.5)
    box2.top = Inches(3.25)
    box2.width = Inches(9.0)
    box2.height = Inches(2.2)
    tf2 = box2.text_frame
    tf2.word_wrap = True
    tf2.clear()

    # P1: Team & Project Header
    p1 = tf2.paragraphs[0]
    p1.space_after = Pt(6)
    r = p1.add_run(); format_run(r, "Team Name: ", size=15, bold=True, color=NAVY)
    r = p1.add_run(); format_run(r, "Ph2AI   ", size=15, bold=True, color=BLUE)
    r = p1.add_run(); format_run(r, " |   Team Size: ", size=13, bold=True, color=NAVY)
    r = p1.add_run(); format_run(r, "1 (Solo Founder · Naimish Kathrani)   ", size=13, bold=True, color=DARK)
    r = p1.add_run(); format_run(r, " |   Stage: ", size=13, bold=True, color=NAVY)
    r = p1.add_run(); format_run(r, "Live Working MVP", size=13, bold=True, color=GREEN)

    # P2: Problem Statement summary
    p2 = tf2.add_paragraph()
    p2.space_after = Pt(8)
    p2.line_spacing = 1.2
    r = p2.add_run(); format_run(r, "Problem Statement: ", size=12, bold=True, color=NAVY)
    r = p2.add_run(); format_run(
        r,
        "Over 90% of Indians cannot access generative AI services due to language barriers, feature-phone hardware constraints, or digital illiteracy. "
        "Ph2AI puts real-time Google Gemini voice assistance and bidirectional live translated phone calls onto standard telephone lines with zero apps, zero smartphones, and zero data required.",
        size=11, bold=False, color=CHARCOAL
    )

    # P3: Live Prototype & Inbound Demo Dial
    p3 = tf2.add_paragraph()
    p3.space_after = Pt(2)
    r = p3.add_run(); format_run(r, "Working Prototype Portal: ", size=12, bold=True, color=NAVY)
    r = p3.add_run(); format_run(r, "https://ph2ai.shreejientserv.in   ", size=12, bold=True, color=BLUE)
    r = p3.add_run(); format_run(r, " |   Live Demo Line: ", size=12, bold=True, color=NAVY)
    r = p3.add_run(); format_run(r, "+91 7948504917 (Option 1: Voice AI | Option 2: Live Translation)", size=12, bold=True, color=GREEN)

    # ==========================================
    # SLIDE 3: PROBLEM STATEMENT
    # ==========================================
    s3 = prs.slides[2]
    box3 = s3.shapes[2]
    box3.left = Inches(0.5); box3.top = Inches(1.8); box3.width = Inches(9.0); box3.height = Inches(3.6)
    tf3 = box3.text_frame
    tf3.word_wrap = True; tf3.clear()

    format_bullet(
        tf3.paragraphs[0],
        "The Digital & Hardware Divide (500M+ Indians Excluded)",
        "Generative AI innovations remain completely locked behind premium smartphones, 4G/5G data plans, and complex app UIs. Over 500 million ordinary phone and feature-phone users across rural and tier-2/3 India are left out of AI advancements."
    )
    format_bullet(
        tf3.add_paragraph(),
        "Language & Literacy Access in Public Services",
        "More than 90% of India's population is non-English speaking, yet government portals, welfare advisories, and citizen helplines remain English-first or heavy text forms. Citizens speaking Gujarati, Hindi, Tamil, Telugu, Marathi, or Punjabi struggle to access critical schemes."
    )
    format_bullet(
        tf3.add_paragraph(),
        "Cross-Language Commercial Friction for 63M+ MSMEs",
        "Inter-state commerce frequently stalls when regional traders (e.g. Gujarati textile sellers) must negotiate with suppliers or buyers speaking unfamiliar languages (e.g. Tamil, French, German). Existing translation apps require both parties to own smartphones, install the same app, and share screens."
    )
    format_bullet(
        tf3.add_paragraph(),
        "Frustrating Legacy Telephony & IVRs",
        "Current enterprise and civic telephone helplines rely on clunky, multi-level DTMF button trees ('Press 1 for... Press 2 for...') with long hold times and zero conversational intelligence or speech translation."
    )

    # ==========================================
    # SLIDE 4: PROPOSED SOLUTION
    # ==========================================
    s4 = prs.slides[3]
    box4 = s4.shapes[2]
    box4.left = Inches(0.5); box4.top = Inches(1.8); box4.width = Inches(9.0); box4.height = Inches(3.6)
    tf4 = box4.text_frame
    tf4.word_wrap = True; tf4.clear()

    format_bullet(
        tf4.paragraphs[0],
        "Option 1 · Multilingual AI Voice Assistant (Live)",
        "Call +91 7948504917 and speak in English, Hindi, or Gujarati. Speech recognition detects language from the first utterance, and Gemini answers naturally with sub-second voice synthesis. Features Spoken Quick-Dial handoff: simply say 'Call my son' or 'Call my wife in Gujarati' to trigger outbound calling without dialing digits."
    )
    format_bullet(
        tf4.add_paragraph(),
        "Option 2 · Live Bidirectional 3-Way Translated Phone Bridge (Live)",
        "Keypad dial any 10-digit number + # and select recipient language (1..4). Ph2AI outbound dials recipient with deterministic screening and DTMF 1 affirmative consent before bridging the call."
    )
    format_bullet(
        tf4.add_paragraph(),
        "Dual-Stream Isolated Audio Bridge (Zero Raw Bleed / Zero Echo)",
        "Neither caller hears the other's raw voice or acoustic clicks—only clean, native AI translation. An intelligent Half-Duplex Floor Lock (active_speaker) preserves natural speech turns without awkward interruptions."
    )
    format_bullet(
        tf4.add_paragraph(),
        "300ms Silence Tail & Rhodes Comfort Music (Lag Elimination)",
        "Injecting 3 zero-PCM frames upon voice pause instantly triggers Gemini Live VAD synthesis, cutting turn latency by 1.5–2s. Soft pentatonic Rhodes chords play during translation intervals, eliminating dead-air confusion."
    )

    # ==========================================
    # SLIDE 5: SOLUTION ARCHITECTURE
    # ==========================================
    s5 = prs.slides[4]
    box5 = s5.shapes[2]
    box5.left = Inches(0.5); box5.top = Inches(1.8); box5.width = Inches(9.0); box5.height = Inches(3.6)
    tf5 = box5.text_frame
    tf5.word_wrap = True; tf5.clear()

    format_bullet(
        tf5.paragraphs[0],
        "1. Telephony Inbound & Outbound Gateway (Exotel Cloud)",
        "ExoPhone (+91 7948504917) connects callers to Cloud Run over full-duplex WebSockets streaming 8 kHz mono linear PCM audio. Manages DTMF signaling and dual-channel compliance recording after consent."
    )
    format_bullet(
        tf5.add_paragraph(),
        "2. Cloud Run Relay & Audio Engine (us-central1)",
        "High-performance FastAPI service hosted on 2 vCPUs, 2 GiB RAM with dedicated always-on CPU (--no-cpu-throttling) for zero scheduling jitter. Real-time linear audio resampling between 8 kHz telephony PCM, 16 kHz Gemini input, and 24 kHz output."
    )
    format_bullet(
        tf5.add_paragraph(),
        "3. Gemini Live Streaming AI Pipeline",
        "Manages two concurrent isolated Gemini Live sessions (Session 1: Leg A -> Leg B; Session 2: Leg B -> Leg A). Server-side floor lock and 300ms silence tail engine deliver rapid turn-taking without starving socket buffers."
    )
    format_bullet(
        tf5.add_paragraph(),
        "4. Persistence, Privacy & Contact Directory",
        "Cloud Firestore stores caller language preferences, onboarding flags, and family contact directory (Son, Wife, Naimish) for instant conversational quick-dial. Zero retention of private voice audio or call transcripts."
    )

    # ==========================================
    # SLIDE 6: GOOGLE AI TOOLS
    # ==========================================
    s6 = prs.slides[5]
    box6 = s6.shapes[2]
    box6.left = Inches(0.5); box6.top = Inches(1.8); box6.width = Inches(9.0); box6.height = Inches(3.6)
    tf6 = box6.text_frame
    tf6.word_wrap = True; tf6.clear()

    format_bullet(
        tf6.paragraphs[0],
        "Google Antigravity (Agentic Development IDE)",
        "Primary intelligent workspace used to architect the dual-stream bridge, automate full-duplex WebSocket tests, coordinate subagents, implement 58 unit tests, and deploy revisions to Google Cloud Run."
    )
    format_bullet(
        tf6.add_paragraph(),
        "Google AI Studio",
        "Used extensively to prototype conversational prompts, calibrate multilingual code-switching guardrails, evaluate Gemini Live parameters, and benchmark speech synthesis latency against simulated telephony line noise."
    )
    format_bullet(
        tf6.add_paragraph(),
        "Google Cloud Run (us-central1 / motabhai-514305)",
        "Serverless containerized environment hosting the production service (ph2ai-mvp-00060-xbv). Upgraded to 2 vCPUs, 2 GiB RAM, concurrency 10, and dedicated CPU allocation (--no-cpu-throttling) for zero scheduling jitter."
    )
    format_bullet(
        tf6.add_paragraph(),
        "Google Cloud CLI (gcloud) & Cloud Secret Manager",
        "Automated container build, zero-downtime revision rollouts, traffic splitting, and secure injection of Google GenAI and Exotel credentials."
    )
    format_bullet(
        tf6.add_paragraph(),
        "Google Cloud Firestore",
        "Serverless NoSQL database managing caller preferences, language selection, and contact registry with sub-10ms document lookups."
    )

    # ==========================================
    # SLIDE 7: GOOGLE AI MODELS
    # ==========================================
    s7 = prs.slides[6]
    box7 = s7.shapes[2]
    box7.left = Inches(0.5); box7.top = Inches(1.8); box7.width = Inches(9.0); box7.height = Inches(3.6)
    tf7 = box7.text_frame
    tf7.word_wrap = True; tf7.clear()

    format_bullet(
        tf7.paragraphs[0],
        "Gemini 3.5 Live Translate Preview (gemini-3.5-live-translate-preview)",
        "Powers the real-time bidirectional translated call bridge with dual streaming sessions. Dynamically detects code-switching across English, Hindi, Gujarati, French, German, Marathi, and Punjabi. Configured with strict anti-hallucination guardrails to remain silent on line noise, singing, or filler syllables."
    )
    format_bullet(
        tf7.add_paragraph(),
        "Gemini 3.8 Flash TTS (gemini-3.8-flash-tts)",
        "Generates highly expressive, natural neural speech for assistant voice replies, IVR guidance, and native recipient greetings. Optimized with in-memory LRU prompt caching for 0ms static telephony playback."
    )
    format_bullet(
        tf7.add_paragraph(),
        "Gemini 2.5 / 1.5 Flash",
        "High-throughput reasoning model for conversational intent classification (e.g. parsing spoken numbers and relationships like 'Call my son') and upcoming two-way SMS query processing."
    )
    format_bullet(
        tf7.add_paragraph(),
        "Chirp 3 HD Speech Foundation",
        "Google Cloud speech-to-text foundation model providing deep acoustic coverage for diverse regional Indian accents and dialects."
    )

    # ==========================================
    # SLIDE 8: ROADMAP & IMPLEMENTATION
    # ==========================================
    s8 = prs.slides[7]
    # Add Title Box to Slide 8
    tbox8 = s8.shapes.add_textbox(Inches(0.45), Inches(1.04), Inches(9.0), Inches(0.74))
    ttf8 = tbox8.text_frame
    ttf8.clear()
    tp8 = ttf8.paragraphs[0]
    r = tp8.add_run(); format_run(r, "Roadmap, Implementation & Market Viability", size=18, bold=True, color=NAVY)
    r = tp8.add_run(); format_run(r, "  Prototype status, implementation milestones, and go-to-market plan.", size=11, bold=False, color=MUTED)

    # Add Body Box to Slide 8
    bbox8 = s8.shapes.add_textbox(Inches(0.45), Inches(1.8), Inches(9.0), Inches(3.6))
    btf8 = bbox8.text_frame
    btf8.word_wrap = True
    btf8.clear()

    format_bullet(
        btf8.paragraphs[0],
        "Current Status (Phase 1 · Live Today)",
        "Production MVP deployed on Google Cloud Run (revision ph2ai-mvp-00060-xbv). Both Option 1 (AI Assistant) and Option 2 (Dual-Stream Translated Call) are actively serving live calls at +91 7948504917. Verified with 58 automated unit tests. Public evaluation portal live at https://ph2ai.shreejientserv.in."
    )
    format_bullet(
        btf8.add_paragraph(),
        "Near-Term Milestone (Phase 2 · Q1 2027)",
        "Independent two-way SMS query answering and automated post-call action item summaries delivered via SMS in recipient's native script."
    )
    format_bullet(
        btf8.add_paragraph(),
        "Expansion Milestone (Phase 3 · Q2 2027)",
        "Flutter Android companion app enabling contact sync, live synchronized on-screen translation transcripts, and zero-data VoIP calling to ordinary phone numbers."
    )
    format_bullet(
        btf8.add_paragraph(),
        "Business Model & Commercial Viability",
        "Sells AI minutes (UPI prepaid packs), MSME regional trade packs, and sponsored civic/NGO helplines. Primary market: 500M+ ordinary phone users, 63M+ Indian MSMEs engaged in inter-state commerce, and international diaspora corridors (UAE, UK, USA)."
    )

    # Save filled presentation
    prs.save(str(PPTX_PATH))
    print(f"Successfully saved filled PPTX to {PPTX_PATH} ({PPTX_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_deck()
