"""Trainee Lab Gemini text agent + curriculum fallback (no deletes)."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from motabhai.siebel_contact_flow import (
    clear_draft as clear_contact_draft,
    has_draft as has_contact_draft,
    is_contact_intent,
    is_switch_away_intent,
    process_contact_message,
)
from motabhai.siebel_o2c_flow import (
    has_draft as has_o2c_draft,
    is_o2c_intent,
    process_o2c_message,
)
from motabhai.siebel_curriculum import (
    answer_faq,
    format_agenda_reply,
    match_agenda,
    system_instruction_for_lab,
)
from motabhai.siebel_tools import (
    SIEBEL_FUNCTION_DECLARATIONS,
    execute_siebel_tool,
    tool_result_for_gemini,
)

logger = logging.getLogger(__name__)

_DELETE_RE = re.compile(r"\b(delete|remove|purge|drop)\b.+\b(account|contact|opportunity|quote|order|asset|product|campaign|record)s?\b", re.I)


def _lab_tool_declarations() -> List[Dict[str, Any]]:
    """Siebel tools for Lab plus create_account; never expose delete."""
    extra = [
        {
            "name": "create_account",
            "description": "Create a new Siebel Account for the authenticated trainee. Collect Name (required) and Location before calling.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "location": {"type": "STRING"},
                    "description": {"type": "STRING"},
                },
                "required": ["name"],
            },
        },
    ]
    # Dedupe by name
    names = {d["name"] for d in SIEBEL_FUNCTION_DECLARATIONS}
    decls = list(SIEBEL_FUNCTION_DECLARATIONS)
    for d in extra:
        if d["name"] not in names:
            decls.append(d)
    return decls


def _refuse_delete(message: str) -> Optional[str]:
    if _DELETE_RE.search(message or ""):
        return (
            "**Deletes are disabled in this chat.**\n\n"
            "Training policy: create / update / query only — so we do not wipe classmate or demo data by accident.\n"
            "To delete a record, use the Siebel UI with instructor guidance.\n\n"
            "I can help you **create** or **update** instead — what would you like to do?"
        )
    return None


def _fallback_lab_reply(message: str, login: str) -> Dict[str, Any]:
    refuse = _refuse_delete(message)
    if refuse:
        return {"reply": refuse, "active_user": login, "mode": "lab", "engine": "policy"}

    agenda = match_agenda(message)
    if agenda:
        return {
            "reply": format_agenda_reply(agenda, trainee=login),
            "active_user": login,
            "mode": "lab",
            "engine": "curriculum",
            "agenda": agenda,
        }

    faq = answer_faq(message, login)
    if faq:
        return {"reply": faq, "active_user": login, "mode": "lab", "engine": "curriculum"}

    lower = (message or "").lower()

    # Structured create: "Create account NAME location CITY description ..."
    m = re.search(
        r"create account\s+(.+?)(?:\s+location\s+(.+?))?(?:\s+description\s+(.+))?$",
        message or "",
        re.I,
    )
    if m and m.group(1) and "help me" not in lower:
        name = (m.group(1) or "").strip(" .")
        # Guard: bare "create account" / "create account please" → coach, don't POST
        if name.lower() in {"", "please", "now", "for me"} or name.lower().startswith("in siebel"):
            name = ""
        if name:
            location = (m.group(2) or "").strip(" .")
            description = (m.group(3) or f"Created via Trainee Lab by {login}").strip(" .")
            result = execute_siebel_tool(
                "create_account",
                {"name": name, "location": location, "description": description},
                username=login,
            )
            return {
                "reply": result.get("summary") or str(result),
                "active_user": login,
                "mode": "lab",
                "engine": "tools",
                "data": result,
            }

    if any(k in lower for k in ("create account", "new account", "help me create a new account", "help me create an account")):
        return {
            "reply": (
                f"**New Account** (as `{login}`)\n\n"
                "- **What:** Account is the company / site master in Siebel.\n"
                "- **Why:** Contacts, opportunities, quotes, orders, and assets hang off it.\n"
                "- **Need from you:** Account **Name** (required), **Location** (city), optional Description.\n"
                "- **Success:** Account appears under your login in Accounts.\n\n"
                "Reply with something like: `Create account Acme Fiber Labs location Pune description Day2 lab`."
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "curriculum",
        }

    # Keyword Siebel actions via tools even without Gemini
    if "show my account" in lower or lower.strip() in {"show accounts", "list accounts", "my accounts"}:
        result = execute_siebel_tool("query_accounts", {"page_size": 8}, username=login)
        return {
            "reply": result.get("summary") or "No accounts returned.",
            "active_user": login,
            "mode": "lab",
            "engine": "tools",
            "data": result,
        }

    return {
        "reply": (
            f"Hi — you are in **Trainee Lab** as `{login}`.\n\n"
            "How may I help you? Try a chip or ask things like:\n"
            "- Guide me through **marketing data setup** (why each step)\n"
            "- Help me create a **simple** vs **complex** product\n"
            "- Walk **Opportunity → Quote → Order → Asset**\n"
            "- **Create a new Account**\n"
            "- How is this **AI integrated with Siebel**?\n\n"
            "I explain *what / why / how in this classroom / success*, and I will not delete records."
        ),
        "active_user": login,
        "mode": "lab",
        "engine": "curriculum",
    }


def _gcloud_access_token() -> Optional[str]:
    """Use gcloud user login when Application Default Credentials are missing."""
    import subprocess
    from pathlib import Path

    candidates = [
        "gcloud",
        r"C:\Program Files (x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        r"C:\Program Files\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
    ]
    for exe in candidates:
        if exe != "gcloud" and not Path(exe).is_file():
            continue
        try:
            out = subprocess.check_output(
                [exe, "auth", "print-access-token"],
                stderr=subprocess.DEVNULL,
                timeout=20,
                text=True,
                shell=False,
            )
            token = (out or "").strip()
            if token:
                return token
        except Exception:
            continue
    return None


def _genai_client():
    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "motabhai-514305"
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "us").strip() or "us"
    from google import genai

    # Prefer ADC / metadata; if missing, inject gcloud user access token
    try:
        return genai.Client(enterprise=True, project=project, location=location), project, location
    except Exception:
        pass
    token = _gcloud_access_token()
    if token:
        client = genai.Client(
            enterprise=True,
            project=project,
            location=location,
            api_key=None,
        )
        # google-genai 3.x: set env for oauth if supported; else REST fallback below
        os.environ["GOOGLE_OAUTH_ACCESS_TOKEN"] = token
        return genai.Client(enterprise=True, project=project, location=location), project, location
    raise RuntimeError("No Google credentials (ADC or gcloud auth)")


def _vertex_rest_generate(message: str, login: str) -> Optional[str]:
    """Minimal Vertex generateContent via gcloud access token (no tool loop)."""
    import urllib.error
    import urllib.request

    token = _gcloud_access_token()
    if not token:
        return None
    project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "motabhai-514305"
    # Use a concrete region for Vertex REST
    loc = os.getenv("GOOGLE_VERTEX_LOCATION", "us-central1").strip() or "us-central1"
    model = os.getenv("GOOGLE_TEXT_MODEL", "").strip() or "gemini-3.5-flash"
    url = (
        f"https://{loc}-aiplatform.googleapis.com/v1/projects/{project}"
        f"/locations/{loc}/publishers/google/models/{model}:generateContent"
    )
    body = {
        "systemInstruction": {"parts": [{"text": system_instruction_for_lab(login)}]},
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1024},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        parts = (
            payload.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [])
        )
        texts = [p.get("text") for p in parts if p.get("text")]
        return "\n".join(texts).strip() or None
    except Exception as e:
        logger.warning("Vertex REST generate failed: %s", e)
        return None


def _run_gemini_lab(
    message: str,
    login: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    # Fast path when ADC missing: Vertex REST with gcloud user token
    try:
        from google.auth import default as google_auth_default

        google_auth_default()
    except Exception:
        rest_text = _vertex_rest_generate(message, login)
        if rest_text:
            return {
                "reply": rest_text,
                "active_user": login,
                "mode": "lab",
                "engine": "gemini-rest",
            }

    from google.genai import types

    client, project, location = _genai_client()
    model = os.getenv("GOOGLE_TEXT_MODEL", "").strip() or "gemini-3.5-flash"

    contents: List[Any] = []
    for turn in (history or [])[-12:]:
        role = "user" if turn.get("role") == "user" else "model"
        text = turn.get("text") or ""
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))

    def _norm_schema(params: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not params:
            return None
        out = json.loads(json.dumps(params))  # deep copy

        def walk(node: Any) -> Any:
            if isinstance(node, dict):
                if "type" in node and isinstance(node["type"], str):
                    node["type"] = node["type"].lower()
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
            return node

        return walk(out)

    tools = [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name=d["name"],
                    description=d.get("description"),
                    parameters=_norm_schema(d.get("parameters")),
                )
                for d in _lab_tool_declarations()
            ]
        )
    ]

    config = types.GenerateContentConfig(
        system_instruction=system_instruction_for_lab(login),
        tools=tools,
        temperature=0.4,
        max_output_tokens=2048,
    )

    # Tool loop (max 4 rounds)
    for _ in range(4):
        result = client.models.generate_content(
            model=model,
            contents=contents,
            config=config,
        )
        cand = (result.candidates or [None])[0]
        if not cand or not cand.content:
            break
        parts = cand.content.parts or []
        fn_calls = [p for p in parts if getattr(p, "function_call", None)]
        if not fn_calls:
            text = (result.text or "").strip()
            if not text:
                text = "I am ready — ask me to guide marketing setup, products, or create an account."
            return {
                "reply": text,
                "active_user": login,
                "mode": "lab",
                "engine": "gemini",
                "model": model,
                "project": project,
            }

        contents.append(cand.content)
        fn_response_parts = []
        for p in fn_calls:
            fc = p.function_call
            name = fc.name
            args = dict(fc.args or {})
            if name.lower().startswith("delete") or "delete" in name.lower():
                tool_out = {
                    "ok": False,
                    "summary": "Delete tools are disabled in Trainee Lab.",
                }
            else:
                tool_out = execute_siebel_tool(name, args, username=login)
            fn_response_parts.append(
                types.Part.from_function_response(
                    name=name,
                    response=tool_result_for_gemini(tool_out),
                )
            )
        contents.append(types.Content(role="user", parts=fn_response_parts))

    return _fallback_lab_reply(message, login)


def process_lab_message(
    message: str,
    current_user: str = "TRAINEE00",
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Entry point for Trainee Lab chat (Gemini when available, else curriculum/tools)."""
    login = (current_user or "TRAINEE00").upper().strip()
    if not re.match(r"^TRAINEE\d{2}$", login):
        login = "TRAINEE00"

    refuse = _refuse_delete(message)
    if refuse:
        return {"reply": refuse, "active_user": login, "mode": "lab", "engine": "policy"}

    # Contact/Lead: real assistant (ask required fields → duplicate check → save)
    # If a draft is open but the user clearly asks for another topic, leave contact flow.
    if has_contact_draft(login) and is_switch_away_intent(message) and not is_contact_intent(message):
        clear_contact_draft(login)
    elif has_contact_draft(login) or is_contact_intent(message):
        try:
            result = process_contact_message(message, login)
            if result.get("switch_away"):
                clear_contact_draft(login)
                # Fall through to O2C / curriculum / Gemini with the same message
            else:
                return result
        except Exception as e:
            logger.exception("Contact assistant failed")
            return {
                "reply": f"Contact assistant hit an error: `{e}`. Try again or say `cancel`.",
                "active_user": login,
                "mode": "lab",
                "engine": "contact-assistant",
            }

    # Opportunity → Quote → Order → Asset guided flow (before curriculum O2C dump)
    if has_o2c_draft(login) or is_o2c_intent(message):
        try:
            return process_o2c_message(message, login)
        except Exception as e:
            logger.exception("O2C assistant failed")
            return {
                "reply": f"Opportunity→Asset assistant hit an error: `{e}`. Say `cancel` and retry.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
            }

    # Curriculum agendas for marketing / products (O2C live flow handled above)
    agenda = match_agenda(message)
    if agenda and agenda not in ("add_contact", "o2c", "opportunity_to_asset", "commercial_spine"):
        return {
            "reply": format_agenda_reply(agenda, trainee=login),
            "active_user": login,
            "mode": "lab",
            "engine": "curriculum",
            "agenda": agenda,
        }

    try:
        return _run_gemini_lab(message, login, history)
    except Exception as e:
        logger.warning("Gemini lab failed (%s); falling back", e)
        faq = answer_faq(message, login)
        if faq:
            return {
                "reply": faq,
                "active_user": login,
                "mode": "lab",
                "engine": "curriculum",
                "gemini_error": str(e),
            }
        rest_text = _vertex_rest_generate(message, login)
        if rest_text:
            return {
                "reply": rest_text,
                "active_user": login,
                "mode": "lab",
                "engine": "gemini-rest",
                "gemini_error": str(e),
            }
        fb = _fallback_lab_reply(message, login)
        fb["gemini_error"] = str(e)
        return fb
