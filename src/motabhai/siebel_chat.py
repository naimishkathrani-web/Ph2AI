"""Gemini-powered Siebel CRM Chat Router and Interactive Web UI for Ph2AI.

Provides:
1. Core conversational agent (process_chat_message) mapping natural language to Siebel REST calls.
2. Web Chat UI HTML.
3. Standalone HTTP handler and FastAPI APIRouter compatibility.
"""
from __future__ import annotations

import datetime
import json
import logging
import re
from typing import Any, Dict, List, Optional

from motabhai.siebel import SiebelClient, SiebelConfig, SiebelRestError
from motabhai.siebel_personas import PERSONAS, display_for_login, get_persona, resolve_login_from_text
from motabhai.siebel_tools import execute_siebel_tool
from motabhai.siebel_contact_flow import (
    clear_draft as clear_contact_draft,
    has_draft as has_contact_draft,
    is_contact_intent,
    is_switch_away_intent,
    process_contact_message,
)
from motabhai.siebel_curriculum import format_agenda_reply, match_agenda
from motabhai.siebel_o2c_flow import (
    has_draft as has_o2c_draft,
    is_o2c_intent,
    process_o2c_message,
)

logger = logging.getLogger(__name__)
client = SiebelClient()
DEFAULT_USER = "TRAINEE10"

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Ph2AI & Siebel CRM — Gemini AI Assistant</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Google+Sans:wght@400;500;700&family=Roboto+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0f172a;
      --surface: #1e293b;
      --surface-border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --primary: #38bdf8;
      --primary-gradient: linear-gradient(135deg, #38bdf8 0%, #818cf8 100%);
      --accent: #10b981;
      --danger: #ef4444;
      --card-bg: #1e293b;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Google Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }
    header {
      background: rgba(30, 41, 59, 0.85);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--surface-border);
      padding: 14px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      z-index: 10;
    }
    .logo {
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 1.25rem;
      font-weight: 700;
      background: var(--primary-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .user-badge {
      display: flex;
      align-items: center;
      gap: 8px;
      background: #0f172a;
      border: 1px solid var(--surface-border);
      padding: 6px 14px;
      border-radius: 20px;
      font-size: 0.85rem;
      font-weight: 500;
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--accent);
      box-shadow: 0 0 8px var(--accent);
    }
    .main-container {
      flex: 1;
      display: flex;
      overflow: hidden;
      max-width: 1280px;
      width: 100%;
      margin: 0 auto;
    }
    .sidebar {
      width: 330px;
      border-right: 1px solid var(--surface-border);
      background: rgba(30, 41, 59, 0.4);
      padding: 20px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .sidebar h3 {
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--text-muted);
      margin-bottom: 8px;
    }
    .quick-pill {
      background: var(--surface);
      border: 1px solid var(--surface-border);
      color: var(--text);
      padding: 10px 14px;
      border-radius: 10px;
      cursor: pointer;
      font-size: 0.85rem;
      text-align: left;
      transition: all 0.2s;
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .quick-pill:hover {
      border-color: var(--primary);
      background: rgba(56, 189, 248, 0.1);
      transform: translateY(-1px);
    }
    .chat-area {
      flex: 1;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      background: radial-gradient(circle at 50% 0%, rgba(56, 189, 248, 0.05) 0%, transparent 60%);
    }
    .messages-container {
      flex: 1;
      overflow-y: auto;
      padding: 24px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }
    .msg {
      display: flex;
      gap: 14px;
      max-width: 82%;
    }
    .msg.user {
      align-self: flex-end;
      flex-direction: row-reverse;
    }
    .msg.ai {
      align-self: flex-start;
    }
    .avatar {
      width: 36px;
      height: 36px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 0.85rem;
      font-weight: 700;
      flex-shrink: 0;
    }
    .avatar.ai {
      background: var(--primary-gradient);
      color: #0f172a;
    }
    .avatar.user {
      background: #475569;
      color: #fff;
    }
    .bubble {
      background: var(--surface);
      border: 1px solid var(--surface-border);
      padding: 14px 18px;
      border-radius: 14px;
      font-size: 0.92rem;
      line-height: 1.5;
    }
    .msg.user .bubble {
      background: #2563eb;
      border-color: #3b82f6;
      color: white;
    }
    .bubble p { margin-bottom: 8px; }
    .bubble p:last-child { margin-bottom: 0; }
    .bubble ul { margin-left: 20px; margin-top: 6px; }
    .bubble code {
      background: rgba(0, 0, 0, 0.3);
      padding: 2px 6px;
      border-radius: 4px;
      font-family: 'Roboto Mono', monospace;
      font-size: 0.85rem;
      color: #38bdf8;
    }
    .input-bar {
      padding: 18px 24px;
      background: rgba(30, 41, 59, 0.85);
      backdrop-filter: blur(12px);
      border-top: 1px solid var(--surface-border);
      display: flex;
      gap: 12px;
    }
    .input-bar input {
      flex: 1;
      background: var(--bg);
      border: 1px solid var(--surface-border);
      color: var(--text);
      padding: 14px 20px;
      border-radius: 12px;
      font-size: 0.95rem;
      outline: none;
      transition: border-color 0.2s;
    }
    .input-bar input:focus {
      border-color: var(--primary);
    }
    .input-bar button {
      background: var(--primary-gradient);
      border: none;
      color: #0f172a;
      font-weight: 700;
      padding: 0 24px;
      border-radius: 12px;
      cursor: pointer;
      font-size: 0.95rem;
      transition: opacity 0.2s;
    }
    .input-bar button:hover {
      opacity: 0.9;
    }
  </style>
</head>
<body>
  <header>
    <div class="logo">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/>
      </svg>
      Ph2AI & Siebel CRM Assistant
    </div>
    <div class="user-badge">
      <div class="status-dot"></div>
      Active: <strong id="activeUserLabel">Vodacomm Employee SalesRep Ronny</strong>
    </div>
  </header>

  <div class="main-container">
    <div class="sidebar">
      <div>
        <h3>Switch Persona (Options 3–5)</h3>
        <div style="display: flex; flex-direction: column; gap: 8px;">
          <button class="quick-pill" onclick="sendPrompt('Act as Vodacomm Employee SalesRep Ronny')">
            <span>👤</span> Option 3 — SalesRep Ronny
          </button>
          <button class="quick-pill" onclick="sendPrompt('Act as Vodacomm Employee Customer Care Rep John')">
            <span>👤</span> Option 4 — Care Rep John
          </button>
          <button class="quick-pill" onclick="sendPrompt('Act as Vodacomm Customer')">
            <span>📞</span> Option 5 — Vodacomm Customer
          </button>
        </div>
      </div>

      <div>
        <h3>Data Inquiries (REST)</h3>
        <div style="display: flex; flex-direction: column; gap: 8px;">
          <button class="quick-pill" onclick="sendPrompt('Show my accounts')">
            <span>🏢</span> Show My Accounts
          </button>
          <button class="quick-pill" onclick="sendPrompt('Pull contacts under account Alpha Telecom Ph2AI Demo')">
            <span>👥</span> Pull Contacts under Alpha
          </button>
          <button class="quick-pill" onclick="sendPrompt('Pull service requests under account Alpha Telecom Ph2AI Demo')">
            <span>🎫</span> Pull SRs under Alpha
          </button>
          <button class="quick-pill" onclick="sendPrompt('Show my assets under Alpha Telecom Ph2AI Demo')">
            <span>📦</span> Show Assets under Alpha
          </button>
        </div>
      </div>

      <div>
        <h3>Option 5: Customer Self-Service</h3>
        <div style="display: flex; flex-direction: column; gap: 8px;">
          <button class="quick-pill" onclick="sendPrompt('I am Naimish (+919876543210), I have a billing issue with my fiber connection')">
            <span>📞</span> Customer Billing Complaint
          </button>
          <button class="quick-pill" onclick="sendPrompt('I am Naimish (+919876543210), my broadband fiber is down')">
            <span>⚠️</span> Broadband Outage Complaint
          </button>
          <button class="quick-pill" onclick="sendPrompt('I am Naimish (+919876543210), please modify my broadband asset to upgrade speed')">
            <span>🔧</span> Asset Modify Request
          </button>
        </div>
      </div>

      <div>
        <h3>Security & Visibility Demo</h3>
        <div style="display: flex; flex-direction: column; gap: 8px;">
          <button class="quick-pill" onclick="sendPrompt('Update account Alpha Telecom Ph2AI Demo description to testing security boundary')">
            <span>🔒</span> Test Update Permission Boundary
          </button>
        </div>
      </div>
    </div>

    <div class="chat-area">
      <div class="messages-container" id="chatBox">
        <div class="msg ai">
          <div class="avatar ai">AI</div>
          <div class="bubble">
            <p><strong>Welcome to Ph2AI Siebel CRM Voice & Chat Assistant!</strong></p>
            <p>Live Oracle Siebel REST with position visibility. Use named personas:</p>
            <ul>
              <li><strong>Option 3 — SalesRep Ronny</strong>: West sales data you own/create.</li>
              <li><strong>Option 4 — Care Rep John</strong>: Care data; cannot update Ronny’s sales accounts.</li>
              <li><strong>Option 5 — Vodacomm Customer</strong>: Self-service SR + asset modify via service account.</li>
            </ul>
          </div>
        </div>
      </div>

      <div class="input-bar">
        <input type="text" id="userInput" placeholder="Ask Gemini (e.g. 'show my accounts' or 'act as Care Rep John')..." onkeypress="if(event.key === 'Enter') handleSend()">
        <button onclick="handleSend()">Send</button>
      </div>
    </div>
  </div>

  <script>
    let activeUser = 'TRAINEE10';
    const personaLabels = {
      'TRAINEE10': 'Vodacomm Employee SalesRep Ronny',
      'TRAINEE11': 'Vodacomm Employee Customer Care Rep John',
      'TRAINEE12': 'Vodacomm Customer'
    };

    function appendMessage(sender, text) {
      const box = document.getElementById('chatBox');
      const msg = document.createElement('div');
      msg.className = 'msg ' + sender;
      
      const avatar = document.createElement('div');
      avatar.className = 'avatar ' + sender;
      avatar.innerText = sender === 'ai' ? 'AI' : 'You';
      
      const bubble = document.createElement('div');
      bubble.className = 'bubble';
      
      // Markdown formatting
      let str = (text || '').replace(/\\n/g, '\n');
      let lines = str.split('\\n');
      let formatted = lines.map(line => {
        let codeTokens = [];
        line = line.replace(/`([^`]+)`/g, (_, code) => {
          codeTokens.push('<code>' + code + '</code>');
          return '___CODE_TOKEN_' + (codeTokens.length - 1) + '___';
        });
        line = line.replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>');
        line = line.replace(/\\*([^*]+)\\*/g, '<em>$1</em>');
        line = line.replace(/___CODE_TOKEN_(\\d+)___/g, (_, idx) => codeTokens[Number(idx)]);
        return line;
      }).join('<br>');
        
      bubble.innerHTML = formatted;
      
      msg.appendChild(avatar);
      msg.appendChild(bubble);
      box.appendChild(msg);
      box.scrollTop = box.scrollHeight;
    }

    function setActiveLabel(user) {
      activeUser = user;
      document.getElementById('activeUserLabel').innerText = personaLabels[user] || user;
    }

    async function sendPrompt(text) {
      appendMessage('user', text);
      try {
        const endpoint = window.location.pathname.startsWith('/siebel') ? '/siebel/api/chat' : '/api/chat';
        const res = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: text, current_user: activeUser, customer_phone: '+919876543210' })
        });
        const data = await res.json();
        if (data.active_user) {
          setActiveLabel(data.active_user);
        }
        appendMessage('ai', data.reply);
      } catch (err) {
        appendMessage('ai', 'Error connecting to Ph2AI Siebel backend: ' + err.message);
      }
    }

    function handleSend() {
      const input = document.getElementById('userInput');
      const val = input.value.trim();
      if (!val) return;
      input.value = '';
      sendPrompt(val);
    }
  </script>
</body>
</html>
"""


def process_chat_message(
    message: str,
    current_user: str = DEFAULT_USER,
    customer_phone: Optional[str] = "+919876543210",
) -> Dict[str, Any]:
    """Pure Python conversational intent parser and Siebel REST executor."""
    raw = message.strip()
    msg = raw.lower()
    user = (current_user or DEFAULT_USER).upper()
    if user not in PERSONAS and user.startswith("TRAINEE"):
        # Allow other trainee logins; named demo personas preferred
        pass
    elif user not in PERSONAS:
        user = DEFAULT_USER

    # 1. Switch persona / login (names or TRAINEE10/11/12)
    if any(k in msg for k in ("connect", "act as", "switch to", "login as")):
        resolved = resolve_login_from_text(msg)
        match_trainee = re.search(r"(?:with|as)\s+(trainee\d{2})", msg)
        if not resolved and match_trainee:
            resolved = match_trainee.group(1).upper()
        if resolved:
            persona = get_persona(resolved)
            try:
                from motabhai.siebel_session import build_welcome_greeting

                greet = build_welcome_greeting(persona["login"], mode="demo")
                return {
                    "reply": greet["greeting"],
                    "active_user": persona["login"],
                    "active_persona": persona["role_title"],
                    "action_taken": "switch_user",
                    "open_opportunities": greet.get("open_opportunities"),
                    "orders_in_progress": greet.get("orders_in_progress"),
                }
            except Exception:
                return {
                    "reply": f"Welcome to Siebel AI assistant, Mr. {persona['display_name'].split()[0]}. How may I help you today?",
                    "active_user": persona["login"],
                    "active_persona": persona["role_title"],
                    "action_taken": "switch_user",
                }

    # 2. Option 5 / customer self-service (TRAINEE12 service account)
    # Only for explicit customer complaints / modify requests — not employee "show assets".
    is_customer_session = user == "TRAINEE12"
    issue_words = (
        "billing",
        "bill",
        "broadband",
        "outage",
        "invoice",
        "internet",
        "wifi",
        "wi-fi",
        "fiber",
        "connection",
        "connectivity",
        "slow",
        "down",
        "not working",
        "can't connect",
        "cannot connect",
        "no signal",
        "service request",
        "raise a ticket",
        "open a ticket",
        "complaint",
        "issue",
        "problem",
        "help",
    )
    is_customer_complaint = any(
        k in msg
        for k in (
            "i am naimish",
            "billing issue",
            "broadband down",
            "fiber is down",
            "complaint",
            "overcharg",
            "internet",
            "connection issue",
            "having issues",
            "having a problem",
            "not working",
        )
    ) or (
        "naimish" in msg
        and any(k in msg for k in ("bill", "broadband", "fiber", "issue", "invoice", "internet"))
    )
    is_asset_modify = ("modify" in msg and "asset" in msg) or (
        "naimish" in msg and "upgrade" in msg
    ) or (
        is_customer_session
        and any(k in msg for k in ("upgrade", "modify my", "change my speed", "asset modify"))
    )
    if is_customer_complaint or is_asset_modify or (
        is_customer_session and any(k in msg for k in issue_words)
    ):
        service_user = "TRAINEE12"
        phone = customer_phone or "+919876543210"
        # Soft help / greeting-only should not create an SR
        if is_customer_session and re.fullmatch(
            r"(hi|hello|hey|help|help me|what can you do)[.!]?",
            msg.strip(),
        ):
            pass  # fall through to examples / other handlers
        elif is_asset_modify or ("modify" in msg and is_customer_session and "asset" in msg):
            result = execute_siebel_tool(
                "request_asset_modification",
                {
                    "account_name": "Alpha Telecom Ph2AI Demo",
                    "asset_name_or_id": "Broadband fiber asset",
                    "modification_request": raw,
                    "phone_number": phone,
                },
                username=service_user,
                password=service_user,
                default_phone=phone,
            )
            return {
                "reply": (
                    f"**Vodacomm Customer self-service**\n\n{result.get('summary')}\n\n"
                    "Asset change requests are logged as Service Requests under your account for fulfillment."
                ),
                "active_user": service_user,
                "active_persona": display_for_login(service_user),
                "action_taken": "asset_modify_request",
                "data": result,
            }
        elif is_customer_complaint or (
            is_customer_session
            and any(
                k in msg
                for k in (
                    "billing",
                    "bill",
                    "broadband",
                    "outage",
                    "invoice",
                    "internet",
                    "wifi",
                    "fiber",
                    "connection",
                    "connectivity",
                    "slow",
                    "down",
                    "not working",
                    "issue",
                    "problem",
                    "complaint",
                    "ticket",
                    "service request",
                )
            )
        ):
            if "billing" in msg or "bill" in msg or "overcharg" in msg or "invoice" in msg:
                abstract = "Customer disputed monthly broadband charges"
                summary_desc = (
                    f"Inbound Phone Call received on {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} "
                    f"from {phone}. Customer reported billing dispute on high-speed fiber broadband. "
                    "Requested callback from Billing Team regarding usage vs billing overage."
                )
            else:
                abstract = "Fiber Broadband Connectivity Disruption"
                summary_desc = (
                    f"Inbound Phone Call received on {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} "
                    f"from {phone}. Customer reported: {raw[:240]}. Dispatched to Network Operations."
                )

            result = execute_siebel_tool(
                "create_service_request",
                {
                    "abstract": abstract,
                    "description": summary_desc,
                    "phone_number": phone,
                },
                username=service_user,
                password=service_user,
                default_phone=phone,
            )
            lookup = execute_siebel_tool(
                "lookup_customer_by_phone",
                {"phone_number": phone},
                username=service_user,
                password=service_user,
                default_phone=phone,
            )
            customer_name = (lookup.get("customer") or {}).get("full_name") or "Mr. Naimish"
            account_name = (lookup.get("customer") or {}).get("account_name") or "Alpha Telecom"
            sr_num = result.get("sr_number") or "pending"
            if not result.get("ok"):
                return {
                    "reply": f"Welcome to Vodacomm, {customer_name}. We encountered an issue logging your request: {result.get('summary')}",
                    "active_user": service_user,
                    "active_persona": display_for_login(service_user),
                    "action_taken": "error",
                }
            reply = (
                f"**Welcome to Vodacomm, {customer_name}!**\n\n"
                f"*(Plays 3 seconds of comfort chime while checking Siebel account...)*\n\n"
                f"I found your account for **{account_name}**. "
                f"I have logged high-priority **Service Request #{sr_num}** and our team will connect within 24–48 hours.\n\n"
                f"- **Ticket Number**: `{sr_num}`\n"
                f"- **Account**: {account_name}\n"
                f"- **Status**: Open (Priority: High)\n"
                f"- **Channel**: Option 5 self-service (service account)\n"
                f"- **Call Timestamp**: {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                f"Is there anything else I can assist you with today, {customer_name}?"
            )
            return {
                "reply": reply,
                "active_user": service_user,
                "active_persona": display_for_login(service_user),
                "action_taken": "customer_complaint_sr_created",
                "audio_effect": "music",
                "data": result,
            }

    persona_label = display_for_login(user) if user in PERSONAS else user

    # 2b. Create Contact / continue contact draft (employees + lab-style create)
    # Must run BEFORE the broad "contact" query matcher below.
    # Stale drafts must not swallow product / O2C / other asks (empty reply bug).
    if user != "TRAINEE12" and has_contact_draft(user) and is_switch_away_intent(raw) and not is_contact_intent(raw):
        clear_contact_draft(user)
    elif user != "TRAINEE12" and (has_contact_draft(user) or is_contact_intent(raw)):
        try:
            result = process_contact_message(raw, user)
            if result.get("switch_away"):
                clear_contact_draft(user)
                # Fall through to product / O2C / other demo intents
            else:
                result.setdefault("active_user", user)
                result.setdefault("active_persona", persona_label)
                result.setdefault("mode", "demo")
                result.setdefault("engine", "contact-assistant")
                return result
        except SiebelRestError as e:
            return {
                "reply": (
                    f"**{persona_label}**\n\n"
                    f"{e.explanation}\n\n"
                    "Siebel REST timed out or refused the call. Say **Help me create a contact** to retry."
                ),
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "contact_error",
            }
        except Exception as e:
            logger.exception("Demo contact assistant failed")
            return {
                "reply": (
                    f"**{persona_label}**\n\n"
                    f"Contact assistant error: `{e}`.\n"
                    "Say **Help me create a contact** to try again."
                ),
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "contact_error",
            }

    if msg.strip() in {"try again", "retry", "again"}:
        return {
            "reply": (
                f"**{persona_label}**\n\n"
                "Retry what you need explicitly, for example:\n"
                "- `Help me create a contact`\n"
                "- `Help me create a product`\n"
                "- `Opportunity to Quote to Order to Asset`\n"
                "- `Show my accounts`\n"
                "- `I am having issues with my internet` *(Opt 5)*"
            ),
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "retry_hint",
        }

    # 2c. Opportunity → Quote → Order → Asset (same live coach as Trainee Lab)
    if has_o2c_draft(user) or is_o2c_intent(raw):
        try:
            result = process_o2c_message(raw, user)
            result.setdefault("active_user", user)
            result.setdefault("active_persona", persona_label)
            result.setdefault("mode", "demo")
            result.setdefault("engine", "o2c-assistant")
            return result
        except Exception as e:
            logger.exception("Demo O2C assistant failed")
            return {
                "reply": f"**{persona_label}**\n\nOpportunity→Asset assistant error: `{e}`. Say `cancel` and retry.",
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "o2c_error",
                "engine": "o2c-assistant",
            }

    # 2d. Update Account BEFORE curriculum — account names may contain "Ph2AI" etc.
    # Accept "Update account Alpha ... description to X" OR chip-style "Update Alpha ... description ..."
    if "update" in msg and ("description" in msg or "account" in msg) and (
        "account" in msg or "alpha" in msg or "coral" in msg
    ):
        target = "Alpha Telecom Ph2AI Demo"
        new_desc = "Testing security boundary"
        m = re.search(
            r"update\s+(?:account\s+)?['\"]?([\w\s-]+?)['\"]?\s+description(?:\s+to)?\s+['\"]?([\w\s\.,-]+)['\"]?$",
            msg,
        )
        if m:
            target = m.group(1).strip()
            if "alpha" in target.lower():
                target = "Alpha Telecom Ph2AI Demo"
            elif "coral" in target.lower():
                target = "Coral Coast Hotels"
            new_desc = m.group(2).strip()
        elif "alpha" in msg:
            target = "Alpha Telecom Ph2AI Demo"
        elif "coral" in msg:
            target = "Coral Coast Hotels"

        result = execute_siebel_tool(
            "update_account_description",
            {"account_name": target, "description": new_desc},
            username=user,
            password=user,
        )
        if not result.get("ok"):
            summary = result.get("summary") or "Update was blocked by Siebel."
            code = result.get("siebel_code") or ""
            if "SBL-APS-00802" in summary or code == "SBL-APS-00802":
                return {
                    "reply": (
                        f"**Siebel could not save the Account update right now** (`SBL-APS-00802`).\n\n"
                        "This is usually a temporary write/workspace lock on the server — not the Options 3/4 "
                        "position-visibility lesson.\n\n"
                        f"**Try next:**\n"
                        f"1. Retry in a minute, or update **Description** in Call Center UI as `{user}`.\n"
                        f"2. For the visibility demo, switch to **Opt 4 · John** and try updating Alpha — "
                        f"a true denial looks like **SBL-DAT-00409 / Access Denied**.\n\n"
                        f"_Detail:_ {summary}"
                    ),
                    "active_user": user,
                    "active_persona": persona_label,
                    "action_taken": "write_blocked",
                    "data": result,
                }
            return {
                "reply": (
                    f"**Siebel Security Policy Enforced for {persona_label}:**\n\n"
                    f"{summary}\n\n"
                    "SalesRep Ronny owns West sales accounts; Care Rep John cannot update them, and vice versa for care-owned data."
                ),
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "permission_denied",
                "data": result,
            }
        return {
            "reply": f"**{result.get('summary')}**\n\nUpdated Description: *\"{new_desc}\"*",
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "update_account",
            "data": result,
        }

    # 2e. Product / marketing curriculum (classroom coach — same agendas as Lab)
    agenda = match_agenda(raw)
    if agenda and agenda not in ("add_contact", "o2c", "opportunity_to_asset", "commercial_spine"):
        return {
            "reply": format_agenda_reply(agenda, trainee=user),
            "active_user": user,
            "active_persona": persona_label,
            "mode": "demo",
            "engine": "curriculum",
            "agenda": agenda,
            "action_taken": "curriculum_coach",
        }

    # 3. Assets under account
    if re.search(r"\bassets?\b", msg) and not is_o2c_intent(raw):
        target_acct = "Alpha Telecom Ph2AI Demo"
        if "alpha" not in msg:
            m = re.search(r"(?:under|for|in)(?:\s+account)?\s+['\"]?([\w\s-]+?)['\"]?$", msg)
            if m:
                target_acct = m.group(1).strip()
        result = execute_siebel_tool(
            "query_assets",
            {"account_name": target_acct},
            username=user,
            password=user,
        )
        return {
            "reply": f"**{persona_label}**\n\n{result.get('summary')}",
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "query_assets",
            "records": result.get("items") or [],
        }

    # 4. Pull contacts under account (query only — not "create contact")
    if re.search(r"\b(pull|show|list|get|find)\b.*\bcontacts?\b", msg) or (
        "contacts" in msg and "create" not in msg
    ):
        target_acct = "Alpha Telecom Ph2AI Demo"
        m = re.search(r"(?:under|for|in)(?:\s+account)?\s+['\"]?([\w\s-]+?)['\"]?$", msg)
        if m:
            extracted = m.group(1).strip()
            target_acct = "Alpha Telecom Ph2AI Demo" if "alpha" in extracted.lower() else extracted
        try:
            result = execute_siebel_tool(
                "query_contacts",
                {"account_name": target_acct},
                username=user,
                password=user,
            )
            return {
                "reply": f"**{persona_label}**\n\n{result.get('summary')}",
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "query_contacts",
                "records": result.get("items") or [],
            }
        except Exception as e:
            return {
                "reply": (
                    f"**{persona_label}**\n\n"
                    f"Could not load contacts right now (`{e}`). "
                    "Try again in a moment, or use **Show my accounts** first."
                ),
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "query_contacts_error",
            }

    # 5a. Create Service Request (employee) — before SR query matcher
    create_sr = re.search(
        r"(?:create|log|open|file)\s+(?:a\s+)?(?:service\s*request|sr|ticket)\b",
        msg,
    )
    if create_sr and user != "TRAINEE12":
        from motabhai.siebel_tools import _resolve_account_id

        target_acct = "Alpha Telecom Ph2AI Demo"
        if "coral" in msg:
            target_acct = "Coral Coast Hotels"
        elif "alpha" in msg:
            target_acct = "Alpha Telecom Ph2AI Demo"
        else:
            m = re.search(
                r"(?:for|under|on)\s+['\"]?([\w\s&-]+?)['\"]?(?:\s*:|\s+about|\s+regarding|$)",
                msg,
            )
            if m:
                extracted = m.group(1).strip()
                if "coral" in extracted.lower():
                    target_acct = "Coral Coast Hotels"
                elif "alpha" in extracted.lower():
                    target_acct = "Alpha Telecom Ph2AI Demo"
                else:
                    target_acct = extracted
        desc_m = re.search(r":\s*(.+)$", raw)
        description = (desc_m.group(1).strip() if desc_m else raw)[:500]
        abstract = description[:80] if description else "Ph2AI chat Service Request"
        account_id = _resolve_account_id(target_acct, user, user) or ""
        result = execute_siebel_tool(
            "create_service_request",
            {
                "abstract": abstract,
                "description": description,
                "account_id": account_id,
            },
            username=user,
            password=user,
        )
        if result.get("ok"):
            result["summary"] = (
                f"{result.get('summary')} Account: **{target_acct}**"
                + (f" (`{account_id}`)." if account_id else ".")
            )
        return {
            "reply": f"**{persona_label}**\n\n{result.get('summary')}",
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "create_service_request" if result.get("ok") else "create_sr_failed",
            "data": result,
        }

    # 5b. Pull service requests under account
    if any(
        k in msg
        for k in (
            "service request",
            "service requests",
            "ticket",
            "tickets",
            "srs under",
            "sr under",
        )
    ) or re.search(r"\bsrs?\b", msg):
        target_acct = "Alpha Telecom Ph2AI Demo"
        m = re.search(r"(?:under|for|in)(?:\s+account)?\s+['\"]?([\w\s-]+?)['\"]?$", msg)
        if m:
            extracted = m.group(1).strip()
            if "coral" in extracted.lower():
                target_acct = "Coral Coast Hotels"
            elif "alpha" in extracted.lower():
                target_acct = "Alpha Telecom Ph2AI Demo"
            else:
                target_acct = extracted
        result = execute_siebel_tool(
            "query_service_requests",
            {"account_name": target_acct},
            username=user,
            password=user,
        )
        return {
            "reply": f"**{persona_label}**\n\n{result.get('summary')}",
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "query_service_requests",
            "records": result.get("items") or [],
        }

    # 6. Query / list all accounts (live position visibility)
    if any(k in msg for k in ("pull all accounts", "show accounts", "list accounts", "get accounts", "my accounts", "show my accounts")):
        result = execute_siebel_tool("query_accounts", {"page_size": 8}, username=user, password=user)
        territory = get_persona(user).get("territory", "your position") if user in PERSONAS else "your position"
        return {
            "reply": f"**Accounts visible to {persona_label}** ({territory}):\n\n{result.get('summary')}",
            "active_user": user,
            "active_persona": persona_label,
            "action_taken": "query_accounts",
            "records": result.get("items") or [],
        }

    # 7. Create Account
    match_create = re.search(r"create\s+account\s+['\"]?([\w\s-]+?)['\"]?(?:\s+in\s+([\w\s-]+))?$", msg)
    if match_create:
        name = match_create.group(1).strip()
        loc = (match_create.group(2) or "India").strip()
        try:
            created = client.create_account(
                name=name,
                location=loc,
                description=f"Created via Ph2AI conversational chat by {persona_label}.",
                username=user,
                password=user,
            )
            item = created.get("items", {})
            return {
                "reply": (
                    f"**Account successfully created in Siebel CRM by {persona_label}!**\n\n"
                    f"- **Account Name**: {item.get('Name', name)}\n"
                    f"- **Location**: {item.get('Location', loc)}\n"
                    f"- **ROW_ID**: `{item.get('Id')}`\n"
                    f"- **Primary Position Owner**: {persona_label}\n"
                    f"- **Organization**: {item.get('Primary Organization')}\n\n"
                    "Because you created this record, your position is on the Account Team."
                ),
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "create_account",
                "data": item,
            }
        except SiebelRestError as e:
            return {
                "reply": e.explanation,
                "active_user": user,
                "active_persona": persona_label,
                "action_taken": "error",
            }

    # General Fallback
    return {
        "reply": (
            f"Hello! You are connected as **{persona_label}**.\n\n"
            "Examples:\n"
            "- `Act as Vodacomm Employee SalesRep Ronny` *(Option 3)*\n"
            "- `Act as Vodacomm Employee Customer Care Rep John` *(Option 4)*\n"
            "- `Act as Vodacomm Customer` *(Option 5)*\n"
            "- `Help me create a contact`\n"
            "- `Help me create a product` / `Complex product`\n"
            "- `Opportunity → Quote → Order → Asset`\n"
            "- `Show my accounts`\n"
            "- `Pull contacts under account Alpha Telecom Ph2AI Demo`\n"
            "- `Update account Alpha Telecom Ph2AI Demo description to testing security boundary`\n"
            "- `I am having issues with my internet` *(Opt 5 SR)*\n"
            "- `I am Naimish (+919876543210), I have a billing issue`\n"
            "- `I am Naimish (+919876543210), please modify my broadband asset to upgrade speed`"
        ),
        "active_user": user,
        "active_persona": persona_label,
    }


# Optional FastAPI router support
try:
    from fastapi import APIRouter
    from fastapi import Query
    from fastapi.responses import HTMLResponse
    from pydantic import BaseModel, Field

    from motabhai.siebel_lab_agent import process_lab_message
    from motabhai.siebel_session import build_welcome_greeting

    class ChatRequest(BaseModel):
        message: str
        current_user: str = DEFAULT_USER
        customer_phone: Optional[str] = "+919876543210"
        session_id: Optional[str] = "default"
        mode: str = "demo"
        history: List[Dict[str, str]] = Field(default_factory=list)

    router = APIRouter(prefix="/siebel", tags=["siebel"])

    @router.post("/api/chat")
    async def chat_endpoint(req: ChatRequest):
        mode = (req.mode or "demo").lower().strip()
        if mode == "lab":
            return process_lab_message(
                req.message,
                current_user=req.current_user,
                history=req.history or [],
            )
        return process_chat_message(req.message, req.current_user, req.customer_phone)

    @router.get("/api/greeting")
    async def greeting_endpoint(
        user: str = Query(default=DEFAULT_USER),
        current_user: Optional[str] = Query(default=None),
        mode: str = Query(default="demo"),
    ):
        login = (current_user or user or DEFAULT_USER).strip()
        return build_welcome_greeting(login, mode=mode)

    @router.get("/chat", response_class=HTMLResponse)
    async def chat_ui():
        return HTMLResponse(content=HTML_PAGE)

except ImportError:
    router = None
