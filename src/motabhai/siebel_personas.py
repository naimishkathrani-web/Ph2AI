"""Shared Siebel demo personas for Ph2AI Options 3/4/5 (chat + Gemini Live voice).

Display names are shown to callers and trainees; REST auth always uses TRAINEE10–12.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# Option 3: Field Sales — TRAINEE10 / Ronny
# Option 4: Care Rep employee — TRAINEE11 / John
# Option 5: Vodacomm end-customer self-service via TRAINEE12 service account
PERSONAS: Dict[str, Dict[str, Any]] = {
    "TRAINEE10": {
        "login": "TRAINEE10",
        "display_name": "Ronny",
        "role_title": "Vodacomm Employee SalesRep Ronny",
        "position_label": "Vodacomm Sales Rep Ronny (West)",
        "option": 3,
        "service_key": "siebel_sales",
        "territory": "West Sales",
        "owned_accounts_hint": "Alpha Telecom Ph2AI Demo (Bengaluru), PH2AI Test Account Demo (Mumbai)",
    },
    "TRAINEE11": {
        "login": "TRAINEE11",
        "display_name": "John",
        "role_title": "Vodacomm Employee Customer Care Rep John",
        "position_label": "Vodacomm Care Rep John",
        "option": 4,
        "service_key": "vodacom_care_agent",
        "territory": "Customer Care",
        "owned_accounts_hint": "East/care-owned accounts and care Service Requests",
    },
    "TRAINEE12": {
        "login": "TRAINEE12",
        "display_name": "Vodacomm Customer",
        "role_title": "Vodacomm Customer",
        "position_label": "Vodacomm Self Service (Customer)",
        "option": 5,
        "service_key": "vodacom_customer_self_service",
        "territory": "Self Service",
        "owned_accounts_hint": "Acts on Contact Naimish Kathrani / Alpha Telecom via self-service",
    },
}

SERVICE_TO_LOGIN = {
    "siebel_sales": "TRAINEE10",
    "vodacom_care_agent": "TRAINEE11",
    "vodacom_care": "TRAINEE11",  # legacy alias
    "vodacom_customer_self_service": "TRAINEE12",
}

# Spoken / typed aliases → login
ALIAS_TO_LOGIN = {
    "trainee10": "TRAINEE10",
    "trainee11": "TRAINEE11",
    "trainee12": "TRAINEE12",
    "ronny": "TRAINEE10",
    "salesrep ronny": "TRAINEE10",
    "sales rep ronny": "TRAINEE10",
    "vodacomm employee salesrep ronny": "TRAINEE10",
    "john": "TRAINEE11",
    "care rep john": "TRAINEE11",
    "customer care rep john": "TRAINEE11",
    "vodacomm employee customer care rep john": "TRAINEE11",
    "vodacomm customer": "TRAINEE12",
    "customer": "TRAINEE12",
}


def get_persona(login_or_key: str) -> Dict[str, Any]:
    key = (login_or_key or "").strip()
    upper = key.upper()
    if upper in PERSONAS:
        return PERSONAS[upper]
    lower = key.lower()
    if lower in ALIAS_TO_LOGIN:
        return PERSONAS[ALIAS_TO_LOGIN[lower]]
    if key in SERVICE_TO_LOGIN:
        return PERSONAS[SERVICE_TO_LOGIN[key]]
    return PERSONAS["TRAINEE10"]


def resolve_login_from_text(text: str) -> Optional[str]:
    """Resolve a connect/act-as phrase to TRAINEE10/11/12."""
    msg = (text or "").strip().lower()
    # Prefer longer aliases first
    for alias in sorted(ALIAS_TO_LOGIN.keys(), key=len, reverse=True):
        if alias in msg:
            return ALIAS_TO_LOGIN[alias]
    return None


def resolve_service_switch_from_text(text: str) -> Optional[str]:
    """Detect spoken persona switches → service_key (siebel_sales / care / customer).

    Examples: "act as Ronny", "act as Vodacomm customer now", "switch to John".
    Returns None unless the caller clearly asks to change role.
    """
    import re

    msg = (text or "").strip().lower()
    if not msg:
        return None
    switchy = bool(
        re.search(
            r"\b(act\s+as|act\s+like|switch\s+to|change\s+to|become|"
            r"i(?:'m| am)\s+now|now\s+act|persona)\b",
            msg,
        )
    )
    if not switchy:
        # Allow short classroom commands: "as ronny now", "customer mode"
        if not re.search(
            r"\b(as\s+ronny|as\s+john|as\s+customer|sales\s+mode|care\s+mode|"
            r"customer\s+mode|option\s+[345])\b",
            msg,
        ):
            return None
    if re.search(r"\boption\s*3\b|\bsales\b|\bronny\b", msg):
        return "siebel_sales"
    if re.search(r"\boption\s*4\b|\bcare\b|\bjohn\b", msg):
        return "vodacom_care_agent"
    if re.search(
        r"\boption\s*5\b|\bself[- ]?service\b|\bcustomer\b|\bvodacomm\s+customer\b",
        msg,
    ):
        return "vodacom_customer_self_service"
    login = resolve_login_from_text(msg)
    if not login:
        return None
    return PERSONAS[login]["service_key"]


def display_for_login(login: str) -> str:
    p = get_persona(login)
    return p["role_title"]


def greeting_for_service(service_key: str) -> str:
    login = SERVICE_TO_LOGIN.get(service_key, "TRAINEE10")
    try:
        from motabhai.siebel_session import build_welcome_greeting

        return build_welcome_greeting(login, mode="demo")["greeting"]
    except Exception:
        p = PERSONAS[login]
        return (
            f"Welcome to Siebel AI assistant, Mr. {p['display_name'].split()[0]}. "
            "How may I help you today?"
        )


def system_instruction_for_service(service_key: str, siebel_user: str) -> str:
    p = get_persona(siebel_user or SERVICE_TO_LOGIN.get(service_key, "TRAINEE10"))
    switch_hint = (
        "The caller may say 'act as Ronny', 'act as John', or 'act as Vodacomm customer' "
        "to switch demo personas — acknowledge briefly; the phone service applies the switch. "
        "Never start a live translation / outbound dial because the caller spoke a phone number. "
        "Live translation starts only if they clearly ask for help with a live translation call."
    )
    if service_key == "siebel_sales":
        return (
            f"You are the Siebel CRM Field Sales Voice Assistant speaking as {p['role_title']}. "
            f"Siebel REST authentication uses login {p['login']}. "
            f"Assigned accounts: {p['owned_accounts_hint']}. "
            "Key contact under Alpha is Naimish Kathrani (Director). "
            "Use the provided Siebel tools for accounts, contacts, service requests, and updates. "
            "Never invent ticket numbers or ROW_IDs — only speak results returned by tools. "
            "If a tool reports Access Denied, explain the Siebel position visibility rule politely. "
            f"Keep each spoken reply concise (2 short sentences). {switch_hint}"
        )
    if service_key in ("vodacom_care_agent", "vodacom_care"):
        return (
            f"You are the Siebel CRM Customer Care Voice Assistant speaking as {p['role_title']}. "
            f"Siebel REST authentication uses login {p['login']}. "
            f"You work care-owned data: {p['owned_accounts_hint']}. "
            "Use Siebel tools for contacts, service requests, and care updates. "
            "You cannot update West sales accounts owned by SalesRep Ronny — if denied, explain position security. "
            f"Never invent ticket numbers. Keep spoken replies concise (2-3 sentences). {switch_hint}"
        )
    return (
        "You are the Vodacomm AI Customer Care self-service assistant. "
        "The caller is a Vodacomm Customer (Contact Naimish Kathrani / Alpha Telecom when ANI matches). "
        "Siebel REST authentication uses service account TRAINEE12 (Self Service). "
        "Prefer the inbound caller ANI for account lookup. If they speak or type a phone number, "
        "treat it only as Siebel Contact/Account verification — never as a number to dial or translate. "
        "When the customer describes billing, outage, or asset change needs, call the Siebel tools "
        "to look up the customer by phone, create a real Service Request, or file an asset modify request. "
        f"Speak the real SR number returned by the tool. Keep answers warm and concise (2-3 sentences). {switch_hint}"
    )
