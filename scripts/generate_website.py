"""Website Generator for Ph2AI - Google DeepMind x Google Cloud Startup Buildathon.
Generates index.html and submission.html adhering to the official Google Buildathon theme.
"""
import os

HTML_INDEX_PATH = "website/index.html"
HTML_SUBMISSION_PATH = "website/submission.html"

# Common CSS & Styling
COMMON_HEAD = """
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    :root {
      --bg: #ffffff;
      --bg-surface: #f8f9fa;
      --bg-card: #ffffff;
      --bg-card-hover: #f1f3f4;
      --border: #dadce0;
      --border-light: #e8eaed;
      --text: #202124;
      --text-secondary: #5f6368;
      --text-muted: #80868b;
      --google-blue: #1a73e8;
      --google-blue-hover: #1557b0;
      --google-blue-light: #e8f0fe;
      --google-red: #ea4335;
      --google-red-light: #fce8e6;
      --google-yellow: #f9ab00;
      --google-yellow-light: #fef7e0;
      --google-green: #34a853;
      --google-green-hover: #2d9249;
      --google-green-light: #e6f4ea;
      --font-main: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      --font-mono: 'Space Grotesk', monospace;
      --shadow-sm: 0 1px 2px 0 rgba(60,64,67,0.3), 0 1px 3px 1px rgba(60,64,67,0.15);
      --shadow-md: 0 4px 6px -1px rgba(60,64,67,0.2), 0 2px 4px -1px rgba(60,64,67,0.1);
      --shadow-lg: 0 10px 24px -4px rgba(60,64,67,0.15), 0 6px 12px -2px rgba(60,64,67,0.1);
      --radius-sm: 8px;
      --radius-md: 12px;
      --radius-lg: 20px;
      --radius-full: 9999px;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }
    body {
      background-color: var(--bg);
      color: var(--text);
      font-family: var(--font-main);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }

    /* Google Buildathon Top Ribbon */
    .buildathon-ribbon {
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
    }
    .buildathon-ribbon a {
      color: #ffffff;
      text-decoration: underline;
      font-weight: 700;
      margin-left: 6px;
    }

    /* Header & Navigation */
    header {
      position: sticky;
      top: 0;
      z-index: 100;
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
      box-shadow: 0 2px 4px rgba(0,0,0,0.03);
    }
    .nav-container {
      max-width: 1240px;
      margin: 0 auto;
      padding: 12px 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .logo-area {
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none;
      color: var(--text);
    }
    .logo-icon {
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
    }
    .logo-text {
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: -0.5px;
      color: var(--text);
    }
    .logo-badge {
      font-size: 0.7rem;
      font-weight: 700;
      background: var(--google-blue-light);
      color: var(--google-blue);
      padding: 3px 8px;
      border-radius: var(--radius-full);
      border: 1px solid rgba(26,115,232,0.2);
    }
    .nav-links {
      display: flex;
      align-items: center;
      gap: 20px;
      list-style: none;
    }
    .nav-links a {
      color: var(--text-secondary);
      text-decoration: none;
      font-weight: 600;
      font-size: 0.92rem;
      transition: color 0.2s ease;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .nav-links a:hover, .nav-links a.active {
      color: var(--google-blue);
    }
    .nav-links .deck-badge-link {
      background: var(--google-blue);
      color: #ffffff !important;
      padding: 6px 14px;
      border-radius: var(--radius-full);
      font-weight: 700;
      transition: background 0.2s ease, transform 0.15s ease;
      box-shadow: 0 2px 4px rgba(26,115,232,0.25);
    }
    .nav-links .deck-badge-link:hover {
      background: var(--google-blue-hover);
      transform: translateY(-1px);
    }

    /* Global Container */
    .container {
      max-width: 1200px;
      margin: 0 auto;
      padding: 48px 24px;
    }

    /* Section Headers */
    .section-header {
      text-align: center;
      max-width: 820px;
      margin: 0 auto 44px;
    }
    .badge-pill {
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
    }
    .badge-blue { background: var(--google-blue-light); color: var(--google-blue); border: 1px solid rgba(26,115,232,0.2); }
    .badge-green { background: var(--google-green-light); color: var(--google-green); border: 1px solid rgba(52,168,83,0.2); }
    .badge-red { background: var(--google-red-light); color: var(--google-red); border: 1px solid rgba(234,67,53,0.2); }
    .badge-yellow { background: var(--google-yellow-light); color: var(--google-yellow); border: 1px solid rgba(249,171,0,0.3); }

    .section-title {
      font-size: 2.2rem;
      font-weight: 800;
      color: var(--text);
      letter-spacing: -0.5px;
      margin-bottom: 12px;
    }
    .section-subtitle {
      font-size: 1.05rem;
      color: var(--text-secondary);
      line-height: 1.6;
    }

    /* Buttons */
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 12px 24px;
      border-radius: var(--radius-md);
      font-weight: 700;
      font-size: 0.95rem;
      text-decoration: none;
      cursor: pointer;
      transition: all 0.2s ease;
      border: 1px solid transparent;
    }
    .btn-primary {
      background: var(--google-blue);
      color: #ffffff;
      box-shadow: 0 2px 6px rgba(26,115,232,0.3);
    }
    .btn-primary:hover {
      background: var(--google-blue-hover);
      transform: translateY(-2px);
      box-shadow: 0 4px 12px rgba(26,115,232,0.35);
    }
    .btn-success {
      background: var(--google-green);
      color: #ffffff;
      box-shadow: 0 2px 6px rgba(52,168,83,0.3);
    }
    .btn-success:hover {
      background: var(--google-green-hover);
      transform: translateY(-2px);
      box-shadow: 0 4px 12px rgba(52,168,83,0.35);
    }
    .btn-outline {
      background: #ffffff;
      color: var(--text);
      border: 1px solid var(--border);
    }
    .btn-outline:hover {
      background: var(--bg-surface);
      border-color: var(--text-muted);
      transform: translateY(-2px);
    }

    /* Cards */
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 28px;
      box-shadow: var(--shadow-sm);
      transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
    }
    .card:hover {
      box-shadow: var(--shadow-md);
      border-color: #c2c7d0;
    }

    /* Audio Player Styling */
    .audio-card {
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 20px;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .audio-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
    }
    .audio-title-area {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .audio-icon-box {
      width: 44px;
      height: 44px;
      border-radius: 10px;
      background: var(--google-blue-light);
      color: var(--google-blue);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 1.25rem;
      flex-shrink: 0;
    }
    .audio-title {
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--text);
    }
    .audio-desc {
      font-size: 0.88rem;
      color: var(--text-secondary);
      margin-top: 2px;
    }
    .audio-meta {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--text-muted);
    }
    audio {
      width: 100%;
      height: 40px;
      border-radius: 20px;
      outline: none;
    }

    /* Footer */
    footer {
      background: #ffffff;
      border-top: 1px solid var(--border);
      padding: 48px 24px 32px;
      color: var(--text-secondary);
      font-size: 0.9rem;
    }
    .footer-grid {
      max-width: 1200px;
      margin: 0 auto;
      display: grid;
      grid-template-columns: 2fr 1fr 1fr 1.5fr;
      gap: 40px;
      margin-bottom: 40px;
    }
    .footer-col h4 {
      color: var(--text);
      font-size: 1rem;
      font-weight: 700;
      margin-bottom: 16px;
    }
    .footer-col ul {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .footer-col a {
      color: var(--text-secondary);
      text-decoration: none;
      transition: color 0.2s ease;
    }
    .footer-col a:hover {
      color: var(--google-blue);
    }
    .footer-bottom {
      max-width: 1200px;
      margin: 0 auto;
      padding-top: 24px;
      border-top: 1px solid var(--border-light);
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.85rem;
      color: var(--text-muted);
    }

    /* Responsive */
    @media (max-width: 900px) {
      .footer-grid { grid-template-columns: 1fr; gap: 28px; }
      .nav-links { display: none; }
      .section-title { font-size: 1.8rem; }
    }
  </style>
"""

print("Common Head CSS ready.")

# --- GENERATE INDEX.HTML ---
def generate_index_html():
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <title>Ph2AI | Real-Time Voice AI & Live Translated Calls for 500M+ Feature Phones</title>
  <meta name="description" content="Ph2AI brings Google Gemini AI intelligence to 500M+ feature phones across India over standard cellular voice calls. Live working MVP built for Google DeepMind x Google Cloud Startup Buildathon.">
{COMMON_HEAD}
</head>
<body>

  <!-- Google Buildathon Header Ribbon -->
  <div class="buildathon-ribbon">
    <span><i class="fab fa-google"></i> Google DeepMind &times; Google Cloud Startup Buildathon India 2026</span>
    <span>&bull;</span>
    <span>Track: Next Billion Users & AI Inclusion</span>
    <span>&bull;</span>
    <a href="submission.html"><i class="fas fa-file-alt"></i> View Official Submission Deck &rarr;</a>
  </div>

  <!-- Header & Navigation -->
  <header>
    <div class="nav-container">
      <a href="index.html" class="logo-area">
        <div class="logo-icon"><i class="fas fa-phone-alt"></i></div>
        <div>
          <div class="logo-text">Ph2AI</div>
        </div>
        <span class="logo-badge">Live MVP</span>
      </a>
      <ul class="nav-links">
        <li><a href="#features"><i class="fas fa-sparkles"></i> Capabilities</a></li>
        <li><a href="#audio-demos"><i class="fas fa-headphones"></i> Call Recordings</a></li>
        <li><a href="#test-guide"><i class="fas fa-mobile-alt"></i> Live Dialing Guide</a></li>
        <li><a href="#architecture"><i class="fas fa-project-diagram"></i> Architecture</a></li>
        <li><a href="#tech-stack"><i class="fas fa-microchip"></i> Google AI Stack</a></li>
        <li><a href="submission.html" class="deck-badge-link"><i class="fas fa-presentation"></i> Buildathon Deck</a></li>
      </ul>
      <a href="tel:+917948504917" class="btn btn-primary" style="padding: 8px 16px; font-size: 0.88rem;">
        <i class="fas fa-phone-volume"></i> +91 7948504917
      </a>
    </div>
  </header>

  <!-- Hero Section -->
  <section class="container" style="padding-top: 40px; padding-bottom: 30px;">
    <div style="display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 40px; align-items: center;">
      <div>
        <div class="badge-pill badge-blue">
          <i class="fas fa-award"></i> Built by Naimish Kathrani &bull; Solo Founder &bull; Google Buildathon
        </div>
        <h1 style="font-size: 2.75rem; font-weight: 800; line-height: 1.18; letter-spacing: -1px; margin-bottom: 20px; color: var(--text);">
          Bringing Google Gemini AI to <span style="color: var(--google-blue);">500 Million Feature Phones</span> Over Regular Voice Calls.
        </h1>
        <p style="font-size: 1.15rem; color: var(--text-secondary); line-height: 1.6; margin-bottom: 28px;">
          <strong>Zero Smartphones. Zero Apps. Zero Internet.</strong> Ph2AI fills the digital AI divide by delivering real-time Google Gemini conversational intelligence and <strong>live bidirectional translated phone calls</strong> directly through standard cellular voice networks.
        </p>

        <!-- Attribution Box -->
        <div style="background: var(--google-blue-light); border-left: 4px solid var(--google-blue); border-radius: 0 var(--radius-md) var(--radius-md) 0; padding: 14px 18px; margin-bottom: 28px;">
          <p style="font-size: 0.92rem; color: #174ea6; font-weight: 600;">
            <i class="fas fa-quote-left" style="opacity: 0.6; margin-right: 6px;"></i>
            Built with a good cause of bridging the AI divide for rural communities, MSMEs, and unlocking the Next Billion Users globally for Google.
          </p>
        </div>

        <div style="display: flex; gap: 14px; flex-wrap: wrap;">
          <a href="tel:+917948504917" class="btn btn-primary" style="font-size: 1.05rem; padding: 14px 28px;">
            <i class="fas fa-phone-alt"></i> Call Live Exophone: +91 7948504917
          </a>
          <a href="submission.html" class="btn btn-outline" style="font-size: 1.05rem; padding: 14px 24px;">
            <i class="fas fa-file-powerpoint" style="color: #ea4335;"></i> View Submission Deck
          </a>
          <a href="pitch-deck.pdf" target="_blank" class="btn btn-outline" style="font-size: 0.95rem; padding: 14px 20px;">
            <i class="fas fa-download"></i> PDF (450 KB)
          </a>
        </div>
      </div>

      <!-- Live Dial Card -->
      <div>
        <div class="card" style="border: 2px solid var(--google-blue); box-shadow: 0 12px 30px rgba(26,115,232,0.15); background: linear-gradient(180deg, #ffffff 0%, #f8faff 100%);">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
            <span class="badge-pill badge-green" style="margin: 0;"><i class="fas fa-circle" style="font-size: 0.6rem;"></i> Live & Dialable 24/7</span>
            <span style="font-size: 0.78rem; font-weight: 700; color: var(--text-muted); font-family: var(--font-mono);">CLOUD RUN &bull; US-CENTRAL1</span>
          </div>

          <div style="text-align: center; padding: 16px 0 20px;">
            <div style="font-size: 0.85rem; font-weight: 700; color: var(--text-secondary); text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 6px;">Official Judge Testing Number</div>
            <a href="tel:+917948504917" style="font-size: 2.1rem; font-weight: 800; color: var(--google-blue); font-family: var(--font-mono); text-decoration: none; display: block; letter-spacing: 0.5px;">
              +91 7948504917
            </a>
            <div style="font-size: 0.85rem; color: var(--google-green); font-weight: 600; margin-top: 4px;">
              <i class="fas fa-check-circle"></i> Inbound Exophone Line Active
            </div>
          </div>

          <div style="background: #ffffff; border: 1px solid var(--border); border-radius: var(--radius-md); padding: 16px; margin-bottom: 16px; font-size: 0.88rem;">
            <div style="font-weight: 700; color: var(--text); margin-bottom: 8px;"><i class="fas fa-bolt" style="color: var(--google-yellow);"></i> What You Can Test Live:</div>
            <ul style="list-style: none; display: flex; flex-direction: column; gap: 6px; color: var(--text-secondary);">
              <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 6px;"></i> <strong>Speak in Any Language:</strong> Hindi, Gujarati, English, Marathi, etc.</li>
              <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 6px;"></i> <strong>Ask:</strong> Mandi prices, farming, weather, schemes, or who built Ph2AI!</li>
              <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 6px;"></i> <strong>Live Translated Call:</strong> Say <em>"Call my son"</em> or give any 10-digit number.</li>
            </ul>
          </div>

          <a href="tel:+917948504917" class="btn btn-success" style="width: 100%; font-size: 1.05rem;">
            <i class="fas fa-phone-volume"></i> Click to Call from Mobile
          </a>
        </div>
      </div>
    </div>
  </section>

  <!-- Real Call Audio Player Section -->
  <section class="container" id="audio-demos" style="background: var(--bg-surface); border-radius: var(--radius-lg); margin-top: 20px; border: 1px solid var(--border);">
    <div class="section-header">
      <div class="badge-pill badge-red"><i class="fas fa-headphones"></i> Verified Telephony Audio</div>
      <h2 class="section-title">Listen to Real Live Call Recordings</h2>
      <p class="section-subtitle">
        Real calls conducted on the operational Ph2AI platform using standard cellular telephony and Google Cloud Run. Listen directly below with zero login or setup.
      </p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 24px;">
      
      <!-- Recording 1: AI Assistant -->
      <div class="audio-card">
        <div class="audio-header">
          <div class="audio-title-area">
            <div class="audio-icon-box" style="background: var(--google-blue-light); color: var(--google-blue);">
              <i class="fas fa-robot"></i>
            </div>
            <div>
              <div class="audio-title">AI Phone Assistant Demo</div>
              <div class="audio-desc">Natural Hindi &bull; Weather &bull; Crop Mandi Advisories</div>
            </div>
          </div>
          <span class="badge-pill badge-blue" style="font-size: 0.72rem; padding: 4px 8px; margin: 0;">Feature 1</span>
        </div>
        <p style="font-size: 0.85rem; color: var(--text-secondary); line-height: 1.5;">
          A caller talks to Ph2AI in conversational Hindi inquiring about crop prices and weather. Gemini Live synthesizes native spoken responses in under 800ms.
        </p>
        <div style="background: var(--bg-surface); border-radius: var(--radius-sm); padding: 8px 12px;">
          <audio controls preload="none">
            <source src="audio/call_demo_assistant.mp3" type="audio/mpeg">
            Your browser does not support audio playback.
          </audio>
        </div>
        <div class="audio-meta">
          <span><i class="fas fa-file-audio"></i> MP3 Audio</span>
          <span>&bull;</span>
          <span><i class="fas fa-language"></i> Hindi / English</span>
          <span>&bull;</span>
          <span style="color: var(--google-green);"><i class="fas fa-check-circle"></i> Real Exophone Call</span>
        </div>
      </div>

      <!-- Recording 2: French Translation -->
      <div class="audio-card">
        <div class="audio-header">
          <div class="audio-title-area">
            <div class="audio-icon-box" style="background: var(--google-green-light); color: var(--google-green);">
              <i class="fas fa-globe-europe"></i>
            </div>
            <div>
              <div class="audio-title">Live Translated Call: English &harr; French</div>
              <div class="audio-desc">Dual-Leg Isolated Telephone Bridge</div>
            </div>
          </div>
          <span class="badge-pill badge-green" style="font-size: 0.72rem; padding: 4px 8px; margin: 0;">Feature 2</span>
        </div>
        <p style="font-size: 0.85rem; color: var(--text-secondary); line-height: 1.5;">
          Real telephone conversation connecting an English speaker and a French speaker. Zero raw-voice audio bleed with acoustic floor-lock and comfort music.
        </p>
        <div style="background: var(--bg-surface); border-radius: var(--radius-sm); padding: 8px 12px;">
          <audio controls preload="none">
            <source src="audio/call_demo_translation_french.aac" type="audio/aac">
            <source src="audio/call_demo_translation_french.aac" type="audio/mp4">
            Your browser does not support audio playback.
          </audio>
        </div>
        <div class="audio-meta">
          <span><i class="fas fa-file-audio"></i> AAC Telephony</span>
          <span>&bull;</span>
          <span><i class="fas fa-language"></i> English &harr; French</span>
          <span>&bull;</span>
          <span style="color: var(--google-green);"><i class="fas fa-check-circle"></i> Dual-Leg Bridge</span>
        </div>
      </div>

      <!-- Recording 3: Gujarati Translation -->
      <div class="audio-card">
        <div class="audio-header">
          <div class="audio-title-area">
            <div class="audio-icon-box" style="background: var(--google-yellow-light); color: #b06000;">
              <i class="fas fa-comments"></i>
            </div>
            <div>
              <div class="audio-title">Live Translated Call: English &harr; Gujarati</div>
              <div class="audio-desc">Cross-Language Commerce & Trade Coordination</div>
            </div>
          </div>
          <span class="badge-pill badge-yellow" style="font-size: 0.72rem; padding: 4px 8px; margin: 0;">Feature 2</span>
        </div>
        <p style="font-size: 0.85rem; color: var(--text-secondary); line-height: 1.5;">
          Gujarati merchant communicating live with an English counterpart. Enables 63M+ Indian MSMEs to conduct business globally without language barriers.
        </p>
        <div style="background: var(--bg-surface); border-radius: var(--radius-sm); padding: 8px 12px;">
          <audio controls preload="none">
            <source src="audio/call_demo_translation_gujarati.aac" type="audio/aac">
            <source src="audio/call_demo_translation_gujarati.aac" type="audio/mp4">
            Your browser does not support audio playback.
          </audio>
        </div>
        <div class="audio-meta">
          <span><i class="fas fa-file-audio"></i> AAC Telephony</span>
          <span>&bull;</span>
          <span><i class="fas fa-language"></i> Gujarati &harr; English</span>
          <span>&bull;</span>
          <span style="color: var(--google-green);"><i class="fas fa-check-circle"></i> Dual-Leg Bridge</span>
        </div>
      </div>

    </div>

    <!-- Judge Note -->
    <div style="margin-top: 24px; padding: 14px 20px; background: #ffffff; border: 1px solid var(--border); border-radius: var(--radius-md); display: flex; align-items: center; justify-content: space-between; flex-wrap: gap; gap: 16px;">
      <div style="font-size: 0.88rem; color: var(--text-secondary);">
        <strong style="color: var(--text);"><i class="fas fa-info-circle" style="color: var(--google-blue);"></i> Notice for Hackathon Judges:</strong>
        Exotel recording endpoints require authenticated credentials. These audio players stream bundled high-fidelity recordings directly for instant review.
      </div>
      <a href="tel:+917948504917" class="btn btn-primary" style="padding: 8px 18px; font-size: 0.85rem; white-space: nowrap;">
        <i class="fas fa-phone-alt"></i> Test Live on Phone
      </a>
    </div>
  </section>

  <!-- Core Operational Features -->
  <section class="container" id="features">
    <div class="section-header">
      <div class="badge-pill badge-blue"><i class="fas fa-check-double"></i> Two Production Capabilities</div>
      <h2 class="section-title">What Ph2AI Does Today</h2>
      <p class="section-subtitle">
        Ph2AI is not a prototype mockup. Both capabilities below are currently deployed and live on Google Cloud Run.
      </p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 32px;">
      
      <!-- Feature 1 Card -->
      <div class="card" style="border-top: 4px solid var(--google-blue);">
        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">
          <div style="width: 48px; height: 48px; border-radius: 12px; background: var(--google-blue-light); color: var(--google-blue); display: flex; align-items: center; justify-content: center; font-size: 1.5rem;">
            <i class="fas fa-user-headset"></i>
          </div>
          <div>
            <span class="badge-pill badge-blue" style="margin: 0; font-size: 0.72rem;">Operational Today</span>
            <h3 style="font-size: 1.35rem; font-weight: 800; color: var(--text);">1. Multilingual Phone AI Assistant</h3>
          </div>
        </div>
        <p style="color: var(--text-secondary); font-size: 0.95rem; margin-bottom: 20px; line-height: 1.6;">
          An ordinary phone user dials our Exophone number. Ph2AI greets them warmly and conducts a full spoken conversation in English, Hindi, Gujarati, Marathi, Tamil, or Telugu.
        </p>
        <div style="background: var(--bg-surface); border-radius: var(--radius-md); padding: 16px; margin-bottom: 20px;">
          <div style="font-size: 0.82rem; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 10px;">Key Capabilities:</div>
          <ul style="list-style: none; display: flex; flex-direction: column; gap: 8px; font-size: 0.9rem; color: var(--text);">
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Zero Hardware Barrier:</strong> Works on any ₹800 button phone.</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Real-Time Google Search Grounding:</strong> Mandi prices, weather advisories, crop care, and government schemes.</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Autonomous Language Switching:</strong> Switches language automatically as soon as the caller switches.</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Under 800ms Latency:</strong> Powered by Gemini 3.5 Live Voicebot WebSockets.</li>
          </ul>
        </div>
        <a href="#test-guide" class="btn btn-outline" style="width: 100%;">See Test Steps &rarr;</a>
      </div>

      <!-- Feature 2 Card -->
      <div class="card" style="border-top: 4px solid var(--google-green);">
        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">
          <div style="width: 48px; height: 48px; border-radius: 12px; background: var(--google-green-light); color: var(--google-green); display: flex; align-items: center; justify-content: center; font-size: 1.5rem;">
            <i class="fas fa-exchange-alt"></i>
          </div>
          <div>
            <span class="badge-pill badge-green" style="margin: 0; font-size: 0.72rem;">Operational Today</span>
            <h3 style="font-size: 1.35rem; font-weight: 800; color: var(--text);">2. Live Translated Telephone Bridge</h3>
          </div>
        </div>
        <p style="color: var(--text-secondary); font-size: 0.95rem; margin-bottom: 20px; line-height: 1.6;">
          Ph2AI dials any recipient's phone number and translates live between two parties speaking completely different languages (e.g. Gujarati &harr; French or Hindi &harr; English).
        </p>
        <div style="background: var(--bg-surface); border-radius: var(--radius-md); padding: 16px; margin-bottom: 20px;">
          <div style="font-size: 0.82rem; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 10px;">Key Capabilities:</div>
          <ul style="list-style: none; display: flex; flex-direction: column; gap: 8px; font-size: 0.9rem; color: var(--text);">
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Dual-Leg Audio Isolation:</strong> Neither caller hears the other's raw foreign voice. Zero audio bleed!</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Rhodes Comfort Audio:</strong> Soft chime plays while Gemini translates so neither side thinks the call dropped.</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Strict Half-Duplex Floor Locking:</strong> Eliminates acoustic echo loops and overlapping translations.</li>
            <li><i class="fas fa-check-circle" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Conversational Dialing:</strong> Just say <em>"Call my son"</em> or give a 10-digit number.</li>
          </ul>
        </div>
        <a href="#test-guide" class="btn btn-outline" style="width: 100%;">See Test Steps &rarr;</a>
      </div>

    </div>
  </section>

  <!-- Live Judge Dialing Guide -->
  <section class="container" id="test-guide" style="padding-top: 10px;">
    <div class="card" style="border: 2px solid #e8eaed; background: #ffffff;">
      <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 16px; margin-bottom: 24px;">
        <div>
          <div class="badge-pill badge-yellow"><i class="fas fa-phone-laptop"></i> Live Judge Testing Guide</div>
          <h2 style="font-size: 1.8rem; font-weight: 800; color: var(--text);">How to Test Ph2AI from Any Phone</h2>
          <p style="color: var(--text-secondary); font-size: 0.95rem;">Dial from any mobile or landline anywhere in India (or internationally with +91).</p>
        </div>
        <div style="background: var(--google-blue-light); border: 1px solid rgba(26,115,232,0.2); padding: 12px 20px; border-radius: var(--radius-md); text-align: right;">
          <div style="font-size: 0.78rem; font-weight: 700; color: var(--text-muted); text-transform: uppercase;">Direct Dial Number</div>
          <a href="tel:+917948504917" style="font-size: 1.4rem; font-weight: 800; color: var(--google-blue); font-family: var(--font-mono); text-decoration: none;">+91 7948504917</a>
        </div>
      </div>

      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 28px;">
        
        <!-- Step Column 1 -->
        <div style="background: var(--bg-surface); padding: 22px; border-radius: var(--radius-md); border: 1px solid var(--border);">
          <div style="font-weight: 800; font-size: 1.1rem; color: var(--google-blue); margin-bottom: 14px; display: flex; align-items: center; gap: 8px;">
            <i class="fas fa-comments"></i> Testing the AI Assistant
          </div>
          <ol style="padding-left: 20px; display: flex; flex-direction: column; gap: 10px; font-size: 0.9rem; color: var(--text-secondary);">
            <li>Dial <strong>+91 7948504917</strong>.</li>
            <li>Press <strong>1</strong> (or simply stay on the line) to enter the AI Voice Assistant.</li>
            <li>Speak naturally in <strong>Hindi, Gujarati, English, Marathi, or Tamil</strong>.</li>
            <li>Try asking:
              <ul style="margin-top: 6px; padding-left: 18px; list-style: disc;">
                <li><em>"Who built you and why?"</em> (Listen to Naimish Kathrani & Buildathon mission attribution!)</li>
                <li><em>"Wheat mandi price in Gujarat today?"</em> (Google Search grounded)</li>
                <li><em>"How can Ph2AI help rural farmers and MSME traders?"</em></li>
              </ul>
            </li>
          </ol>
        </div>

        <!-- Step Column 2 -->
        <div style="background: var(--bg-surface); padding: 22px; border-radius: var(--radius-md); border: 1px solid var(--border);">
          <div style="font-weight: 800; font-size: 1.1rem; color: var(--google-green); margin-bottom: 14px; display: flex; align-items: center; gap: 8px;">
            <i class="fas fa-phone-arrow-up-right"></i> Testing Live Translated Calls
          </div>
          <ol style="padding-left: 20px; display: flex; flex-direction: column; gap: 10px; font-size: 0.9rem; color: var(--text-secondary);">
            <li>While talking to the assistant, say:
              <br><em>"Call my son"</em>, <em>"Call my wife in Gujarati"</em>, or give any 10-digit number.
            </li>
            <li>Or dial in and press <strong>2</strong> to enter Keypad Demo mode:
              <ul style="margin-top: 6px; padding-left: 18px; list-style: disc;">
                <li>Enter recipient's 10-digit number followed by <strong>#</strong> (e.g. <em>9XXXXXXXXX#</em>).</li>
                <li>Press <strong>1</strong> for Gujarati, <strong>2</strong> for Hindi, <strong>3</strong> for English, <strong>4</strong> for French.</li>
              </ul>
            </li>
            <li>Recipient's phone rings! When answered, they press <strong>1</strong> to accept, and Ph2AI begins live bidirectional translation!</li>
          </ol>
        </div>

      </div>

      <!-- Masked Family Quick-Dial Note -->
      <div style="margin-top: 20px; padding: 14px 18px; background: #fff8e1; border: 1px solid #ffe082; border-radius: var(--radius-sm); font-size: 0.85rem; color: #5d4037;">
        <strong><i class="fas fa-shield-alt"></i> Privacy & Deterministic Routing:</strong>
        Personal family numbers are securely masked (Founder: <code>+91 7XXXX-X9689</code>, Son: <code>+91 8XXXX-X6026</code>, Wife: <code>+91 9XXXX-X9693</code>). During live evaluation, judges can dial their own colleague's phone number by simply reciting the 10 digits to the assistant!
      </div>
    </div>
  </section>

  <!-- Dual-Leg Architecture Diagram & Explanation -->
  <section class="container" id="architecture">
    <div class="section-header">
      <div class="badge-pill badge-green"><i class="fas fa-network-wired"></i> Engineering Innovation</div>
      <h2 class="section-title">Dual-Stream Isolated Audio Bridge</h2>
      <p class="section-subtitle">
        Why standard conference rooms fail for live AI translation and how Ph2AI achieves echo-free, zero-bleed communication.
      </p>
    </div>

    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 32px; align-items: stretch;">
      
      <!-- Left: The Problem -->
      <div class="card" style="border-left: 4px solid var(--google-red);">
        <div style="color: var(--google-red); font-weight: 800; font-size: 1.15rem; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
          <i class="fas fa-times-circle"></i> Why Standard Conference Calls Fail
        </div>
        <p style="color: var(--text-secondary); font-size: 0.92rem; line-height: 1.6; margin-bottom: 16px;">
          In a standard 3-way conference room (used by legacy aggregators), both callers share a single audio channel. When Person A speaks Gujarati, Person B hears the raw Gujarati speech immediately, followed seconds later by the AI's translated English voice.
        </p>
        <ul style="list-style: none; display: flex; flex-direction: column; gap: 10px; font-size: 0.88rem; color: var(--text);">
          <li style="color: var(--google-red);"><i class="fas fa-ban" style="margin-right: 8px;"></i> <strong>Confusing Audio Clutter:</strong> Overlapping speech makes natural conversation impossible.</li>
          <li style="color: var(--google-red);"><i class="fas fa-ban" style="margin-right: 8px;"></i> <strong>Acoustic Echo Feedback:</strong> AI voice feeds back into microphones, triggering endless phantom translations.</li>
          <li style="color: var(--google-red);"><i class="fas fa-ban" style="margin-right: 8px;"></i> <strong>Dead Air Dropouts:</strong> Long silent pauses make callers believe the call disconnected.</li>
        </ul>
      </div>

      <!-- Right: Ph2AI's Solution -->
      <div class="card" style="border-left: 4px solid var(--google-green);">
        <div style="color: var(--google-green); font-weight: 800; font-size: 1.15rem; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
          <i class="fas fa-check-circle"></i> Ph2AI's Isolated Audio Bridge
        </div>
        <p style="color: var(--text-secondary); font-size: 0.92rem; line-height: 1.6; margin-bottom: 16px;">
          Ph2AI maintains <strong>two physically isolated WebSocket legs</strong> managed by our Cloud Run relay. Audio is never mixed across legs:
        </p>
        <ul style="list-style: none; display: flex; flex-direction: column; gap: 10px; font-size: 0.88rem; color: var(--text);">
          <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Leg A (Caller A &harr; Cloud Run):</strong> Receives Caller A's Gujarati audio. Caller A only hears synthesized Gujarati responses.</li>
          <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Leg B (Cloud Run &harr; Caller B):</strong> Dials Caller B outbound. Caller B only hears synthesized French/English responses.</li>
          <li><i class="fas fa-check" style="color: var(--google-green); margin-right: 8px;"></i> <strong>Comfort Audio & Floor-Lock:</strong> Rhodes chime plays during Gemini synthesis; floor locking prevents speech collisions.</li>
        </ul>
      </div>

    </div>
  </section>

  <!-- Google AI Stack & Antigravity -->
  <section class="container" id="tech-stack" style="background: var(--bg-surface); border-radius: var(--radius-lg); border: 1px solid var(--border);">
    <div class="section-header">
      <div class="badge-pill badge-blue"><i class="fab fa-google"></i> Powered by Google AI</div>
      <h2 class="section-title">Built with Google Antigravity & Cloud Run</h2>
      <p class="section-subtitle">
        Architected for enterprise-grade 99.9% uptime, zero scheduling jitter, and sub-second voice latency.
      </p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px;">
      
      <div class="card" style="padding: 20px;">
        <div style="font-size: 1.5rem; color: var(--google-blue); margin-bottom: 10px;"><i class="fas fa-cube"></i></div>
        <h4 style="font-size: 1.05rem; font-weight: 700; margin-bottom: 6px;">Google Antigravity</h4>
        <p style="font-size: 0.85rem; color: var(--text-secondary);">Agentic IDE enabling autonomous development, cross-file refactoring, and automated deployment.</p>
      </div>

      <div class="card" style="padding: 20px;">
        <div style="font-size: 1.5rem; color: var(--google-green); margin-bottom: 10px;"><i class="fas fa-language"></i></div>
        <h4 style="font-size: 1.05rem; font-weight: 700; margin-bottom: 6px;">Gemini 3.5 Live</h4>
        <p style="font-size: 0.85rem; color: var(--text-secondary);">Sub-second cross-lingual translation bridge with direct speech-to-speech comprehension.</p>
      </div>

      <div class="card" style="padding: 20px;">
        <div style="font-size: 1.5rem; color: var(--google-yellow); margin-bottom: 10px;"><i class="fas fa-waveform"></i></div>
        <h4 style="font-size: 1.05rem; font-weight: 700; margin-bottom: 6px;">Gemini 3.8 Flash TTS</h4>
        <p style="font-size: 0.85rem; color: var(--text-secondary);">Human-quality voice synthesis in 12+ Indic languages with native colloquial accents.</p>
      </div>

      <div class="card" style="padding: 20px;">
        <div style="font-size: 1.5rem; color: var(--google-red); margin-bottom: 10px;"><i class="fas fa-cloud"></i></div>
        <h4 style="font-size: 1.05rem; font-weight: 700; margin-bottom: 6px;">Google Cloud Run</h4>
        <p style="font-size: 0.85rem; color: var(--text-secondary);">2 vCPUs, 2 GiB RAM, zero-throttling dedicated instances with auto-scaling resilience.</p>
      </div>

    </div>
  </section>

  <!-- Transformative Impact -->
  <section class="container">
    <div class="section-header">
      <div class="badge-pill badge-green"><i class="fas fa-globe-asia"></i> The Next Billion Users</div>
      <h2 class="section-title">Transformative Impact Across India & Emerging Markets</h2>
      <p class="section-subtitle">
        Bridging the digital divide for 500M+ Indians and unlocking commerce for 63M+ MSMEs.
      </p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 24px;">
      
      <div class="card">
        <h4 style="font-size: 1.15rem; font-weight: 800; color: var(--google-blue); margin-bottom: 10px;"><i class="fas fa-tractor"></i> 500M+ Rural Citizens</h4>
        <p style="font-size: 0.9rem; color: var(--text-secondary); line-height: 1.6;">
          Farmers, artisans, and daily wage earners access weather alerts, mandi crop prices, and welfare schemes without needing smartphones or digital literacy.
        </p>
      </div>

      <div class="card">
        <h4 style="font-size: 1.15rem; font-weight: 800; color: var(--google-green); margin-bottom: 10px;"><i class="fas fa-store"></i> 63M+ Indian MSMEs</h4>
        <p style="font-size: 0.9rem; color: var(--text-secondary); line-height: 1.6;">
          Traders negotiate seamlessly across language barriers (e.g., Surat textile merchants speaking to Tamil Nadu weavers or European buyers) over a live call.
        </p>
      </div>

      <div class="card">
        <h4 style="font-size: 1.15rem; font-weight: 800; color: var(--google-yellow); margin-bottom: 10px;"><i class="fas fa-landmark"></i> Government & NGO Helplines</h4>
        <p style="font-size: 0.9rem; color: var(--text-secondary); line-height: 1.6;">
          Replaces frustrating IVR trees (<em>"press 1 for English..."</em>) with natural conversational phone agents for civic services and healthcare hotlines.
        </p>
      </div>

    </div>
  </section>

  <!-- Submission Deck CTA Banner -->
  <section class="container" style="padding-top: 10px; padding-bottom: 60px;">
    <div style="background: linear-gradient(135deg, #1a73e8 0%, #1557b0 100%); border-radius: var(--radius-lg); padding: 44px; color: #ffffff; text-align: center; box-shadow: var(--shadow-lg);">
      <div style="display: inline-block; background: rgba(255,255,255,0.2); padding: 6px 16px; border-radius: var(--radius-full); font-size: 0.82rem; font-weight: 700; margin-bottom: 16px; text-transform: uppercase;">
        Official Buildathon Entry
      </div>
      <h2 style="font-size: 2.2rem; font-weight: 800; margin-bottom: 14px; letter-spacing: -0.5px;">Review the Full 8-Slide Submission Deck</h2>
      <p style="font-size: 1.1rem; opacity: 0.95; max-width: 720px; margin: 0 auto 28px; line-height: 1.6;">
        Explore all slides in a dedicated single-page presentation layout matching the official Google Buildathon format, complete with high-resolution slide renders and downloads.
      </p>
      <div style="display: flex; justify-content: center; gap: 16px; flex-wrap: wrap;">
        <a href="submission.html" class="btn" style="background: #ffffff; color: var(--google-blue); font-size: 1.05rem; padding: 14px 32px;">
          <i class="fas fa-desktop"></i> View Web Deck Presentation &rarr;
        </a>
        <a href="pitch-deck.pdf" target="_blank" class="btn btn-outline" style="background: transparent; color: #ffffff; border-color: rgba(255,255,255,0.5); font-size: 1.05rem; padding: 14px 28px;">
          <i class="fas fa-download"></i> Download PDF (450 KB)
        </a>
        <a href="pitch-deck.pptx" class="btn btn-outline" style="background: transparent; color: #ffffff; border-color: rgba(255,255,255,0.5); font-size: 1.05rem; padding: 14px 28px;">
          <i class="fas fa-file-powerpoint"></i> Download PPTX
        </a>
      </div>
    </div>
  </section>

  <!-- Footer -->
  <footer>
    <div class="footer-grid">
      <div class="footer-col">
        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
          <div class="logo-icon" style="width: 32px; height: 32px; font-size: 1rem;"><i class="fas fa-phone-alt"></i></div>
          <span style="font-size: 1.2rem; font-weight: 800; color: var(--text);">Ph2AI</span>
        </div>
        <p style="font-size: 0.88rem; line-height: 1.6; margin-bottom: 14px;">
          Built by <strong>Naimish Kathrani</strong> for the Google DeepMind x Google Cloud Startup Buildathon India 2026. Bringing Google Gemini AI to 500M+ ordinary feature phones.
        </p>
        <div style="font-size: 0.82rem; color: var(--text-muted);">
          Inbound Test Line: <strong style="color: var(--google-blue);">+91 7948504917</strong>
        </div>
      </div>

      <div class="footer-col">
        <h4>Navigation</h4>
        <ul>
          <li><a href="index.html">Home</a></li>
          <li><a href="submission.html">Buildathon Deck</a></li>
          <li><a href="#audio-demos">Call Recordings</a></li>
          <li><a href="#test-guide">Live Dialing Guide</a></li>
          <li><a href="#architecture">Architecture</a></li>
        </ul>
      </div>

      <div class="footer-col">
        <h4>Downloads</h4>
        <ul>
          <li><a href="pitch-deck.pdf" target="_blank"><i class="fas fa-file-pdf"></i> Clean Pitch Deck (PDF)</a></li>
          <li><a href="pitch-deck.pptx"><i class="fas fa-file-powerpoint"></i> Official Slides (.pptx)</a></li>
          <li><a href="https://github.com/naimishkathrani/ph2ai" target="_blank"><i class="fab fa-github"></i> GitHub Repository</a></li>
        </ul>
      </div>

      <div class="footer-col">
        <h4>About the Founder</h4>
        <p style="font-size: 0.85rem; line-height: 1.5; margin-bottom: 10px;">
          <strong>Naimish Kathrani</strong> &bull; Solo Founder &bull; Ahmedabad, Gujarat, India.
        </p>
        <p style="font-size: 0.82rem; color: var(--text-muted); line-height: 1.5;">
          Dedicated to AI inclusion and democratizing generative intelligence for non-smartphone populations worldwide.
        </p>
      </div>
    </div>

    <div class="footer-bottom">
      <div>&copy; 2026 Ph2AI. Submitted to Google DeepMind &times; Google Cloud Startup Buildathon India.</div>
      <div>Hosted on Hostinger &bull; Cloud Run in us-central1</div>
    </div>
  </footer>

</body>
</html>"""
    with open(HTML_INDEX_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Generated {HTML_INDEX_PATH}")


# --- GENERATE SUBMISSION.HTML ---
def generate_submission_html():
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <title>Official Idea Submission Deck | Ph2AI - Google Startup Buildathon</title>
  <meta name="description" content="Official 8-slide Idea Submission Deck for Ph2AI submitted to the Google DeepMind x Google Cloud Startup Buildathon India 2026.">
{COMMON_HEAD}
  <style>
    .slide-section {{
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 32px;
      margin-bottom: 40px;
      box-shadow: var(--shadow-sm);
      scroll-margin-top: 100px;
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
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 20px;
    }}
    .slide-point-card {{
      background: var(--bg-surface);
      border: 1px solid var(--border-light);
      border-radius: var(--radius-md);
      padding: 18px;
    }}
    .slide-point-card h4 {{
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .slide-point-card p {{
      font-size: 0.9rem;
      color: var(--text-secondary);
      line-height: 1.6;
    }}

    /* Jump Bar Sticky */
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
  </style>
</head>
<body>

  <!-- Google Buildathon Ribbon -->
  <div class="buildathon-ribbon">
    <span><i class="fab fa-google"></i> Google DeepMind &times; Google Cloud Startup Buildathon India 2026</span>
    <span>&bull;</span>
    <span>Official Idea Submission Presentation</span>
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
        <span class="logo-badge">Submission Deck</span>
      </a>
      <ul class="nav-links">
        <li><a href="index.html"><i class="fas fa-home"></i> Home</a></li>
        <li><a href="index.html#audio-demos"><i class="fas fa-headphones"></i> Audio Recordings</a></li>
        <li><a href="pitch-deck.pdf" target="_blank"><i class="fas fa-file-pdf" style="color: #ea4335;"></i> Download PDF (450 KB)</a></li>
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
    <a href="#slide-1" class="jump-pill">1. Team & Overview</a>
    <a href="#slide-2" class="jump-pill">2. Problem Statement</a>
    <a href="#slide-3" class="jump-pill">3. Proposed Solution</a>
    <a href="#slide-4" class="jump-pill">4. Solution Architecture</a>
    <a href="#slide-5" class="jump-pill">5. Google AI Tools</a>
    <a href="#slide-6" class="jump-pill">6. Google AI Models</a>
    <a href="#slide-7" class="jump-pill">7. Roadmap & Market</a>
    <a href="#slide-8" class="jump-pill">8. Vision & Closing</a>
  </div>

  <!-- Deck Hero -->
  <section class="container" style="padding-top: 32px; padding-bottom: 20px;">
    <div style="text-align: center; max-width: 860px; margin: 0 auto 30px;">
      <div class="badge-pill badge-blue">
        <i class="fas fa-presentation"></i> Official Submission Format &bull; 8 Slides Clean Deck
      </div>
      <h1 style="font-size: 2.5rem; font-weight: 800; letter-spacing: -0.5px; margin-bottom: 12px; color: var(--text);">
        Startup Buildathon &mdash; Idea Submission Deck
      </h1>
      <p style="font-size: 1.05rem; color: var(--text-secondary); line-height: 1.6;">
        Below is the full presentation deck submitted for the Google DeepMind &times; Google Cloud Startup Buildathon India 2026. Every slide has been populated in exact conformity with the competition guidelines and rendered in full high resolution.
      </p>

      <div style="display: flex; justify-content: center; gap: 14px; margin-top: 24px; flex-wrap: wrap;">
        <a href="pitch-deck.pdf" target="_blank" class="btn btn-primary">
          <i class="fas fa-download"></i> Download Clean Pitch Deck (PDF &bull; 450 KB)
        </a>
        <a href="pitch-deck.pptx" class="btn btn-outline">
          <i class="fas fa-file-powerpoint" style="color: var(--google-red);"></i> Download PowerPoint Deck (.pptx)
        </a>
        <a href="tel:+917948504917" class="btn btn-success">
          <i class="fas fa-phone-alt"></i> Dial Live Exophone: +91 7948504917
        </a>
      </div>
    </div>

    <!-- ================= SLIDE 1 ================= -->
    <div class="slide-section" id="slide-1">
      <div class="slide-badge">Slide 1 of 8 &bull; Title & Team Identity</div>
      <h2 class="slide-title">Team Name: Ph2AI &bull; Solo Founder: Naimish Kathrani</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_1.png" alt="Slide 1: Team Ph2AI Title Slide" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card" style="border-left: 3px solid var(--google-blue);">
          <h4><i class="fas fa-user-circle" style="color: var(--google-blue);"></i> Founder & Team</h4>
          <p><strong>Naimish Kathrani</strong> &bull; Solo Founder & Full-Stack Architect &bull; Ahmedabad, Gujarat, India.</p>
        </div>
        <div class="slide-point-card" style="border-left: 3px solid var(--google-green);">
          <h4><i class="fas fa-check-circle" style="color: var(--google-green);"></i> Project Stage</h4>
          <p><strong>Live Working MVP</strong> &bull; Fully deployed on Google Cloud Run with active Inbound Exophone line: <code>+91 7948504917</code>.</p>
        </div>
        <div class="slide-point-card" style="border-left: 3px solid var(--google-yellow);">
          <h4><i class="fas fa-bullseye" style="color: #b06000;"></i> Core Mission</h4>
          <p>Delivering Google Gemini conversational intelligence to 500M+ ordinary phone users with zero smartphone, app, or internet requirements.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 2 ================= -->
    <div class="slide-section" id="slide-2">
      <div class="slide-badge">Slide 2 of 8 &bull; Problem Statement</div>
      <h2 class="slide-title">The Challenge: 500M+ Excluded from Generative AI</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_2.png" alt="Slide 2: Problem Statement" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card">
          <h4><i class="fas fa-mobile" style="color: var(--google-red);"></i> The Digital & Hardware Divide</h4>
          <p>500M+ Indians carry basic feature phones without touchscreens, apps, or mobile data plans, entirely locked out of modern AI breakthroughs.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-language" style="color: var(--google-yellow);"></i> Language & Literacy Barriers</h4>
          <p>Over 90% of Indians cannot consume English-centric text AI. Audio voice telephony in native dialects is the only accessible modality.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-store-slash" style="color: var(--google-blue);"></i> Inter-State MSME Trade Friction</h4>
          <p>63M+ small enterprises struggle with language barriers during inter-state supply chain and trade coordination (e.g. Gujarati merchant to Tamil buyer).</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-phone-slash" style="color: var(--text-muted);"></i> Antiquated IVR Systems</h4>
          <p>Government helplines and enterprise support still rely on rigid, frustrating DTMF trees (<em>"press 1, press 2"</em>) with 70%+ drop-off rates.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 3 ================= -->
    <div class="slide-section" id="slide-3">
      <div class="slide-badge">Slide 3 of 8 &bull; Proposed Solution</div>
      <h2 class="slide-title">Proposed Solution: Dual Operational Phone AI Capabilities</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_3.png" alt="Slide 3: Proposed Solution" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card" style="border-top: 3px solid var(--google-blue);">
          <h4><i class="fas fa-robot" style="color: var(--google-blue);"></i> Option 1 &bull; Multilingual AI Voice Assistant</h4>
          <p>Instant spoken answers to everyday phone calls in English, Hindi, Gujarati, Marathi, Tamil, etc., with real-time Google Search grounding for weather, mandi prices, and government schemes.</p>
        </div>
        <div class="slide-point-card" style="border-top: 3px solid var(--google-green);">
          <h4><i class="fas fa-exchange-alt" style="color: var(--google-green);"></i> Option 2 &bull; Live Translated Telephone Bridge</h4>
          <p>Real-time 3-way translated telephone bridge dialing any recipient's phone number and translating between two native languages with floor-locking and Rhodes comfort music during pauses.</p>
        </div>
        <div class="slide-point-card" style="border-top: 3px solid var(--google-yellow);">
          <h4><i class="fas fa-bolt" style="color: #b06000;"></i> Conversational Handoff & Quick-Dial</h4>
          <p>Say <em>"Call my son"</em>, <em>"Call my wife in Gujarati"</em>, or recite any 10-digit number to instantly transition from Assistant mode to a Live Translated call.</p>
        </div>
        <div class="slide-point-card" style="border-top: 3px solid var(--google-red);">
          <h4><i class="fas fa-sim-card" style="color: var(--google-red);"></i> Zero Smartphone / App Dependency</h4>
          <p>Runs entirely over standard PSTN/GSM cellular networks. Works on ₹800 button phones and rotary landlines alike.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 4 ================= -->
    <div class="slide-section" id="slide-4">
      <div class="slide-badge">Slide 4 of 8 &bull; Solution Architecture</div>
      <h2 class="slide-title">Architecture: Dual-Leg Isolated WebSocket Audio Bridge</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_4.png" alt="Slide 4: Solution Architecture" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card">
          <h4><i class="fas fa-server" style="color: var(--google-blue);"></i> 1. Telephony Gateway (Exotel)</h4>
          <p>Exotel streams bidirectional 8 kHz PCM audio over secure WebSockets (<code>wss://.../voicebot/call</code>). Outbound legs dialed programmatically via REST API.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-shield-alt" style="color: var(--google-green);"></i> 2. Isolated Dual-Stream Relay</h4>
          <p>Leg A and Leg B maintain completely independent audio channels on Cloud Run. Audio is never mixed, eliminating acoustic echo loops and raw foreign voice bleed.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-music" style="color: var(--google-yellow);"></i> 3. Floor-Lock & Comfort Audio</h4>
          <p>Half-duplex server floor lock with synthesized Rhodes piano comfort audio prevents dead air during AI translation processing.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-tachometer-alt" style="color: var(--google-red);"></i> 4. Resampling & Ultra-Low Latency Tail</h4>
          <p>In-memory linear interpolation resampling (8 kHz &harr; 16 kHz/24 kHz) with 300ms silence detection tail achieves sub-second turn-taking latency.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 5 ================= -->
    <div class="slide-section" id="slide-5">
      <div class="slide-badge">Slide 5 of 8 &bull; Google AI Tools</div>
      <h2 class="slide-title">Google AI Tools: Antigravity Agentic IDE & Cloud Infrastructure</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_5.png" alt="Slide 5: Google AI Tools" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card">
          <h4><i class="fas fa-cube" style="color: var(--google-blue);"></i> Google Antigravity (Agentic IDE)</h4>
          <p>Primary AI-native engineering harness used to architect, scaffold, refactor, and verify the full Ph2AI telephony codebase with deep reasoning.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-flask" style="color: var(--google-green);"></i> Google AI Studio & Vertex AI</h4>
          <p>Rapid prompt tuning, multi-turn system instruction alignment, and real-time audio latency benchmarking across Indic dialects.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-cloud" style="color: var(--google-yellow);"></i> Google Cloud Run (Dedicated CPU)</h4>
          <p>High-concurrency container hosting with 2 vCPUs, 2 GiB RAM, and <code>--no-cpu-throttling</code> for zero audio scheduling jitter.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-list-alt" style="color: var(--google-red);"></i> Cloud Logging & Operations Suite</h4>
          <p>Real-time distributed tracing, WebSocket connection lifecycle logging, and telephony SLA monitoring.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 6 ================= -->
    <div class="slide-section" id="slide-6">
      <div class="slide-badge">Slide 6 of 8 &bull; Google AI Models</div>
      <h2 class="slide-title">Google AI Models: Gemini Live, Native Audio & TTS</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_6.png" alt="Slide 6: Google AI Models" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card">
          <h4><i class="fas fa-language" style="color: var(--google-blue);"></i> Gemini 3.5 Live Translate Preview</h4>
          <p>Sub-second bidirectional spoken audio translation between cross-language call legs (e.g. Gujarati &harr; French or Hindi &harr; English).</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-microphone-alt" style="color: var(--google-green);"></i> Gemini 2.5 Flash Native Audio</h4>
          <p>Real-time multilingual conversational understanding and intent extraction directly from streaming 16 kHz telephony PCM audio.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-waveform" style="color: var(--google-yellow);"></i> Gemini 3.8 Flash TTS</h4>
          <p>Expressive, colloquial Indic voice synthesis with female and male voices across 12+ Indian languages.</p>
        </div>
        <div class="slide-point-card">
          <h4><i class="fas fa-search" style="color: var(--google-red);"></i> Google Search Grounding Tool</h4>
          <p>Dynamic live fact retrieval for up-to-the-minute mandi crop prices, weather forecasts, and government scheme eligibility.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 7 ================= -->
    <div class="slide-section" id="slide-7">
      <div class="slide-badge">Slide 7 of 8 &bull; Roadmap & Market Viability</div>
      <h2 class="slide-title">Roadmap, Implementation & Market Viability</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_7.png" alt="Slide 7: Roadmap & Market Viability" loading="lazy">
      </div>

      <div class="slide-content-grid">
        <div class="slide-point-card" style="border-left: 3px solid var(--google-green);">
          <h4><i class="fas fa-check-circle" style="color: var(--google-green);"></i> Current Status (Phase 1 &bull; Live Today)</h4>
          <p>Production MVP running live on Cloud Run with both Assistant and Dual-Leg Translated Calls accessible via +91 7948504917.</p>
        </div>
        <div class="slide-point-card" style="border-left: 3px solid var(--google-blue);">
          <h4><i class="fas fa-sms" style="color: var(--google-blue);"></i> Near-Term Roadmap (Phase 2 &bull; SMS AI)</h4>
          <p>Independent 2-way SMS query answering and automated post-call SMS transcripts/summaries in recipient's native script.</p>
        </div>
        <div class="slide-point-card" style="border-left: 3px solid var(--google-yellow);">
          <h4><i class="fas fa-mobile-alt" style="color: #b06000;"></i> Expansion (Phase 3 &bull; Android App)</h4>
          <p>Flutter companion app for smartphone users to sync contacts, view live call transcripts, and call feature phones seamlessly.</p>
        </div>
        <div class="slide-point-card" style="border-left: 3px solid var(--google-red);">
          <h4><i class="fas fa-chart-line" style="color: var(--google-red);"></i> Market Viability & B2B/B2G Monetization</h4>
          <p>Massive TAM across 500M+ rural users, 63M+ MSMEs, enterprise call-center automation, and government citizen helpline modernization.</p>
        </div>
      </div>
    </div>

    <!-- ================= SLIDE 8 ================= -->
    <div class="slide-section" id="slide-8">
      <div class="slide-badge">Slide 8 of 8 &bull; Vision & Closing</div>
      <h2 class="slide-title">The Next Billion Users & AI Inclusion</h2>
      
      <div class="slide-img-container">
        <img src="images/slides/slide_8.png" alt="Slide 8: Closing Vision" loading="lazy">
      </div>

      <div style="background: var(--bg-surface); border-radius: var(--radius-md); padding: 24px; text-align: center;">
        <h3 style="font-size: 1.4rem; font-weight: 800; color: var(--google-blue); margin-bottom: 12px;">
          "Empowering the Unconnected 500 Million with Google Gemini"
        </h3>
        <p style="font-size: 1rem; color: var(--text-secondary); max-width: 780px; margin: 0 auto 20px; line-height: 1.6;">
          Ph2AI proves that state-of-the-art generative AI doesn't need a ₹20,000 smartphone or a high-speed fiber connection. With just an ordinary phone call, every farmer, trader, student, and citizen can converse with Google's most powerful AI models in their mother tongue.
        </p>
        <div style="display: flex; justify-content: center; gap: 14px; flex-wrap: wrap;">
          <a href="tel:+917948504917" class="btn btn-primary"><i class="fas fa-phone-alt"></i> Call +91 7948504917</a>
          <a href="pitch-deck.pdf" target="_blank" class="btn btn-outline"><i class="fas fa-download"></i> Download PDF (450 KB)</a>
          <a href="index.html#audio-demos" class="btn btn-outline"><i class="fas fa-headphones"></i> Listen to Audio Demos</a>
        </div>
      </div>
    </div>

  </section>

  <!-- Footer -->
  <footer>
    <div class="footer-grid">
      <div class="footer-col">
        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
          <div class="logo-icon" style="width: 32px; height: 32px; font-size: 1rem;"><i class="fas fa-phone-alt"></i></div>
          <span style="font-size: 1.2rem; font-weight: 800; color: var(--text);">Ph2AI</span>
        </div>
        <p style="font-size: 0.88rem; line-height: 1.6; margin-bottom: 14px;">
          Submitted to the Google DeepMind &times; Google Cloud Startup Buildathon India 2026 by <strong>Naimish Kathrani</strong>.
        </p>
      </div>

      <div class="footer-col">
        <h4>Navigation</h4>
        <ul>
          <li><a href="index.html">Home</a></li>
          <li><a href="index.html#audio-demos">Call Recordings</a></li>
          <li><a href="index.html#test-guide">Live Dialing Guide</a></li>
          <li><a href="index.html#architecture">Architecture</a></li>
        </ul>
      </div>

      <div class="footer-col">
        <h4>Deck Downloads</h4>
        <ul>
          <li><a href="pitch-deck.pdf" target="_blank"><i class="fas fa-file-pdf"></i> Clean Deck PDF (450 KB)</a></li>
          <li><a href="pitch-deck.pptx"><i class="fas fa-file-powerpoint"></i> Official Slides (.pptx)</a></li>
        </ul>
      </div>

      <div class="footer-col">
        <h4>Founder Contact</h4>
        <p style="font-size: 0.85rem; line-height: 1.5;">
          <strong>Naimish Kathrani</strong><br>
          Solo Founder &bull; Ahmedabad, Gujarat<br>
          Exophone: <a href="tel:+917948504917" style="color: var(--google-blue); font-weight: 700;">+91 7948504917</a>
        </p>
      </div>
    </div>

    <div class="footer-bottom">
      <div>&copy; 2026 Ph2AI. Google DeepMind &times; Google Cloud Startup Buildathon India 2026.</div>
      <div>Hosted on Hostinger &bull; Subdomain: ph2ai.shreejientserv.in</div>
    </div>
  </footer>

</body>
</html>"""
    with open(HTML_SUBMISSION_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Generated {HTML_SUBMISSION_PATH}")


if __name__ == "__main__":
    generate_index_html()
    generate_submission_html()
    print("Website generation complete.")
