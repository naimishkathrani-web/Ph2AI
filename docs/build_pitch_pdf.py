"""Build Motabhai_Pitch_Deck.pdf aligned to Hack2Skill Idea Submission Deck structure."""
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT = Path(__file__).resolve().parent
IMG = ROOT / "images"
OUT = ROOT / "Motabhai_Pitch_Deck.pdf"


def ascii_text(text: str) -> str:
    repl = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        "\u2192": "->",
        "\u2194": "<->",
    }
    for a, b in repl.items():
        text = text.replace(a, b)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class Deck(FPDF):
    def footer(self):
        self.set_y(-10)
        self.set_font("Helvetica", size=8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 6, f"{self.page_no()}  |  Motabhai Idea Submission  |  Startup Buildathon India 2026", align="C")

    def title_bar(self, text: str):
        self.set_fill_color(20, 40, 80)
        self.rect(0, 0, self.w, 18, style="F")
        self.set_xy(12, 5)
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(255, 255, 255)
        self.cell(self.w - 24, 8, ascii_text(text))
        self.set_xy(12, 24)

    def bullets(self, items, size=12):
        self.set_font("Helvetica", size=size)
        self.set_text_color(30, 30, 30)
        for item in items:
            self.set_x(12)
            self.multi_cell(self.w - 24, 6, ascii_text(f"-  {item}"))
            self.ln(2)


def build():
    pdf = Deck(orientation="L", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.set_margins(12, 12, 12)

    # 1 Cover / team
    pdf.add_page()
    pdf.title_bar("Motabhai | Idea Submission Deck")
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(20, 40, 80)
    for line in (
        "Team Name: Motabhai",
        "Team Size: 1 (Solo founder)",
        "Stage: Early MVP | Track: Open Innovation",
    ):
        pdf.set_x(12)
        pdf.multi_cell(pdf.w - 24, 8, line)
    pdf.ln(4)
    pdf.set_x(12)
    pdf.set_font("Helvetica", size=12)
    pdf.set_text_color(30, 30, 30)
    pdf.multi_cell(
        pdf.w - 24,
        6,
        ascii_text(
            "Problem Statement: Language blocks access to schemes and cross-language business calls "
            "for feature-phone and mid-range users in India. Motabhai puts Google Gemini Assist and "
            "Gemini Live Translate on a normal phone call and SMS with no app. Callers keep their SIM; "
            "Motabhai sells AI minutes, not airtime."
        ),
    )

    # 2 Problem
    pdf.add_page()
    pdf.title_bar("Problem Statement")
    pdf.bullets(
        [
            "More than 90% of Indians are non-English speakers; many government sites and helplines stay English-first.",
            "Schemes miss Tamil, Telugu, Bengali, Gujarati, Marathi, Kannada, Malayalam, Punjabi, Odia speakers when typing is hard.",
            "MSME growth stalls when a Gujarati seller must talk to a Tamil supplier or a French/German/Chinese buyer.",
            "Call translate exists on premium phones and some foreign networks - not on a typical feature phone.",
            "Chatbots/IVRs assume apps, English, or keypads. Motabhai is phone-first Assist + Translate.",
        ]
    )

    # 3 Solution
    pdf.add_page()
    pdf.title_bar("Proposed Solution")
    pdf.bullets(
        [
            "Assist (Option 1): dial Motabhai. Speech detects language from the first sentence; Gemini answers in that language. No Aadhaar/OTP. No eligibility decisions.",
            "Translate (Option 2): dial Motabhai and enter recipient number (or speak 'Call my son'). A real-time bidirectional Dual-Stream Isolated Audio Bridge with Rhodes comfort music connects both callers seamlessly.",
            "Not a telecom: UPI/prepaid Assist & Translate minutes, MSME packs, civic pilots. Telco/OEM wholesale is later scale.",
            "Built against Gemini Live APIs and Google Cloud Run. India Exotel phone bridge for 100% reach without apps. Firestore stores profile and contacts.",
            "Safety: deterministic screening and DTMF 1 consent before bridging calls; no ads; zero retention of call content.",
        ],
        size=11,
    )

    # 4 Architecture image
    pdf.add_page()
    pdf.title_bar("Solution Architecture")
    pdf.image(str(IMG / "motabhai-architecture.jpg"), x=14, y=26, w=270)

    # 5 Call flow image
    pdf.add_page()
    pdf.title_bar("Call Flow")
    pdf.image(str(IMG / "motabhai-call-flow.jpg"), x=14, y=26, w=270)

    # 6 Scenarios image
    pdf.add_page()
    pdf.title_bar("Scenarios (5)")
    pdf.image(str(IMG / "motabhai-scenarios.jpg"), x=10, y=24, w=277)

    # 7 Google AI Tools
    pdf.add_page()
    pdf.title_bar("Google AI Tools")
    pdf.bullets(
        [
            "Google AI Studio: design and test Gemini prompts, multilingual code-switching, and Live Translate settings.",
            "Gemini API / Live APIs on Google Cloud: production Assist answers and real-time bidirectional Translate audio.",
            "Google Cloud Run (us-central1): dedicated 2 vCPU, 2 GiB RAM, always-on CPU (--no-cpu-throttling) for zero scheduling jitter.",
            "Google Antigravity & Google Cloud CLI: orchestrate development, run automated verification suites, and deploy to Cloud Run.",
            "India phone bridge (Exotel): inbound ExoPhone (+91 7948504917) + outbound automated screening for 100% reach.",
            "Cloud Firestore: caller preferences, family contacts registry (Son, Wife), and session persistence.",
        ],
        size=11,
    )

    # 8 Google AI Models
    pdf.add_page()
    pdf.title_bar("Google AI Models")
    pdf.bullets(
        [
            "Gemini API / Gemini 3.8 Flash TTS: Assist brain - short answers, language detection, natural voice replies, 0ms IVR cache.",
            "Gemini 3.5 Live Translate Preview: two isolated streaming sessions (one per direction) with 300ms silence tail low-latency engine.",
            "Multilingual coverage: English, Hindi, Gujarati, French, German, Marathi, Punjabi with dynamic code-switching.",
            "Acoustic isolation: eliminates raw audio pass-through, clicks, and phase pops; turn-taking Rhodes comfort music during pauses.",
            "Strict anti-hallucination guardrails: remains silent on line noise, singing, or filler syllables; translates only clear speech.",
            "Why Google: state-of-the-art multilingual speech foundation, Gemini Live latency, and Buildathon depth-of-Google-AI integration.",
        ]
    )

    # 9 Business / ask
    pdf.add_page()
    pdf.title_bar("Business model, status, ask")
    pdf.bullets(
        [
            "Sell AI service, not airtime: prepaid Assist/Translate minutes, MSME business packs, NGO/civic sponsored lines.",
            "Later: smartphone companion app (Flutter), two-way SMS summaries, wholesale to telcos/OEMs.",
            "Primary market India (MSME, regional trade, families); secondary diaspora corridors (UAE, UK, USA, Canada).",
            "Status: Both Option 1 (Voice Assist) and Option 2 (Live Translated Bridge) are live and deployed on Cloud Run (+91 7948504917).",
            "City Buildathon 20-21 Nov: live working demonstration, SDLC traceability, and prototype portal ready for judges.",
            "Ask: Ahmedabad shortlist; Google AI & Cloud credits; MSME and civic pilot partnerships.",
        ],
        size=11,
    )

    pdf.output(OUT)
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    build()
