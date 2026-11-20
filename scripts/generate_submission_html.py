"""
Generate updated website/submission.html featuring all 15 slides of the Final Prototype Submission Deck.
"""

SLIDES_DATA = [
    {
        "num": 1,
        "title": "Team & Overview",
        "badge": "Slide 1 of 15 • Official Title & Problem Statement",
        "points": [
            ("Team Identity", "Ph2AI — Built by Naimish Kathrani (Solo Founder) for Google DeepMind & Google Cloud Startup Buildathon India 2026."),
            ("Problem Statement", "1 Billion+ feature phone users globally (350M+ in India) are locked out of AI due to lack of internet or smartphones. Vernacular dialect barriers impede trade and rural commerce."),
            ("Proposed Solution", "Ph2AI turns ordinary 2G/GSM feature phones into voice-first Google AI terminals and live-translated telephone bridges over standard voice calls."),
            ("Live Testing", "Operational now: Dial +91 7948504917 from any phone worldwide.")
        ]
    },
    {
        "num": 2,
        "title": "Brief About the Idea",
        "badge": "Slide 2 of 15 • Core Concept & Dual Pillars",
        "points": [
            ("The Vision", "Bringing Google Gemini Live intelligence to universal cellular voice (PSTN/GSM), requiring zero apps, internet, downloads, or logins."),
            ("Pillar 1: AI Phone Assistant", "Bidirectional spoken intelligence in English, Hindi, and Gujarati with <800ms latency for weather, farming, government schemes, and general queries."),
            ("Pillar 2: Live Translated Bridge", "Dual-leg isolated phone bridge connecting callers of different native languages. Translates speech live with zero raw-voice bleed."),
            ("Hardware Requirement", "Zero. Works flawlessly on a ₹800 basic phone, smartphone, or landline.")
        ]
    },
    {
        "num": 3,
        "title": "Opportunities, Differentiation & USP",
        "badge": "Slide 3 of 15 • Market Analysis & Competitive Advantage",
        "points": [
            ("Massive Market", "350M+ feature phones in India, 1B+ in Emerging Markets; 63M+ Indian MSMEs conduct business primarily over voice calls."),
            ("How It Differs", "Existing GenAI requires touchscreens and high-speed data; traditional IVRs are rigid trees. Ph2AI is 100% voice-first and dual-leg isolated."),
            ("How It Solves the Problem", "Carrier WebSocket streaming to Gemini Live on Google Cloud Run with sub-second turnaround and acoustic floor locking."),
            ("Unique Value Proposition", "Zero Internet / Zero App / Carrier-grade voice bridge powered by Google DeepMind Gemini Live at < ₹1.50 per call.")
        ]
    },
    {
        "num": 4,
        "title": "List of Features Offered",
        "badge": "Slide 4 of 15 • Complete Functional Capabilities",
        "points": [
            ("Zero-Internet Telephony Assistant", "Continuous voice conversation with Gemini Live over standard 2G carrier calls in under 800ms."),
            ("Dual-Leg Live Translation Bridge", "Places an outbound call to any recipient and translates speech live between two native tongues with zero audio bleed."),
            ("Dynamic Code-Switching", "Automatic language detection across colloquial English, Hindi, Gujarati, French, German, and Marathi."),
            ("Voice & Keypad Multimodal Input", "Callers speak recipient details naturally or enter digits on their telephone keypad without forced menus."),
            ("Telecom Regulatory Consent", "Deterministic IVR consent and dual-channel Exotel recording initiation."),
            ("Offline SMS Query Gateway", "Asynchronous cellular fallback for weather and mandi price summaries when voice channels are congested.")
        ]
    },
    {
        "num": 5,
        "title": "Process Flow & Use-Case Diagram",
        "badge": "Slide 5 of 15 • End-to-End Operational Lifecycle",
        "points": [
            ("Inbound Carrier Connection", "Caller dials +91 7948504917; Exotel SIP trunk opens secure bidirectional 8kHz PCM WebSocket to Google Cloud Run."),
            ("Mode 1: Phone Assistant", "Audio resampled to 16kHz -> Gemini Live bidirectional session -> synthesized speech streamed back in real-time."),
            ("Mode 2: Live Translated Call", "Caller specifies recipient; Cloud Run triggers Exotel REST Dial API -> caller hears dial-tone and ringback."),
            ("Recipient Consent & Audio Isolation", "Recipient answers, hears greeting, and consents (say or press 1). Recording starts and dual-leg audio bridge activates.")
        ]
    },
    {
        "num": 6,
        "title": "Wireframes & Telephony Mocks",
        "badge": "Slide 6 of 15 • Multimodal User Experience",
        "points": [
            ("Feature Phone Interaction", "Zero screen dependency. Auditory earcons (dial tone, ringback, 880Hz connection chime) guide the user naturally."),
            ("Exotel Voicebot Applet", "Passthru applet with bidirectional audio streaming at 8000 Hz, 16-bit linear PCM mono."),
            ("Web Companion Portal", "ph2ai.shreejientserv.in provides live telemetry, architecture explorer, and judge verification tools."),
            ("Responsive Feedback", "Natural barge-in allows users to interrupt the AI at any time during playback.")
        ]
    },
    {
        "num": 7,
        "title": "Architecture Diagram of the Solution",
        "badge": "Slide 7 of 15 • Cloud Infrastructure & Relay Engine",
        "points": [
            ("Carrier Telecom Ingress", "Exotel Cloud Telephony infrastructure in Mumbai connects PSTN/GSM mobile callers via TLS WebSockets."),
            ("Cloud Run Relay Engine", "Google Cloud Run service (2 vCPU, 2 GiB RAM, dedicated CPU allocation) in us-central1 manages audio state with zero jitter."),
            ("Google DeepMind Gemini Live", "gemini-3.5-live-translate-preview and gemini-3.5-flash provide real-time translation and reasoning."),
            ("Persistence & Diagnostics", "Google Cloud Firestore stores caller consent, language preferences, and end-to-end diagnostic telemetry.")
        ]
    },
    {
        "num": 8,
        "title": "Technologies Used in the Solution",
        "badge": "Slide 8 of 15 • Enterprise Google & Telecom Stack",
        "points": [
            ("Foundation AI", "Google DeepMind Gemini Live (gemini-3.5-live-translate-preview), Gemini 3.5 Flash, Google GenAI Python SDK."),
            ("Cloud Infrastructure", "Google Cloud Run (dedicated CPU), Google Cloud Firestore, Artifact Registry, Cloud Build."),
            ("Telecom Trunks", "Exotel Carrier Cloud Telephony, Indian PSTN/GSM trunks, Bidirectional PCM WebSocket stream protocol."),
            ("Application Stack", "Python 3.11, FastAPI, AsyncIO, WebSockets, WebRTC VAD Mode 2, Audioop Resampling Engine.")
        ]
    },
    {
        "num": 9,
        "title": "Estimated Implementation Cost",
        "badge": "Slide 9 of 15 • Unit Economics & Scalability",
        "points": [
            ("Cloud Run Compute", "Dedicated CPU allocation: ~$0.000048 per call minute (₹0.12 per 3-min call). Scales to zero when idle."),
            ("Firestore Database", "Free tier covers 50K daily reads; <$0.06 per 100K lookups (₹0.01 per call)."),
            ("Gemini Live Audio API", "Voice tokens with VAD silence gating stream only active speech (₹0.60 per 3-min call)."),
            ("Carrier Telephony Trunks", "Domestic Indian calling ~₹0.35/min (₹1.05 per 3-min call). Total unit cost: ₹1.78 (~$0.021) per call.")
        ]
    },
    {
        "num": 10,
        "title": "Snapshots of the Prototype",
        "badge": "Slide 10 of 15 • Production Verification & Live Assets",
        "points": [
            ("Live Telephony Ingress", "+91 7948504917 — Operational 24/7 on Indian cellular networks. Dial anytime to test with Gemini Live."),
            ("Deployed Cloud Run Service", "ph2ai-mvp-00065-vn7 (motabhai-514305, us-central1) serving 100% traffic with 200 OK health checks."),
            ("Public Portal", "https://ph2ai.shreejientserv.in — Live dashboard with SSL certificate, 3-minute video showcase, and deck viewer."),
            ("Verified Telephony Traces", "Real production call logs demonstrating audio bridging between English, Hindi, Gujarati, and French.")
        ]
    },
    {
        "num": 11,
        "title": "Prototype Performance & Benchmarking",
        "badge": "Slide 11 of 15 • Quantitative Telemetry",
        "points": [
            ("Voice Turnaround Latency", "650 ms – 820 ms end-to-end response time over live cellular telephony."),
            ("Audio Fidelity", "16 kHz wideband internal streaming, downsampled to 8 kHz G.711 telephony standard."),
            ("Dialect Accuracy", ">95% accuracy on accented colloquial Indian English, Hindi, Gujarati, and French."),
            ("Automated Test Suite", "60 / 60 passed (100% test coverage) across telephony protocol, VAD, and bridge state machine.")
        ]
    },
    {
        "num": 12,
        "title": "Roadmap & Future Development",
        "badge": "Slide 12 of 15 • Phased Commercial Expansion",
        "points": [
            ("Phase 1: Operational MVP (Now)", "Inbound AI phone assistant + outbound dual-leg live translation bridge on Google Cloud Run."),
            ("Phase 2: Offline SMS Engine (Q2 2026)", "Two-way SMS intelligence for rural farmers in low-signal areas."),
            ("Phase 3: Multi-Party Conference (Q3 2026)", "Simultaneous multilingual conference calls for cooperative agricultural auctions & mandis."),
            ("Phase 4: Smartphone Companion App (Q4 2026)", "Synchronized call history, text transcripts, and CRM order integration for rural traders.")
        ]
    },
    {
        "num": 13,
        "title": "Demo Video & Telephony Verification",
        "badge": "Slide 13 of 15 • Official Video Walkthrough",
        "points": [
            ("3-Minute Demo Video", "Self-contained video demonstration covering problem, architecture, live assistant call, and translated bridge."),
            ("Google Drive & YouTube Links", "Hosted on Google Drive and YouTube for high-definition judge review."),
            ("Live Telephone Access", "Dial +91 7948504917 directly to experience real-time Gemini Live telephony intelligence."),
            ("Web Portal Verification", "Interactive web dashboard at https://ph2ai.shreejientserv.in.")
        ]
    },
    {
        "num": 14,
        "title": "Market Impact & Societal Value",
        "badge": "Slide 14 of 15 • Demographic & Commercial Impact",
        "points": [
            ("Bridging the AI Divide", "Extends Google AI to 1 Billion underserved feature phone users who lack smartphones or internet."),
            ("Empowering 63M+ MSMEs", "Enables rural artisans and small traders to negotiate and conduct business across state and language borders."),
            ("Zero Literacy Barrier", "Natural voice interaction requires zero reading, typing, or smartphone literacy."),
            ("Next Billion Users", "Establishes an unprecedented Google distribution channel across Emerging Markets.")
        ]
    },
    {
        "num": 15,
        "title": "Thank You & Closing",
        "badge": "Slide 15 of 15 • Final Submission",
        "points": [
            ("Project Name", "Ph2AI — Phone to AI: Voice Intelligence for the Next Billion Users."),
            ("Builder Identity", "Built by Naimish Kathrani (Solo Founder) for Google DeepMind & Google Cloud Startup Buildathon India 2026."),
            ("Live Testing Line", "+91 7948504917 (Available 24/7)."),
            ("Online Portal", "https://ph2ai.shreejientserv.in.")
        ]
    }
]

def generate_html():
    jump_links = "\n".join([f'    <a href="#slide-{s["num"]}" class="jump-pill">{s["num"]}. {s["title"]}</a>' for s in SLIDES_DATA])
    
    slides_html = ""
    for s in SLIDES_DATA:
        points_cards = ""
        colors = ["var(--google-blue)", "var(--google-green)", "var(--google-red)", "var(--google-yellow)"]
        for idx, (p_title, p_desc) in enumerate(s["points"]):
            col = colors[idx % len(colors)]
            points_cards += f'''
        <div class="slide-point-card" style="border-left: 3px solid {col};">
          <h4><i class="fas fa-check-circle" style="color: {col};"></i> {p_title}</h4>
          <p>{p_desc}</p>
        </div>'''
        
        slides_html += f'''
    <!-- ================= SLIDE {s["num"]} ================= -->
    <div class="slide-section" id="slide-{s["num"]}">
      <div class="slide-badge">{s["badge"]}</div>
      <h2 class="slide-title">{s["num"]}. {s["title"]}</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_{s["num"]}.png" alt="Slide {s["num"]}: {s["title"]}" loading="lazy">
      </div>

      <div class="slide-content-grid">{points_cards}
      </div>
    </div>
'''

    full_html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Ph2AI — Final Prototype Submission Deck | Google Startup Buildathon India 2026</title>
  <meta name="description" content="Official 15-Slide Final Prototype Submission Deck for Google DeepMind & Google Cloud Startup Buildathon India 2026 by Naimish Kathrani.">
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='%231a73e8'/><path d='M30 40 L50 20 L70 40 L60 40 L60 70 L40 70 L40 40 Z' fill='white'/></svg>">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Google+Sans:wght@400;500;700;800&family=Roboto:wght@300;400;500;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <style>
    :root {{
      --google-blue: #1a73e8;
      --google-blue-light: #e8f0fe;
      --google-red: #ea4335;
      --google-red-light: #fce8e6;
      --google-yellow: #f9ab00;
      --google-yellow-light: #fef7e0;
      --google-green: #34a853;
      --google-green-light: #e6f4ea;
      --text: #202124;
      --text-secondary: #5f6368;
      --text-muted: #80868b;
      --border: #dadce0;
      --border-light: #e8eaed;
      --bg: #ffffff;
      --bg-surface: #f8f9fa;
      --bg-card: #ffffff;
      --radius-sm: 8px;
      --radius-md: 12px;
      --radius-lg: 18px;
      --radius-full: 9999px;
      --shadow-sm: 0 1px 3px rgba(60,64,67,0.12), 0 1px 2px rgba(60,64,67,0.08);
      --shadow-md: 0 4px 8px rgba(60,64,67,0.15), 0 1px 3px rgba(60,64,67,0.10);
      --font-main: 'Google Sans', 'Roboto', -apple-system, BlinkMacSystemFont, sans-serif;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg-surface);
      color: var(--text);
      font-family: var(--font-main);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}
    .buildathon-ribbon {{
      background: linear-gradient(90deg, #1a73e8 0%, #4285f4 40%, #34a853 75%, #fbbc04 90%, #ea4335 100%);
      color: #ffffff;
      padding: 8px 16px;
      font-size: 0.82rem;
      font-weight: 600;
      letter-spacing: 0.3px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      text-align: center;
    }}
    .buildathon-ribbon a {{
      color: #ffffff;
      text-decoration: underline;
      font-weight: 700;
      margin-left: 6px;
    }}
    header {{
      position: sticky;
      top: 0;
      z-index: 100;
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      box-shadow: 0 2px 4px rgba(0,0,0,0.03);
    }}
    .nav-container {{
      max-width: 1240px;
      margin: 0 auto;
      padding: 12px 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .logo-area {{
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none;
      color: var(--text);
    }}
    .logo-icon {{
      width: 40px;
      height: 40px;
      border-radius: 10px;
      background: linear-gradient(135deg, var(--google-blue), #174ea6);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #ffffff;
      font-size: 1.25rem;
      box-shadow: 0 2px 6px rgba(26,115,232,0.3);
    }}
    .logo-text {{
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: -0.5px;
      color: var(--text);
    }}
    .logo-badge {{
      font-size: 0.7rem;
      font-weight: 700;
      background: var(--google-blue-light);
      color: var(--google-blue);
      padding: 3px 8px;
      border-radius: var(--radius-full);
      text-transform: uppercase;
    }}
    .nav-links {{
      display: flex;
      align-items: center;
      gap: 20px;
      list-style: none;
    }}
    .nav-links a {{
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 0.92rem;
      font-weight: 500;
      display: flex;
      align-items: center;
      gap: 6px;
      transition: color 0.2s ease;
    }}
    .nav-links a:hover {{ color: var(--google-blue); }}
    .container {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 0 24px;
    }}
    .badge-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 14px;
      border-radius: var(--radius-full);
      font-size: 0.8rem;
      font-weight: 700;
      letter-spacing: 0.5px;
      text-transform: uppercase;
      margin-bottom: 12px;
    }}
    .badge-blue {{ background: var(--google-blue-light); color: var(--google-blue); border: 1px solid rgba(26,115,232,0.2); }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 12px 24px;
      border-radius: var(--radius-full);
      font-size: 0.95rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      transition: all 0.2s ease;
      border: 1px solid transparent;
    }}
    .btn-primary {{
      background: var(--google-blue);
      color: #ffffff;
      box-shadow: 0 2px 4px rgba(26,115,232,0.3);
    }}
    .btn-primary:hover {{
      background: #1765cc;
      box-shadow: 0 4px 8px rgba(26,115,232,0.4);
    }}
    .btn-outline {{
      background: transparent;
      color: var(--text);
      border-color: var(--border);
    }}
    .btn-outline:hover {{
      background: var(--bg-surface);
      border-color: var(--text-muted);
    }}
    .btn-success {{
      background: var(--google-green);
      color: #ffffff;
      box-shadow: 0 2px 4px rgba(52,168,83,0.3);
    }}
    .btn-success:hover {{
      background: #2d9247;
      box-shadow: 0 4px 8px rgba(52,168,83,0.4);
    }}
    .jump-bar {{
      position: sticky;
      top: 65px;
      z-index: 90;
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 10px 24px;
      display: flex;
      gap: 8px;
      overflow-x: auto;
      align-items: center;
      box-shadow: 0 2px 4px rgba(0,0,0,0.03);
    }}
    .jump-pill {{
      padding: 6px 14px;
      border-radius: var(--radius-full);
      background: var(--bg-surface);
      color: var(--text-secondary);
      text-decoration: none;
      font-size: 0.82rem;
      font-weight: 600;
      white-space: nowrap;
      border: 1px solid var(--border-light);
      transition: all 0.2s ease;
    }}
    .jump-pill:hover {{
      background: var(--google-blue-light);
      color: var(--google-blue);
      border-color: rgba(26,115,232,0.3);
    }}
    .slide-section {{
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 32px;
      margin-bottom: 40px;
      box-shadow: var(--shadow-sm);
      scroll-margin-top: 130px;
    }}
    .slide-badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--google-blue-light);
      color: var(--google-blue);
      font-weight: 700;
      font-size: 0.8rem;
      padding: 4px 12px;
      border-radius: var(--radius-full);
      margin-bottom: 12px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }}
    .slide-title {{
      font-size: 1.8rem;
      font-weight: 800;
      color: var(--text);
      margin-bottom: 18px;
      letter-spacing: -0.5px;
    }}
    .slide-img-container {{
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      overflow: hidden;
      box-shadow: var(--shadow-md);
      margin-bottom: 24px;
      background: #000000;
    }}
    .slide-img-container img {{
      width: 100%;
      height: auto;
      display: block;
    }}
    .slide-content-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 16px;
    }}
    .slide-point-card {{
      background: var(--bg-surface);
      border: 1px solid var(--border-light);
      border-radius: var(--radius-md);
      padding: 16px;
    }}
    .slide-point-card h4 {{
      font-size: 0.98rem;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 6px;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .slide-point-card p {{
      font-size: 0.88rem;
      color: var(--text-secondary);
      line-height: 1.55;
    }}
    footer {{
      background: #ffffff;
      border-top: 1px solid var(--border);
      padding: 36px 24px;
      color: var(--text-secondary);
      font-size: 0.9rem;
      text-align: center;
    }}
    @media (max-width: 900px) {{
      .nav-links {{ display: none; }}
      .slide-title {{ font-size: 1.4rem; }}
      .slide-section {{ padding: 20px; }}
    }}
  </style>
</head>
<body>

  <!-- Top Ribbon -->
  <div class="buildathon-ribbon">
    <span><i class="fab fa-google"></i> Google DeepMind &times; Google Cloud Startup Buildathon India 2026</span>
    <span>&bull;</span>
    <span>Official Final Prototype Submission Deck (15 Slides)</span>
    <span>&bull;</span>
    <a href="index.html">&larr; Back to Live Website & Demos</a>
  </div>

  <!-- Header -->
  <header>
    <div class="nav-container">
      <a href="index.html" class="logo-area">
        <div class="logo-icon"><i class="fas fa-phone-alt"></i></div>
        <div>
          <div class="logo-text">Ph2AI</div>
        </div>
        <span class="logo-badge">Final Submission Deck</span>
      </a>
      <ul class="nav-links">
        <li><a href="index.html"><i class="fas fa-home"></i> Home</a></li>
        <li><a href="index.html#demo-video"><i class="fas fa-play-circle"></i> Project Demo Video</a></li>
        <li><a href="pitch-deck.pdf" target="_blank"><i class="fas fa-file-pdf" style="color: #ea4335;"></i> Download PDF</a></li>
        <li><a href="pitch-deck.pptx"><i class="fas fa-file-powerpoint" style="color: #ea4335;"></i> Download PPTX</a></li>
      </ul>
      <a href="tel:+917948504917" class="btn btn-primary" style="padding: 8px 16px; font-size: 0.88rem;">
        <i class="fas fa-phone-volume"></i> +91 7948504917
      </a>
    </div>
  </header>

  <!-- Sticky Jump Bar -->
  <div class="jump-bar">
    <span style="font-size: 0.82rem; font-weight: 700; color: var(--text-muted); margin-right: 6px;">JUMP TO:</span>
{jump_links}
  </div>

  <!-- Deck Hero -->
  <section class="container" style="padding-top: 32px; padding-bottom: 20px;">
    <div style="text-align: center; max-width: 860px; margin: 0 auto 30px;">
      <div class="badge-pill badge-blue">
        <i class="fas fa-presentation"></i> Official Submission Format &bull; 15 Slides Complete Deck
      </div>
      <h1 style="font-size: 2.5rem; font-weight: 800; letter-spacing: -0.5px; margin-bottom: 12px; color: var(--text);">
        Startup Buildathon &mdash; Final Prototype Submission Deck
      </h1>
      <p style="font-size: 1.05rem; color: var(--text-secondary); line-height: 1.6;">
        Below is the full presentation deck submitted for the Google DeepMind &times; Google Cloud Startup Buildathon India 2026. Every slide has been populated in exact conformity with the competition template and rendered in full high resolution.
      </p>

      <div style="display: flex; justify-content: center; gap: 14px; margin-top: 24px; flex-wrap: wrap;">
        <a href="pitch-deck.pdf" target="_blank" class="btn btn-primary">
          <i class="fas fa-download"></i> Download Submission Deck (PDF)
        </a>
        <a href="pitch-deck.pptx" class="btn btn-outline">
          <i class="fas fa-file-powerpoint" style="color: var(--google-red);"></i> Download PowerPoint (.pptx)
        </a>
        <a href="tel:+917948504917" class="btn btn-success">
          <i class="fas fa-phone-alt"></i> Dial Live Exophone: +91 7948504917
        </a>
      </div>
    </div>

{slides_html}
  </section>

  <!-- Footer -->
  <footer>
    <div class="container">
      <p style="margin-bottom: 8px;"><strong>Ph2AI: Phone to AI &bull; Startup Buildathon India 2026</strong></p>
      <p style="color: var(--text-muted); font-size: 0.85rem;">Built by Naimish Kathrani (Solo Founder) with Google DeepMind & Google Cloud. Hosted on Hostinger & Google Cloud Run.</p>
    </div>
  </footer>

</body>
</html>
'''
    with open("website/submission.html", "w", encoding="utf-8") as f:
        f.write(full_html)
    print("Successfully generated website/submission.html with all 15 slides!")

if __name__ == "__main__":
    generate_html()
