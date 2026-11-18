"""Build Motabhai Idea Submission deck matching Hack2Skill template structure."""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
IMG = ROOT / "images"
OUT_PPTX = ROOT / "Motabhai_Idea_Submission_Deck.pptx"
OUT_PDF = ROOT / "Motabhai_Pitch_Deck.pdf"


def set_run(run, size=16, bold=False, color=(30, 30, 30)):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color)
    run.font.name = "Calibri"


def add_title(slide, text, top=0.35, size=28):
    box = slide.shapes.add_textbox(Inches(0.5), Inches(top), Inches(12.3), Inches(0.7))
    tf = box.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    set_run(run, size=size, bold=True, color=(20, 40, 80))
    return box


def add_body(slide, text, left=0.5, top=1.2, width=12.3, height=5.5, size=16):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.clear()
    first = True
    for line in text.split("\n"):
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        run = p.add_run()
        run.text = line
        set_run(run, size=size, bold=False, color=(35, 35, 35))
        p.space_after = Pt(6)
    return box


def add_bullets(slide, items, left=0.5, top=1.2, width=12.3, height=5.5, size=15):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.clear()
    first = True
    for item in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        run = p.add_run()
        run.text = item
        set_run(run, size=size)
        p.level = 0
        p.space_after = Pt(8)
    return box


def blank_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # Slide 1 - cover / team card (template page 2)
    s = blank_slide(prs)
    shape = s.shapes.add_shape(
        MSO_AUTO_SHAPE_TYPE.RECTANGLE, Inches(0), Inches(0), prs.slide_width, Inches(1.2)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(20, 40, 80)
    shape.line.fill.background()
    title = s.shapes.add_textbox(Inches(0.5), Inches(0.35), Inches(12), Inches(0.6))
    tr = title.text_frame.paragraphs[0].add_run()
    tr.text = "Motabhai  |  Idea Submission Deck"
    set_run(tr, size=26, bold=True, color=(255, 255, 255))
    add_body(
        s,
        "Team Name: Motabhai\n"
        "Team Size: 1 (Solo founder)\n"
        "Stage: Early MVP\n"
        "Track: Open Innovation\n"
        "Problem Statement: Language blocks access to schemes and cross-language business calls for "
        "feature-phone and mid-range users in India. Motabhai combines Google Gemini Assist with a "
        "planned translated-call service for ordinary phones.",
        top=1.6,
        size=18,
    )

    # Slide 2 - Problem
    s = blank_slide(prs)
    add_title(s, "Problem Statement")
    add_bullets(
        s,
        [
            "More than 90% of Indians are non-English speakers, yet many government websites and helplines stay English-first.",
            "Schemes and forms miss people who speak Tamil, Telugu, Bengali, Gujarati, Marathi, Kannada, Malayalam, Punjabi, Odia and more—especially when typing is hard.",
            "Small businesses lose growth when a Gujarati seller must talk to a Tamil supplier, or to a French, German or Chinese buyer.",
            "Live call translation exists on some premium phones and a few overseas networks—not on a typical feature phone.",
            "Chatbots and IVRs assume apps, English, or keypad menus. Motabhai is the phone-first layer for both Assist and Translate.",
        ],
    )

    # Slide 3 - Proposed Solution
    s = blank_slide(prs)
    add_title(s, "Proposed Solution")
    add_bullets(
        s,
        [
            "Assist: dial or SMS Motabhai. Google speech detects language from the first sentence; Gemini answers in that language. No Aadhaar/OTP. No eligibility decisions.",
            "Translate (planned): dial Motabhai and enter the other number. A two-way speech translation bridge is being built for ordinary phones.",
            "Not a telecom: callers keep their SIM. We sell AI minutes (UPI/prepaid, MSME packs, civic pilots). Telco/OEM wholesale is later scale.",
            "Built with Cursor + Google Gemini APIs. Phone bridge for India voice/SMS. Preference stored in Postgres (number + language only).",
            "Safety: consent before Translate; no ads; no sale of call content.",
        ],
        top=1.15,
        size=14,
    )

    # Slide 4 - Architecture image
    s = blank_slide(prs)
    add_title(s, "Solution Architecture")
    s.shapes.add_picture(
        str(IMG / "motabhai-architecture.jpg"),
        Inches(0.6),
        Inches(1.15),
        width=Inches(12.1),
    )

    # Slide 5 - Call flow image
    s = blank_slide(prs)
    add_title(s, "Call Flow")
    s.shapes.add_picture(
        str(IMG / "motabhai-call-flow.jpg"),
        Inches(0.6),
        Inches(1.15),
        width=Inches(12.1),
    )

    # Slide 6 - Scenarios
    s = blank_slide(prs)
    add_title(s, "Scenarios (5)")
    s.shapes.add_picture(
        str(IMG / "motabhai-scenarios.jpg"),
        Inches(0.45),
        Inches(1.1),
        width=Inches(12.4),
    )

    # Slide 7 - Google AI Tools (template page 6)
    s = blank_slide(prs)
    add_title(s, "Google AI Tools")
    add_bullets(
        s,
        [
            "Google AI Studio: design and test Gemini prompts, language behaviour, and Live Translate session settings before wiring production.",
            "Gemini API / Live APIs from Google Cloud: production Assist answers and real-time Translate audio.",
            "Google Cloud (Cloud Run or GKE, Cloud SQL, Secret Manager, Logging): host Motabhai gateway and scale sessions.",
            "Cursor: primary IDE to build Motabhai (code, tests, deploy scripts). Listed under Others on the Hack2Skill form.",
            "India phone/SMS bridge: inbound Motabhai number + outbound dial for Translate (implementation detail; not a Google AI tool).",
            "Google Antigravity / Agent Skills: not required for the early MVP; revisit if the City Buildathon workflow benefits.",
        ],
        size=14,
    )

    # Slide 8 - Google AI Models
    s = blank_slide(prs)
    add_title(s, "Google AI Models")
    add_bullets(
        s,
        [
            "Gemini API: Assist brain—short answers, preferred language, safety refusals (no Aadhaar/OTP/eligibility claims).",
            "Google speech + Gemini Live: hear the caller, language detection, natural spoken replies on Assist.",
            "Translate model under evaluation: Gemini 3.5 Live Translate Preview, two streaming sessions, one per direction. Google documents 70+ languages, including Urdu.",
            "Model status: global endpoint only; audio processing is not restricted to India or the US. Preview access, latency, language quality, and live-call routing remain unverified; Translate is disabled.",
            "Not using for MVP: Gemma, Lyria, Nano Banana, Gemini Omni—unless a later feature clearly needs them.",
            "Why Google: multilingual India coverage, Live Translate product fit, Buildathon scoring on depth of Google AI use.",
        ],
        size=15,
    )

    # Slide 9 - GTM + ask
    s = blank_slide(prs)
    add_title(s, "Business model, status, ask")
    add_bullets(
        s,
        [
            "Sell AI service, not airtime: prepaid Assist/Translate minutes, MSME packs, NGO/civic sponsored lines.",
            "Later: VoIP app; wholesale to telcos/OEMs who may resell inside their plans.",
            "Primary market: India. Secondary later: diaspora corridors (UAE, USA, UK, Canada, Singapore).",
            "Status: Assist is the live demo path. Translate remains disabled pending a shared cross-instance audio relay, global-processing review, and end-to-end tests.",
            "Ask: Ahmedabad shortlist; Google AI/Cloud credits; MSME and civic pilot introductions.",
        ],
        size=15,
    )

    prs.save(OUT_PPTX)
    print("wrote", OUT_PPTX)


if __name__ == "__main__":
    build()
