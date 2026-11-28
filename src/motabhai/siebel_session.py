"""Session welcome greeting with live Opportunity / Order counts (Trainee Lab + Options 3–5)."""
from __future__ import annotations

import logging
import os
import re
import subprocess
from typing import Any, Dict, Optional, Tuple

from motabhai.siebel_personas import PERSONAS, get_persona

logger = logging.getLogger(__name__)

_SQLPLUS = os.getenv(
    "SIEBEL_SQLPLUS",
    r"C:\app\oracle\product\19.0.0\dbhome_1\bin\sqlplus.exe",
)
_DB = os.getenv("SIEBEL_DB_CONN", "SIEBEL/SIEBEL123@127.0.0.1:1521/SIEBDB")

_CLOSED_OPTY = ("CLOSED", "WON", "LOST", "REJECTED")
_DONE_ORDER = ("COMPLETE", "CANCELLED", "REJECTED", "FULFILLED")


def _sql_scalar_pair(query: str) -> Tuple[int, int]:
    """Run SQL that prints two lines: OPTY=<n> and ORD=<n>."""
    script = f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0 VERIFY OFF
{query}
EXIT;
"""
    try:
        proc = subprocess.run(
            [_SQLPLUS, "-s", _DB],
            input=script,
            capture_output=True,
            text=True,
            timeout=20,
        )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        opty = ord_ = 0
        m1 = re.search(r"OPTY\s*=\s*(\d+)", out, re.I)
        m2 = re.search(r"ORD\s*=\s*(\d+)", out, re.I)
        if m1:
            opty = int(m1.group(1))
        if m2:
            ord_ = int(m2.group(1))
        return opty, ord_
    except Exception as e:
        logger.warning("visibility count SQL failed: %s", e)
        return 0, 0


def _postn_for_login(login: str) -> Optional[str]:
    script = f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0 VERIFY OFF
SELECT C.PR_HELD_POSTN_ID FROM SIEBEL.S_USER U
 JOIN SIEBEL.S_CONTACT C ON C.ROW_ID=U.ROW_ID
 WHERE U.LOGIN='{login.replace("'", "''")}';
EXIT;
"""
    try:
        proc = subprocess.run(
            [_SQLPLUS, "-s", _DB],
            input=script,
            capture_output=True,
            text=True,
            timeout=15,
        )
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        return lines[0] if lines else None
    except Exception:
        return None


def visibility_counts(login: str) -> Dict[str, int]:
    """Counts roughly matching Home tiles: open Opportunities + in-progress Orders."""
    user = (login or "TRAINEE00").upper()
    postn = _postn_for_login(user) or "0-5220"
    # Admin / Proxy Employee positions see enterprise-wide classroom totals
    adminish = postn in ("0-5220", "0-5210") or user in ("SADMIN",) or user.startswith("TRAINEE0")

    if adminish:
        q = f"""
SELECT 'OPTY=' || COUNT(*) FROM SIEBEL.S_OPTY
 WHERE NVL(UPPER(STATUS_CD),'OPEN') NOT IN ({",".join(repr(x) for x in _CLOSED_OPTY)});
SELECT 'ORD=' || COUNT(*) FROM SIEBEL.S_ORDER
 WHERE NVL(UPPER(STATUS_CD),'OPEN') NOT IN ({",".join(repr(x) for x in _DONE_ORDER)});
"""
    else:
        # Position team + accounts owned by the position (Options 3/4 visibility)
        q = f"""
SELECT 'OPTY=' || COUNT(DISTINCT O.ROW_ID) FROM SIEBEL.S_OPTY O
 WHERE NVL(UPPER(O.STATUS_CD),'OPEN') NOT IN ({",".join(repr(x) for x in _CLOSED_OPTY)})
   AND (
     EXISTS (SELECT 1 FROM SIEBEL.S_OPTY_POSTN OP WHERE OP.OPTY_ID=O.ROW_ID AND OP.POSITION_ID='{postn}')
     OR O.PR_DEPT_OU_ID IN (
       SELECT AP.OU_EXT_ID FROM SIEBEL.S_ACCNT_POSTN AP WHERE AP.POSITION_ID='{postn}'
     )
   );
SELECT 'ORD=' || COUNT(DISTINCT ORD.ROW_ID) FROM SIEBEL.S_ORDER ORD
 WHERE NVL(UPPER(ORD.STATUS_CD),'OPEN') NOT IN ({",".join(repr(x) for x in _DONE_ORDER)})
   AND (
     ORD.PR_POSTN_ID='{postn}'
     OR ORD.ACCNT_ID IN (
       SELECT AP.OU_EXT_ID FROM SIEBEL.S_ACCNT_POSTN AP WHERE AP.POSITION_ID='{postn}'
     )
   );
"""
    opty, ord_ = _sql_scalar_pair(q)
    return {"open_opportunities": opty, "orders_in_progress": ord_, "position_id": postn}


def honorific_name(login: str) -> str:
    """Mr./Ms. + trainee display name (Options 3–5 + Lab)."""
    user = (login or "").upper()
    if user in PERSONAS:
        p = PERSONAS[user]
        if user == "TRAINEE12":
            return "Mr. Naimish"
        first = (p.get("display_name") or "Trainee").split()[0]
        return f"Mr. {first}"
    # Lab TRAINEE00–09 from Siebel contact
    script = f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0 VERIFY OFF
SELECT TRIM(C.FST_NAME)||'|'||TRIM(C.LAST_NAME) FROM SIEBEL.S_USER U
 JOIN SIEBEL.S_CONTACT C ON C.ROW_ID=U.ROW_ID WHERE U.LOGIN='{user.replace("'", "''")}';
EXIT;
"""
    try:
        proc = subprocess.run(
            [_SQLPLUS, "-s", _DB],
            input=script,
            capture_output=True,
            text=True,
            timeout=15,
        )
        line = next((ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()), "")
        if "|" in line:
            fst, last = line.split("|", 1)
            if fst.lower().startswith("trainee") and last.isdigit():
                return f"Mr. Trainee {last}"
            if fst:
                return f"Mr. {fst}"
    except Exception:
        pass
    return f"Mr. {user}"


def _sql_counts_named(query: str) -> Dict[str, int]:
    script = f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0 VERIFY OFF
{query}
EXIT;
"""
    out_map: Dict[str, int] = {}
    try:
        proc = subprocess.run(
            [_SQLPLUS, "-s", _DB],
            input=script,
            capture_output=True,
            text=True,
            timeout=20,
        )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        for m in re.finditer(r"([A-Z_]+)\s*=\s*(\d+)", out, re.I):
            out_map[m.group(1).upper()] = int(m.group(2))
    except Exception as e:
        logger.warning("named count SQL failed: %s", e)
    return out_map


def customer_self_service_counts() -> Dict[str, int]:
    """Counts for Opt 5 end-customer (Contact Naimish / Alpha) — not employee pipeline."""
    # Prefer Alpha Telecom Ph2AI Demo assets + open SRs for that account/contact phone
    q = """
SELECT 'ASSETS=' || COUNT(*) FROM SIEBEL.S_ASSET A
 WHERE A.OWNER_ACCNT_ID IN (
   SELECT ROW_ID FROM SIEBEL.S_ORG_EXT WHERE NAME='Alpha Telecom Ph2AI Demo'
 );
SELECT 'OPEN_SR=' || COUNT(*) FROM SIEBEL.S_SRV_REQ SR
 WHERE SR.CST_OU_ID IN (
   SELECT ROW_ID FROM SIEBEL.S_ORG_EXT WHERE NAME='Alpha Telecom Ph2AI Demo'
 )
 AND NVL(UPPER(SR.SR_STAT_ID),'OPEN') NOT IN ('CLOSED','CANCELLED');
"""
    m = _sql_counts_named(q)
    return {
        "assets": m.get("ASSETS", 0),
        "open_service_requests": m.get("OPEN_SR", 0),
    }


def build_welcome_greeting(login: str, *, mode: str = "demo") -> Dict[str, Any]:
    user = (login or "TRAINEE10").upper()
    name = honorific_name(user)
    persona = get_persona(user) if user in PERSONAS else None
    is_customer = user == "TRAINEE12" or (
        persona is not None and persona.get("service_key") == "vodacom_customer_self_service"
    )

    if is_customer:
        cc = customer_self_service_counts()
        assets = cc.get("assets", 0)
        srs = cc.get("open_service_requests", 0)
        asset_word = "asset" if assets == 1 else "assets"
        sr_word = "open service request" if srs == 1 else "open service requests"
        text = (
            f"Welcome to Siebel AI assistant, {name}. "
            f"You are signed in as a **Vodacomm customer** (self-service) — not a Siebel employee. "
            f"On your Alpha Telecom account you currently have **{assets}** {asset_word} "
            f"and **{srs}** {sr_word}. "
            f"How may I help you today?"
        )
        return {
            "reply": text,
            "greeting": text,
            "active_user": user,
            "display_name": name,
            "open_opportunities": 0,
            "orders_in_progress": 0,
            "assets": assets,
            "open_service_requests": srs,
            "mode": mode,
            "active_persona": (persona or {}).get("role_title") if persona else user,
            "action_taken": "session_greeting",
            "engine": "greeting",
            "persona_type": "customer",
        }

    counts = visibility_counts(user)
    opty = counts.get("open_opportunities", 0)
    orders = counts.get("orders_in_progress", 0)
    opty_word = "opportunity" if opty == 1 else "opportunities"
    order_word = "order" if orders == 1 else "orders"
    text = (
        f"Welcome to Siebel AI assistant, {name}. "
        f"You have **{opty}** open {opty_word}, and **{orders}** {order_word} in progress. "
        f"How may I help you today?"
    )
    return {
        "reply": text,
        "greeting": text,
        "active_user": user,
        "display_name": name,
        "open_opportunities": opty,
        "orders_in_progress": orders,
        "mode": mode,
        "active_persona": (persona or {}).get("role_title") if persona else user,
        "action_taken": "session_greeting",
        "engine": "greeting",
        "persona_type": "employee",
    }
