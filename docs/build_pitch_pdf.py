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
            "Assist: dial or SMS Motabhai. Speech detects language from the first sentence; Gemini answers in that language. No Aadhaar/OTP. No eligibility decisions.",
            "Translate (planned): dial Motabhai and enter the other number. A two-way speech translation bridge is being built for ordinary phones.",
            "Not a telecom: UPI/prepaid Assist & Translate minutes, MSME packs, civic pilots. Telco/OEM wholesale is later scale.",
            "Built in Cursor against Gemini APIs and Google Cloud. India phone/SMS bridge for reach. Postgres stores number + preferred language only.",
            "Safety: consent before Translate; no ads; no sale of call content.",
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
            "Google AI Studio: design/test Gemini prompts, language behaviour, Live Translate settings before production wiring.",
            "Gemini API / Live APIs on Google Cloud: production Assist answers and real-time Translate audio.",
            "Google Cloud (Cloud Run/GKE, Cloud SQL, Secret Manager, Logging): Motabhai gateway and scale.",
            "Cursor (Others on the form): primary IDE to build Motabhai code, tests, and deploy scripts.",
            "India phone/SMS bridge: inbound number + outbound dial for Translate (not a Google AI tool).",
            "Google Antigravity / Agent Skills: not required for early MVP; optional later.",
        ],
        size=11,
    )

    # 8 Google AI Models
    pdf.add_page()
    pdf.title_bar("Google AI Models")
    pdf.bullets(
        [
            "Gemini API: Assist brain - short answers, preferred language, safety refusals.",
            "Google speech + Gemini Live: hear caller, language detection, spoken Assist replies.",
            "Translate model under evaluation: Gemini 3.5 Live Translate Preview, two streaming sessions, one per direction. Google documents 70+ languages, including Urdu.",
            "Model status: global endpoint only, not restricted to India or the US. Preview access, latency, language quality, and live-call routing remain unverified; Translate is disabled.",
            "Not for MVP: Gemma, Lyria, Nano Banana, Gemini Omni unless a later feature needs them.",
            "Why Google: multilingual India coverage, Live Translate fit, Buildathon depth-of-Google-AI scoring.",
        ]
    )

    # 9 Business / ask
    pdf.add_page()
    pdf.title_bar("Business model, status, ask")
    pdf.bullets(
        [
            "Sell AI service, not airtime: prepaid Assist/Translate minutes, MSME packs, NGO/civic sponsored lines.",
            "Later: VoIP app; wholesale to telcos/OEMs who may resell inside their plans.",
            "Primary market India; secondary later diaspora corridors (UAE, USA, UK, Canada, Singapore).",
            "Status: Assist is the live demo path. Translate remains disabled pending a shared cross-instance audio relay, global-processing review, and end-to-end tests.",
            "City Buildathon 20-21 Nov: harden multilingual Assist, ship Translate demo, pitch live - not a blank start.",
            "Ask: Ahmedabad shortlist; Google AI/Cloud credits; MSME and civic pilot intros.",
        ],
        size=11,
    )

    pdf.output(OUT)
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    build()
