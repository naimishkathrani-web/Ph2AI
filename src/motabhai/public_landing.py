"""Judge-facing landing page for telephony-first Ph2AI deployments."""

from __future__ import annotations

import os

EXOTEL_E164 = "+917948504917"
EXOTEL_DISPLAY = "+91 79485 04917"
PUBLIC_PORTAL = "https://ph2ai.shreejientserv.in"


def landing_html() -> str:
    dial = os.getenv("PH2AI_EXOTEL_NUMBER", EXOTEL_E164).strip() or EXOTEL_E164
    display = os.getenv("PH2AI_EXOTEL_DISPLAY", EXOTEL_DISPLAY).strip() or EXOTEL_DISPLAY
    portal = os.getenv("PH2AI_PUBLIC_PORTAL", PUBLIC_PORTAL).strip() or PUBLIC_PORTAL
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Ph2AI is a telephony-first voice AI prototype. Dial {display} to experience it. Live portal: {portal}">
  <title>Ph2AI · Telephony-first Voice AI</title>
  <style>
    :root {{
      --bg: #071018;
      --panel: #0f1c2c;
      --text: #f4f8ff;
      --muted: #9db0c7;
      --cyan: #2de2d1;
      --blue: #42b8ff;
      --line: #243447;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: "Segoe UI", system-ui, sans-serif;
      color: var(--text);
      background:
        radial-gradient(ellipse at 20% 0%, #12324a 0%, transparent 45%),
        radial-gradient(ellipse at 90% 20%, #1a2740 0%, transparent 40%),
        var(--bg);
      display: grid;
      place-items: center;
      padding: 28px 16px;
    }}
    main {{
      width: min(720px, 100%);
      background: color-mix(in srgb, var(--panel) 92%, black);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 34px 30px 28px;
      box-shadow: 0 24px 80px #0008;
    }}
    .eyebrow {{
      font-size: 12px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--cyan);
      margin: 0 0 14px;
    }}
    h1 {{
      margin: 0 0 12px;
      font-size: clamp(1.8rem, 4vw, 2.5rem);
      line-height: 1.1;
      letter-spacing: -0.03em;
    }}
    p {{ color: var(--muted); line-height: 1.55; margin: 0 0 14px; }}
    .call-box {{
      margin: 22px 0;
      padding: 18px 18px 16px;
      border-radius: 16px;
      border: 1px solid color-mix(in srgb, var(--cyan) 55%, transparent);
      background: linear-gradient(135deg, #102536, #0d1a27);
    }}
    .call-label {{
      font-size: 11px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--cyan);
      margin-bottom: 6px;
    }}
    .dial {{
      display: inline-block;
      font-size: clamp(1.8rem, 5vw, 2.4rem);
      font-weight: 700;
      letter-spacing: -0.03em;
      color: var(--text);
      text-decoration: none;
      margin: 4px 0 8px;
    }}
    .dial:hover {{ color: var(--cyan); }}
    .steps {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }}
    .steps span {{
      border: 1px solid #ffffff22;
      border-radius: 999px;
      padding: 6px 10px;
      font-size: 11px;
      color: #d7e4f5;
    }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 8px;
    }}
    a.btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 12px 16px;
      border-radius: 999px;
      text-decoration: none;
      font-weight: 600;
      font-size: 14px;
    }}
    a.btn-primary {{ background: var(--cyan); color: #041018; }}
    a.btn-ghost {{ border: 1px solid #ffffff33; color: var(--text); }}
    .note {{
      margin-top: 18px;
      font-size: 12px;
      color: #7f91a8;
      border-top: 1px solid var(--line);
      padding-top: 14px;
    }}
    code {{ color: var(--blue); }}
  </style>
</head>
<body>
  <main>
    <p class="eyebrow">Wispr Bharat · telephony-first service</p>
    <h1>Ph2AI has no screen UI. The phone call is the product.</h1>
    <p>
      This container exposes health checks for automated review and a public
      briefing page for judges. Docker alone cannot receive phone calls —
      a live number from a telephony provider (Exotel, Twilio, or similar)
      is required. For this submission, dial the number below; you do not
      need to buy your own line. The website is informational only.
    </p>
    <div class="call-box">
      <div class="call-label">To experience the prototype, please dial</div>
      <a class="dial" href="tel:{dial}">{display}</a>
      <p style="margin:0;font-size:14px;color:#d5e1f0;">
        Accept the call, then follow the spoken prompts (Exotel India line).
      </p>
      <div class="steps">
        <span>1 · Voice Assist</span>
        <span>2 · Translated Call</span>
        <span>3 · Siebel CRM Sales</span>
        <span>4 · Vodacom Care</span>
      </div>
    </div>
    <div class="actions">
      <a class="btn btn-primary" href="{portal}" target="_blank" rel="noopener noreferrer">
        Open ph2ai.shreejientserv.in
      </a>
      <a class="btn btn-ghost" href="tel:{dial}">Call {display}</a>
      <a class="btn btn-ghost" href="/health">Health check</a>
    </div>
    <p class="note">
      Live briefing portal: <a href="{portal}" style="color:var(--cyan)">{portal}</a><br>
      Service: <code>Ph2AI</code> · endpoints <code>/</code>, <code>/health</code>, <code>/readiness</code>
    </p>
  </main>
</body>
</html>
"""
