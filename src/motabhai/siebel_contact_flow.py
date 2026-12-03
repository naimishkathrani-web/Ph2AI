"""Conversational Contact create for Trainee Lab (slot-fill → save → next-step prompts)."""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from motabhai.siebel import SiebelClient, SiebelRestError
from motabhai.siebel_tools import _resolve_account_id, execute_siebel_tool

logger = logging.getLogger(__name__)
_client = SiebelClient()

# login -> draft / follow-up state (also persisted — NSSM may recycle workers)
_DRAFTS: Dict[str, Dict[str, Any]] = {}
_DRAFT_DIR = Path(os.getenv("SIEBEL_LAB_DRAFT_DIR", r"C:\Dev\Ph2AI\data\lab_drafts"))


def _draft_path(login: str) -> Path:
    _DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", (login or "TRAINEE00").upper())
    return _DRAFT_DIR / f"contact_{safe}.json"


def _load_draft(login: str) -> Dict[str, Any]:
    key = (login or "").upper()
    if key in _DRAFTS:
        return dict(_DRAFTS[key])
    path = _draft_path(key)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _DRAFTS[key] = data
                return dict(data)
        except Exception:
            pass
    return {}


def _save_draft(login: str, draft: Dict[str, Any]) -> None:
    key = (login or "").upper()
    _DRAFTS[key] = draft
    try:
        _draft_path(key).write_text(json.dumps(draft), encoding="utf-8")
    except Exception as e:
        logger.warning("Could not persist contact draft: %s", e)

REQUIRED = ["first_name", "last_name"]
OPTIONAL = ["account_name", "job_title", "email", "phone"]

_SQLPLUS = os.getenv(
    "SIEBEL_SQLPLUS",
    r"C:\app\oracle\product\19.0.0\dbhome_1\bin\sqlplus.exe",
)
_DB = os.getenv("SIEBEL_DB_CONN", "SIEBEL/SIEBEL123@SIEBDB")
_SQL_UNAVAILABLE = (
    "Contact create via REST is blocked on this classroom (Contact IO user-key / SBL-EAI-04397), "
    "and Oracle SQL*Plus is not available on the Ph2AI host (or DB port 1521 is closed).\n\n"
    "**Create the Contact in Siebel UI instead:**\n"
    "1. Open Call Center → Accounts → open your account (e.g. Alpha Telecom Ph2AI Demo).\n"
    "2. Contacts view tab → New → First Name / Last Name → Save.\n"
    "3. Optional: Cellular Phone, Email, Job Title.\n\n"
    "Say **Help me create a contact** again after SQL*Plus + DB access are restored on this server."
)

_ANYTHING_ELSE = "Do you need help with anything else?"


def is_contact_intent(message: str) -> bool:
    m = (message or "").lower()
    keys = (
        "create contact",
        "add contact",
        "new contact",
        "create lead",
        "add lead",
        "new lead",
        "help me create contact",
        "help me create a contact",
        "help me create new lead",
        "help me create lead",
    )
    if any(k in m for k in keys):
        return True
    if "contact" in m and any(w in m for w in ("create", "add", "new", "help")):
        return True
    if "lead" in m and any(w in m for w in ("create", "add", "new", "help")):
        return True
    # Field-assignment replies while filling a contact form
    if re.search(r"\bfirst\s*name\b", m) or re.search(r"\blast\s*name\b", m):
        return True
    return False


def is_switch_away_intent(message: str) -> bool:
    """True when the user is clearly starting a different Lab topic (not contact slots)."""
    if is_contact_intent(message):
        return False
    m = (message or "").strip().lower()
    if not m:
        return False
    # Curriculum / chips / O2C style asks
    markers = (
        "create a product",
        "create product",
        "simple product",
        "complex product",
        "bundle product",
        "help create",
        "help me create",
        "marketing",
        "campaign",
        "catalog",
        "price list",
        "opportunity",
        "quote",
        "order",
        "asset",
        "o2c",
        "commercial spine",
        "new account",
        "create account",
        "create a new account",
        "how ai",
        "gemini",
        "guide me",
        "walk me",
        "show my",
        "list my",
        "contacts under",
        "pull contacts",
        "show contacts",
        "list contacts",
        "service request",
        "update account",
        "show accounts",
        "my accounts",
        "srs under",
        "assets under",
    )
    if any(k in m for k in markers):
        return True
    # Imperative coaching questions that are not phone/email/title/address
    if re.search(r"\b(help|guide|explain|how do i|how to|walk)\b", m) and re.search(
        r"\b(product|account|marketing|campaign|opportunity|quote|order|configur)",
        m,
    ):
        return True
    return False


def has_draft(login: str) -> bool:
    """True while a contact flow is in progress (even before any fields are filled)."""
    key = (login or "").upper()
    if key in _DRAFTS:
        d = _DRAFTS[key]
        if d.get("active") or d.get("phase") or d.get("contact"):
            return True
        if any(d.get(k) for k in REQUIRED + OPTIONAL):
            return True
    # File present means collect was started (may be {} from older builds)
    if _draft_path(key).is_file():
        return True
    return False


def clear_draft(login: str) -> None:
    key = (login or "").upper()
    _DRAFTS.pop(key, None)
    try:
        p = _draft_path(key)
        if p.is_file():
            p.unlink()
    except Exception:
        pass


def _sql_ready() -> bool:
    return bool(_SQLPLUS) and os.path.isfile(_SQLPLUS)


def _sql(sql: str) -> str:
    if not _sql_ready():
        raise FileNotFoundError(_SQL_UNAVAILABLE)
    try:
        proc = subprocess.run(
            [_SQLPLUS, "-S", _DB],
            input=sql,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError as e:
        raise FileNotFoundError(_SQL_UNAVAILABLE) from e
    except OSError as e:
        raise RuntimeError(
            f"Could not run SQL*Plus for Contact create: {e}\n\n{_SQL_UNAVAILABLE}"
        ) from e
    return (proc.stdout or "") + (proc.stderr or "")


def _parse_name_from_message(message: str) -> Tuple[str, str]:
    text = (message or "").strip()
    # Allow letters + digits (lab names like Neel2 / E2EPipe) but require a leading letter
    name_tok = r"([A-Za-z][A-Za-z0-9\-']*)"
    m = re.search(
        rf"(?:contact|lead)\s+{name_tok}(?:\s+{name_tok})?",
        text,
        re.I,
    )
    if not m:
        m = re.search(
            rf"(?:named|name)\s+{name_tok}(?:\s+{name_tok})?",
            text,
            re.I,
        )
    # Bare "Naim K" / "Naimish Kathrani" / "Neel2 Raijada" while filling the form
    if not m:
        m = re.match(
            rf"^{name_tok}\s+{name_tok}\s*$",
            text,
        )
    if not m:
        return "", ""
    first = (m.group(1) or "").strip()
    last = (m.group(2) or "").strip()
    stop = {"under", "for", "with", "account", "please", "now", "yes", "no"}
    if first.lower() in stop:
        first = ""
    if last.lower() in stop:
        last = ""
    return first, last


def _parse_field_assignments(message: str, draft: Dict[str, Any]) -> None:
    text = message or ""
    patterns = {
        "first_name": r"(?:first\s*name|fname)\s*[:=]?\s*([A-Za-z][A-Za-z\-']*)",
        "last_name": r"(?:last\s*name|lname|surname)\s*[:=]?\s*([A-Za-z][A-Za-z\-']*)",
        "account_name": (
            r"(?:account(?:\s*name)?|account\s*id)\s*[:=]?\s*[\"']?([^\"'\n,]+?)[\"']?"
            r"(?:\s*$|\s*,|\s+email|\s+phone|\s+job|\s+title|\s+cellular)"
        ),
        "email": r"(?:email(?:\s*address)?)\s*[:=]?\s*([\w.\-+]+@[\w.\-]+)",
        "phone": r"(?:phone|mobile|cellular(?:\s*phone\s*#)?)\s*[:=]?\s*([\d+\-\s()]{7,})",
        "job_title": r"(?:job\s*title|title)\s*[:=]?\s*[\"']?([^\"'\n,]+)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.I)
        if m:
            draft[key] = m.group(1).strip()

    if not draft.get("first_name") or not draft.get("last_name"):
        fn, ln = _parse_name_from_message(text)
        if fn and not draft.get("first_name"):
            draft["first_name"] = fn
        if ln and not draft.get("last_name"):
            draft["last_name"] = ln

    if not draft.get("account_name"):
        m = re.search(r"\bunder\s+([A-Za-z0-9][\w\s&\-]+)$", text.strip(), re.I)
        if m:
            draft["account_name"] = m.group(1).strip()


def _missing(draft: Dict[str, Any]) -> List[str]:
    return [f for f in REQUIRED if not (draft.get(f) or "").strip()]


def _ask_for_name(login: str) -> str:
    return (
        f"Creating a **Contact** as `{login}`.\n\n"
        "Please provide **First Name** and **Last Name** separated by a space.\n"
        "Example: `Naim K` or `Naimish Kathrani`"
    )


def _ask_for_missing(draft: Dict[str, Any], login: str) -> str:
    # Kept for compatibility; step flow uses _ask_for_name.
    return _ask_for_name(login)


def _update_contact_details(
    contact_id: str,
    *,
    email: str = "",
    phone: str = "",
    job_title: str = "",
    username: str = "TRAINEE00",
) -> Dict[str, Any]:
    body: Dict[str, Any] = {}
    if email:
        body["Email Address"] = email
    if phone:
        body["Cellular Phone #"] = phone
    if job_title:
        body["Job Title"] = job_title
    if not body:
        return {"ok": True, "summary": "No detail fields provided."}
    # Prefer REST PUT (works on this classroom; SQL*Plus is not on Ph2AI host)
    rest_err: Optional[Exception] = None
    try:
        import urllib.parse

        res = _client.execute(
            f"Contact/Contact/{urllib.parse.quote(contact_id)}",
            method="PUT",
            body=body,
            username=username,
            password=username,
            entity="Contact",
        )
        return {"ok": True, "via": "rest", "item": res}
    except SiebelRestError as e:
        rest_err = e
        logger.info("Contact REST PUT failed: %s", e)
        # EAI upsert fallback with Id
        try:
            fields = {"Id": contact_id, **body}
            res = _client.eai_upsert(
                "Base Contact",
                "Contact",
                fields,
                list_key="ListOfBase Contact",
                username=username,
                password=username,
            )
            return {"ok": True, "via": "eai", "item": res}
        except Exception as e2:
            logger.info("Contact EAI upsert failed: %s", e2)
    if not _sql_ready():
        code = getattr(rest_err, "siebel_code", None) if rest_err else None
        return {
            "ok": False,
            "summary": (
                f"Could not update Contact via REST ({code or 'error'}). "
                "SQL*Plus is not available on this host."
            ),
        }
    cid = contact_id.replace("'", "''")
    sets = ["LAST_UPD=SYSDATE", "LAST_UPD_BY='0-1'", "MODIFICATION_NUM=NVL(MODIFICATION_NUM,0)+1"]
    if email:
        sets.append(f"EMAIL_ADDR='{email.replace(chr(39), chr(39)+chr(39))}'")
    if phone:
        sets.append(f"CELL_PH_NUM='{phone.replace(chr(39), chr(39)+chr(39))}'")
    if job_title:
        sets.append(f"JOB_TITLE='{job_title.replace(chr(39), chr(39)+chr(39))}'")
    sql = f"""
SET DEFINE OFF
UPDATE SIEBEL.S_CONTACT SET {", ".join(sets)} WHERE ROW_ID='{cid}';
COMMIT;
EXIT
"""
    try:
        out = _sql(sql)
    except (FileNotFoundError, RuntimeError) as err:
        return {"ok": False, "summary": str(err)}
    if re.search(r"ORA-\d+", out or "", re.I):
        return {"ok": False, "summary": out[-300:]}
    return {"ok": True, "via": "sql"}


def _attach_address(
    contact_id: str,
    addr: str,
    city: str = "",
    state: str = "",
    zipcode: str = "",
    username: str = "TRAINEE00",
) -> Dict[str, Any]:
    """Attach Personal Address via REST child; SQL only if sqlplus exists."""
    import urllib.parse

    cid_q = urllib.parse.quote(contact_id)
    body = {
        "Street Address": addr,
        "City": city,
        "State": state,
        "Postal Code": zipcode,
        "Country": "India",
    }
    try:
        kids = _client.execute(
            f"Contact/Contact/{cid_q}/Personal Address",
            method="GET",
            username=username,
            password=username,
            entity="Contact",
        )
        items = kids.get("items") if isinstance(kids, dict) else None
        if isinstance(items, dict):
            items = [items]
        if not isinstance(items, list):
            items = []
        if items:
            addr_id = str(items[0].get("Id") or "").strip()
            if addr_id:
                res = _client.execute(
                    f"Contact/Contact/{cid_q}/Personal Address/{urllib.parse.quote(addr_id)}",
                    method="PUT",
                    body=body,
                    username=username,
                    password=username,
                    entity="Contact",
                )
                return {"ok": True, "via": "rest", "Id": addr_id, "item": res}
        res = _client.execute(
            f"Contact/Contact/{cid_q}/Personal Address",
            method="POST",
            body=body,
            username=username,
            password=username,
            entity="Contact",
        )
        rid = ""
        if isinstance(res, dict):
            items = res.get("items") or res
            if isinstance(items, dict):
                rid = str(items.get("Id") or "")
            elif isinstance(items, list) and items:
                rid = str(items[0].get("Id") or "")
        return {"ok": True, "via": "rest-post", "Id": rid, "item": res}
    except SiebelRestError as e:
        logger.info("Contact address REST failed: %s", e)
        if not _sql_ready():
            return {
                "ok": False,
                "summary": (
                    "Address via REST failed and SQL*Plus is not on this host. "
                    "Add Personal Address in Siebel UI for this contact."
                ),
            }
    cid = contact_id.replace("'", "''")
    rid = f"1-LABD{uuid.uuid4().hex[:7].upper()}"
    a = (addr or "").replace("'", "''")
    c = (city or "").replace("'", "''")
    s = (state or "").replace("'", "''")
    z = (zipcode or "").replace("'", "''")
    sql = f"""
SET DEFINE OFF
INSERT INTO SIEBEL.S_ADDR_PER (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  PER_ID, ADDR_NAME, ADDR, CITY, STATE, ZIPCODE, COUNTRY,
  ALIGNMENT_FLG, DISA_CLEANSE_FLG, ED_DELETED_FLG, ED_ENABLED_FLG, GEOCD_VALID_FLG,
  LOCATION_FLG, NAME_LOCK_FLG, PREMISE_FLG, SYNC_SUCCESS_FLG, VERIFIED_FLG
) VALUES (
  '{rid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '{cid}', 'Home', '{a}', '{c}', '{s}', '{z}', 'India',
  'N','N','N','Y','N','N','N','N','N','N'
);
UPDATE SIEBEL.S_CONTACT SET PR_PER_ADDR_ID='{rid}',
  MODIFICATION_NUM=NVL(MODIFICATION_NUM,0)+1, LAST_UPD=SYSDATE, LAST_UPD_BY='0-1'
 WHERE ROW_ID='{cid}';
COMMIT;
EXIT
"""
    try:
        out = _sql(sql)
    except (FileNotFoundError, RuntimeError) as err:
        return {"ok": False, "summary": str(err)}
    if re.search(r"ORA-\d+", out or "", re.I):
        return {"ok": False, "summary": out[-300:]}
    return {"ok": True, "via": "sql", "Id": rid}


def find_duplicate_contact(
    first_name: str,
    last_name: str,
    account_id: str,
    username: str,
) -> Optional[Dict[str, Any]]:
    if account_id:
        try:
            items = _client.query_contacts_by_account(
                account_id, username=username, password=username
            )
            for c in items:
                if (c.get("First Name") or "").strip().lower() == first_name.strip().lower() and (
                    c.get("Last Name") or ""
                ).strip().lower() == last_name.strip().lower():
                    return c
        except Exception:
            pass

    fn = first_name.replace("'", "''")
    ln = last_name.replace("'", "''")
    aid_clause = f"AND PR_DEPT_OU_ID='{account_id.replace(chr(39), chr(39)+chr(39))}'" if account_id else ""
    sql = f"""
SET PAGESIZE 20 LINESIZE 200 FEEDBACK OFF HEADING OFF
SELECT ROW_ID||'|'||FST_NAME||'|'||LAST_NAME||'|'||NVL(PR_DEPT_OU_ID,'')||'|'||NVL(CELL_PH_NUM,'')||'|'||NVL(EMAIL_ADDR,'')
FROM SIEBEL.S_CONTACT
WHERE UPPER(FST_NAME)=UPPER('{fn}') AND UPPER(LAST_NAME)=UPPER('{ln}')
  {aid_clause}
  AND ROWNUM=1;
EXIT
"""
    out = _sql(sql)
    for line in out.splitlines():
        line = line.strip()
        if "|" in line and not line.upper().startswith("SELECT"):
            parts = line.split("|")
            if len(parts) >= 3 and parts[0]:
                return {
                    "Id": parts[0],
                    "First Name": parts[1],
                    "Last Name": parts[2],
                    "Account Id": parts[3] if len(parts) > 3 else account_id,
                    "Cellular Phone #": parts[4] if len(parts) > 4 else "",
                    "Email Address": parts[5] if len(parts) > 5 else "",
                }
    return None


def create_contact_record(
    *,
    first_name: str,
    last_name: str,
    account_id: str = "",
    account_name: str = "",
    email: str = "",
    phone: str = "",
    job_title: str = "",
    username: str = "TRAINEE00",
) -> Dict[str, Any]:
    person_uid = f"LAB-{username}-{uuid.uuid4().hex[:10].upper()}"
    # Full user-key payload — Personal Contact + Org fields avoid SBL-EAI-04397 on this IO
    payloads = [
        {
            "First Name": first_name,
            "Last Name": last_name,
            "Person UId": person_uid,
            "Personal Contact": "N",
            "Primary Organization Id": "0-R9NH",
            "Primary Organization": "Default Organization",
            "Account Id": account_id,
            "Primary Account Name": account_name,
            "Email Address": email,
            "Cellular Phone #": phone,
            "Job Title": job_title,
        },
        {
            "First Name": first_name,
            "Last Name": last_name,
            "Person UId": person_uid,
            "Personal Contact": "N",
            "Primary Organization Id": "0-R9NH",
            "Primary Organization": "Default Organization",
            "Cellular Phone #": phone,
            "Email Address": email,
            "Job Title": job_title,
        },
    ]
    last_rest_err: Optional[str] = None
    for body in payloads:
        body = {k: v for k, v in body.items() if v not in (None, "")}
        try:
            res = _client.execute(
                "Contact/Contact",
                method="POST",
                body=body,
                username=username,
                password=username,
                entity="Contact",
            )
            item = res.get("items") if isinstance(res, dict) and "items" in res else res
            if isinstance(item, dict) and item.get("Id"):
                return {"ok": True, "via": "rest", "item": item, "Id": item.get("Id")}
            if isinstance(res, dict) and res.get("Id"):
                return {"ok": True, "via": "rest", "item": res, "Id": res.get("Id")}
        except SiebelRestError as e:
            last_rest_err = f"{e.siebel_code or e.status_code}: {e.raw_error or e.explanation}"
            logger.info("Contact REST create failed: %s", last_rest_err[:240])
        if account_id:
            try:
                child = {
                    k: body[k]
                    for k in (
                        "First Name",
                        "Last Name",
                        "Person UId",
                        "Personal Contact",
                        "Primary Organization Id",
                        "Primary Organization",
                        "Cellular Phone #",
                        "Email Address",
                        "Job Title",
                    )
                    if k in body
                }
                res = _client.execute(
                    f"Account/Account/{account_id}/Contact/Contact",
                    method="POST",
                    body=child,
                    username=username,
                    password=username,
                    entity="Contact",
                )
                item = res.get("items") if isinstance(res, dict) and "items" in res else res
                if isinstance(item, dict) and item.get("Id"):
                    return {"ok": True, "via": "rest-child", "item": item, "Id": item.get("Id")}
            except SiebelRestError as e:
                last_rest_err = f"{e.siebel_code or e.status_code}: {e.raw_error or e.explanation}"

    if not _sql_ready():
        return {
            "ok": False,
            "summary": (
                f"Contact REST create failed"
                + (f" ({last_rest_err[:180]})" if last_rest_err else "")
                + f".\n\n{_SQL_UNAVAILABLE}"
            ),
            "error": last_rest_err,
        }

    row_id = f"1-LAB{uuid.uuid4().hex[:8].upper()}"
    fn = first_name.replace("'", "''")
    ln = last_name.replace("'", "''")
    em = (email or "").replace("'", "''")
    ph = (phone or "").replace("'", "''")
    jt = (job_title or "").replace("'", "''")
    aid = (account_id or "").replace("'", "''")
    puid = person_uid.replace("'", "''")
    pr_dept = f"'{aid}'" if aid else "NULL"
    party_per_sql = ""
    if aid:
        party_per_sql = f"""
INSERT INTO SIEBEL.S_PARTY_PER (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  PARTY_ID, PERSON_ID, START_DT
) SELECT '{row_id}P', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
       '{aid}', '{row_id}', TO_DATE('1980-01-01','YYYY-MM-DD')
FROM DUAL WHERE NOT EXISTS (
  SELECT 1 FROM SIEBEL.S_PARTY_PER WHERE PARTY_ID='{aid}' AND PERSON_ID='{row_id}'
);
"""
    sql = f"""
SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE
INSERT INTO SIEBEL.S_PARTY (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ADMIN_ADJ_FLG, ED_DELETED_FLG, ED_ENABLED_FLG, PARTY_TYPE_CD, PARTY_UID, ROOT_PARTY_FLG, NAME
) VALUES (
  '{row_id}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'N', 'N', 'Y', 'Person', '{puid}', 'N', '{ln}, {fn}'
);
INSERT INTO SIEBEL.S_CONTACT (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  PAR_ROW_ID, ACTIVE_FLG, BU_ID, COURT_PAY_FLG, DISA_CLEANSE_FLG, DISP_IMG_AUTH_FLG, EMAIL_SR_UPD_FLG,
  EMP_FLG, FST_NAME, INVSTGTR_FLG, LAST_NAME, ONDEMAND_SYNC_FLG, PERSON_UID, PO_PAY_FLG, PRIV_FLG,
  PROSPECT_FLG, PTSHP_CONTACT_FLG, PTSHP_KEY_CON_FLG, SEND_SURVEY_FLG, SPEAKER_FLG,
  SUPPRESS_EMAIL_FLG, SUPPRESS_FAX_FLG, SUSPECT_FLG, SUSP_WTCH_FLG, VETERAN_FLG,
  PR_DEPT_OU_ID, CELL_PH_NUM, EMAIL_ADDR, JOB_TITLE
) VALUES (
  '{row_id}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '{row_id}', 'Y', '0-R9NH', 'N', 'N', 'N', 'N',
  'N', '{fn}', 'N', '{ln}', 'N', '{puid}', 'N', 'N',
  'N', 'N', 'N', 'N', 'N',
  'N', 'N', 'N', 'N', 'N',
  {pr_dept}, '{ph}', '{em}', '{jt}'
);
{party_per_sql}
COMMIT;
EXIT
"""
    try:
        out = _sql(sql)
    except (FileNotFoundError, RuntimeError) as e:
        return {"ok": False, "summary": str(e), "error": str(e)}
    if re.search(r"ORA-\d+", out or "", re.I):
        return {
            "ok": False,
            "summary": f"Could not save Contact.\n{(out or '')[-400:]}",
            "error": out,
        }
    dup = find_duplicate_contact(first_name, last_name, account_id, username)
    return {
        "ok": True,
        "via": "siebel-db",
        "Id": (dup or {}).get("Id") or row_id,
        "item": dup or {"Id": row_id, "First Name": first_name, "Last Name": last_name},
    }


def _resolve_or_create_account(name: str, username: str) -> Dict[str, Any]:
    """Upsert Account by name: reuse if exists, else create."""
    name = (name or "").strip()
    if not name:
        return {"ok": False, "summary": "Account Name is required."}
    acct_id = _resolve_account_id(name, username, username) or ""
    if not acct_id:
        try:
            for a in _client.query_accounts(page_size=30, username=username, password=username):
                if name.lower() == (a.get("Name") or "").lower() or name.lower() in (
                    a.get("Name") or ""
                ).lower():
                    return {
                        "ok": True,
                        "created": False,
                        "Id": a.get("Id"),
                        "Name": a.get("Name"),
                    }
        except Exception:
            pass
    if acct_id:
        try:
            a = _client.get_account(acct_id, username=username, password=username)
            return {
                "ok": True,
                "created": False,
                "Id": a.get("Id") or acct_id,
                "Name": a.get("Name") or name,
            }
        except Exception:
            return {"ok": True, "created": False, "Id": acct_id, "Name": name}

    if "alpha" in name.lower() and "telecom" in name.lower():
        return {"ok": True, "created": False, "Id": "1-1DE5", "Name": "Alpha Telecom Ph2AI Demo"}

    created = execute_siebel_tool(
        "create_account",
        {"name": name, "location": "Lab", "description": f"Upserted via chat by {username}"},
        username=username,
    )
    if created.get("ok"):
        item = created.get("item") or {}
        return {
            "ok": True,
            "created": True,
            "Id": item.get("Id"),
            "Name": item.get("Name") or name,
            "summary": created.get("summary"),
        }
    # SQL account fallback minimal party+org ext is heavy; return UI coach from tool summary
    return {
        "ok": False,
        "summary": created.get("summary")
        or f"Could not create Account '{name}'. Create it in Accounts UI, then retry associate.",
    }


def _link_contact_to_account(
    contact_id: str, account_id: str, username: str = "TRAINEE00"
) -> Dict[str, Any]:
    """Set Contact Account Id via REST PUT; SQL only as last resort."""
    import urllib.parse

    try:
        res = _client.execute(
            f"Contact/Contact/{urllib.parse.quote(contact_id)}",
            method="PUT",
            body={"Account Id": account_id},
            username=username,
            password=username,
            entity="Contact",
        )
        return {"ok": True, "via": "rest", "item": res}
    except SiebelRestError as e:
        logger.info("Contact→Account REST link failed: %s", e)
        try:
            res = _client.eai_upsert(
                "Base Contact",
                "Contact",
                {"Id": contact_id, "Account Id": account_id},
                list_key="ListOfBase Contact",
                username=username,
                password=username,
            )
            return {"ok": True, "via": "eai", "item": res}
        except Exception as e2:
            logger.info("Contact→Account EAI link failed: %s", e2)
        if not _sql_ready():
            return {
                "ok": False,
                "summary": (
                    "Could not link Contact to Account via REST. "
                    "Associate in Siebel UI (Contact → Account field)."
                ),
            }
    cid = contact_id.replace("'", "''")
    aid = account_id.replace("'", "''")
    sql = f"""
SET DEFINE OFF
WHENEVER SQLERROR EXIT SQL.SQLCODE
UPDATE SIEBEL.S_CONTACT
SET PR_DEPT_OU_ID = '{aid}',
    LAST_UPD = SYSDATE,
    LAST_UPD_BY = '0-1',
    MODIFICATION_NUM = NVL(MODIFICATION_NUM,0)+1
WHERE ROW_ID = '{cid}';
INSERT INTO SIEBEL.S_PARTY_PER (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  PARTY_ID, PERSON_ID, START_DT
) SELECT '1-LNK'||SUBSTR('{cid}',-8), SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
       '{aid}', '{cid}', TO_DATE('1980-01-01','YYYY-MM-DD')
FROM DUAL WHERE NOT EXISTS (
  SELECT 1 FROM SIEBEL.S_PARTY_PER WHERE PARTY_ID='{aid}' AND PERSON_ID='{cid}'
);
COMMIT;
EXIT
"""
    try:
        out = _sql(sql)
    except (FileNotFoundError, RuntimeError) as err:
        return {"ok": False, "summary": str(err)}
    if re.search(r"ORA-\d+", out or "", re.I):
        return {"ok": False, "summary": out[-300:]}
    return {"ok": True, "via": "sql"}


def _yes_no(text: str) -> Optional[bool]:
    t = (text or "").strip().lower()
    if t in {"y", "yes", "yeah", "yep", "true", "1"}:
        return True
    if t in {"n", "no", "nope", "false", "0", "leave", "leave it", "leave it as is", "skip"}:
        return False
    if "leave" in t and "as is" in t:
        return False
    if t.startswith("yes"):
        return True
    if t.startswith("no"):
        return False
    return None


def _looks_like_job_title(text: str) -> bool:
    """Strict: short title phrase only — never swallow coaching / product asks."""
    t = (text or "").strip()
    if len(t) < 2 or len(t) > 60:
        return False
    low = t.lower()
    if low in {"yes", "no", "y", "n", "skip"}:
        return False
    if is_switch_away_intent(t):
        return False
    if re.search(
        r"\b(help|create|guide|explain|walk|show|list|how|what|why|marketing|"
        r"product|opportunity|quote|order|account|campaign|contact|lead|"
        r"blah|random|test|asdf|stuff|whatever)\b",
        low,
    ):
        return False
    words = re.findall(r"[A-Za-z][A-Za-z.&/\-]{0,30}", t)
    if not words or len(words) > 5:
        return False
    return True


def _parse_loose_details(text: str, draft: Dict[str, Any]) -> bool:
    """Accept phone/email freely; job title only if labeled or beside phone/email."""
    if is_switch_away_intent(text):
        return False
    before = (draft.get("email"), draft.get("phone"), draft.get("job_title"))
    # Pipe / semicolon paste: phone|email|title  or  phone;email;title
    raw = (text or "").strip()
    if "|" in raw or (";" in raw and "@" in raw):
        parts = [p.strip() for p in re.split(r"[|;]", raw) if p.strip()]
        for p in parts:
            if "@" in p and not draft.get("email"):
                draft["email"] = p
            elif re.fullmatch(r"\+?\d[\d\-\s()]{6,}\d", p) and not draft.get("phone"):
                draft["phone"] = re.sub(r"\s+", "", p)
            elif not draft.get("job_title") and _looks_like_job_title(p):
                draft["job_title"] = p[:100]
    explicit_title = bool(re.search(r"(?i)(?:job\s*title|title)\s*[:=]", text or ""))
    _parse_field_assignments(text, draft)
    if draft.get("job_title") and not _looks_like_job_title(str(draft.get("job_title"))):
        draft.pop("job_title", None)
    if not draft.get("email"):
        m = re.search(r"([\w.\-+]+@[\w.\-]+)", text or "")
        if m:
            draft["email"] = m.group(1).strip()
    if not draft.get("phone"):
        m = re.search(r"(\+?\d[\d\-\s()]{6,}\d)", text or "")
        if m:
            draft["phone"] = re.sub(r"\s+", "", m.group(1).strip())
    # Unlabeled leftover → job title ONLY when phone or email also present,
    # or user explicitly labeled title / job title.
    if not draft.get("job_title"):
        leftover = text or ""
        if draft.get("email"):
            leftover = leftover.replace(draft["email"], " ")
        if draft.get("phone"):
            leftover = re.sub(re.escape(draft["phone"]), " ", leftover, flags=re.I)
            leftover = re.sub(r"\+?\d[\d\-\s()]{6,}\d", " ", leftover)
        leftover = re.sub(
            r"(?i)\b(email|phone|mobile|cellular|job\s*title|title)\s*[:=]?",
            " ",
            leftover,
        )
        leftover = re.sub(r"[,|;]+", " ", leftover).strip()
        leftover = re.sub(r"\s{2,}", " ", leftover)
        allow_title = explicit_title or bool(draft.get("email") or draft.get("phone"))
        if (
            allow_title
            and leftover
            and not re.fullmatch(r"[\d\s+\-()]+", leftover)
            and _looks_like_job_title(leftover)
        ):
            draft["job_title"] = leftover[:100]
    after = (draft.get("email"), draft.get("phone"), draft.get("job_title"))
    return after != before and any(after)


_STREET_TYPE_RE = re.compile(
    r"\b(road|rd|street|st|avenue|ave|drive|dr|lane|ln|court|ct|boulevard|blvd|"
    r"way|circle|cir|place|pl|terrace|ter|highway|hwy|parkway|pkwy|"
    r"nagar|layout|floor|block|sector|cross|main)\b",
    re.I,
)


def _looks_like_address(text: str) -> bool:
    """Accept US/IN street lines with or without commas (e.g. '22 Landdorf Drive Madison WI 53705')."""
    t = (text or "").strip()
    if len(t) < 6:
        return False
    if _yes_no(t) is not None:
        return False
    if "@" in t:
        return False
    # Pure phone-like digit runs (not house# + ZIP on a street line)
    digits_only = re.sub(r"[\s\-()+]", "", t)
    if digits_only.isdigit() and 8 <= len(digits_only) <= 15:
        return False
    if "," in t:
        return True
    if _STREET_TYPE_RE.search(t):
        return True
    # House number + words + ZIP (common US paste without street-type word)
    if re.search(r"^\d{1,6}\s+[A-Za-z].+\b\d{5}(?:-\d{4})?\b", t):
        return True
    # House number + at least 2 words (street + city)
    if re.match(r"^\d{1,6}\s+[A-Za-z][\w.\-]*\s+[A-Za-z]", t):
        return True
    return False


def _parse_address_line(text: str) -> Tuple[str, str, str, str]:
    """Split Street / City / State / ZIP from a free-form one-line address."""
    raw = (text or "").strip()
    parts = [p.strip() for p in re.split(r"[|,]", raw) if p.strip()]
    if len(parts) >= 2:
        addr = parts[0]
        city = parts[1] if len(parts) > 1 else ""
        state = parts[2] if len(parts) > 2 else ""
        zipcode = parts[3] if len(parts) > 3 else ""
        # "City ST 53705" packed into one comma segment
        if len(parts) == 2:
            m = re.match(
                r"^(?P<city>.+?)\s+(?P<state>[A-Za-z]{2})\s+(?P<zip>\d{5}(?:-\d{4})?)$",
                parts[1].strip(),
            )
            if m:
                city, state, zipcode = m.group("city"), m.group("state").upper(), m.group("zip")
        return addr, city, state, zipcode

    tokens = raw.split()
    zipcode = ""
    state = ""
    if len(tokens) >= 2 and re.fullmatch(r"\d{5}(?:-\d{4})?", tokens[-1] or ""):
        zipcode = tokens[-1]
        tokens = tokens[:-1]
    if len(tokens) >= 2 and re.fullmatch(r"[A-Za-z]{2}", tokens[-1] or ""):
        state = tokens[-1].upper()
        tokens = tokens[:-1]
    street_idx = -1
    for i, tok in enumerate(tokens):
        if _STREET_TYPE_RE.fullmatch(tok):
            street_idx = i
    if street_idx >= 0 and street_idx + 1 < len(tokens):
        addr = " ".join(tokens[: street_idx + 1])
        city = " ".join(tokens[street_idx + 1 :])
        return addr, city, state, zipcode
    if len(tokens) >= 3:
        # Fallback: first N-1 tokens street-ish, last token city
        addr = " ".join(tokens[:-1])
        city = tokens[-1]
        return addr, city, state, zipcode
    return raw, "", state, zipcode


def _looks_like_account_name(text: str) -> bool:
    t = (text or "").strip()
    if len(t) < 2 or _yes_no(t) is not None:
        return False
    if "@" in t:
        return False
    if re.fullmatch(r"\+?\d[\d\-\s()]{6,}", t):
        return False
    return True


def _save_details_and_ask_address(
    user: str, draft: Dict[str, Any], cid: str, text: str, *, base_fn
) -> Dict[str, Any]:
    _parse_loose_details(text, draft)
    upd = _update_contact_details(
        cid,
        email=(draft.get("email") or "").strip(),
        phone=(draft.get("phone") or "").strip(),
        job_title=(draft.get("job_title") or "").strip(),
        username=user,
    )
    bits = []
    if draft.get("phone"):
        bits.append(f"Phone **{draft['phone']}**")
    if draft.get("email"):
        bits.append(f"Email **{draft['email']}**")
    if draft.get("job_title"):
        bits.append(f"Title **{draft['job_title']}**")
    draft["phase"] = "ask_address"
    _save_draft(user, draft)
    if not bits:
        note = "I didn’t catch phone/email/title in that message."
    elif upd.get("ok"):
        note = "Saved " + ", ".join(bits) + "."
    else:
        note = f"Could not save details: {upd.get('summary')}"
    return base_fn(
        reply=(
            f"{note}\n\n"
            "Do you want to **create/attach an address**?\n"
            "- **Yes** or paste the address now (Street, City, State, ZIP)\n"
            "- **No**"
        ),
        action_taken="contact_details_saved",
    )


def _handle_post_create(user: str, draft: Dict[str, Any], text: str) -> Dict[str, Any]:
    """After contact saved: more details → address → account associate."""
    phase = draft.get("phase") or "ask_more_details"
    contact = draft.get("contact") or {}
    cid = contact.get("Id") or ""
    fn = contact.get("First Name") or draft.get("first_name") or ""
    ln = contact.get("Last Name") or draft.get("last_name") or ""

    def _base(**extra: Any) -> Dict[str, Any]:
        out = {
            "active_user": user,
            "mode": "lab",
            "engine": "contact-assistant",
        }
        out.update(extra)
        return out

    # --- optional phone/email/job ---
    if phase == "ask_more_details":
        yn = _yes_no(text)
        if yn is False:
            draft["phase"] = "ask_address"
            _save_draft(user, draft)
            return _base(
                reply=(
                    f"OK — keeping **{fn} {ln}** with name only for now.\n\n"
                    "Do you want to **create/attach an address** to this contact?\n"
                    "- **Yes** or paste address now\n"
                    "- **No**"
                ),
                action_taken="contact_skip_details",
            )
        # User may paste details directly (no need to say Yes first)
        if yn is True:
            # If "yes" alone → ask for details; if "yes" + details, save now
            if _parse_loose_details(text, draft) and any(
                draft.get(k) for k in ("email", "phone", "job_title")
            ):
                return _save_details_and_ask_address(user, draft, cid, text, base_fn=_base)
            draft["phase"] = "collect_details"
            _save_draft(user, draft)
            return _base(
                reply=(
                    "Send phone / email / job title in one line, e.g.\n"
                    "`7878656543 john.dou@gmail.com CRM Specialist`"
                ),
            )
        if _parse_loose_details(text, draft):
            return _save_details_and_ask_address(user, draft, cid, text, base_fn=_base)
        return _base(
            reply=(
                f"Contact **{fn} {ln}** (`{cid}`) is created.\n\n"
                "Add phone / email / job title now (paste them), or reply **No** to skip."
            ),
        )

    if phase == "collect_details":
        if not _parse_loose_details(text, draft) or not any(
            draft.get(k) for k in ("email", "phone", "job_title")
        ):
            return _base(
                reply=(
                    "I only accept phone, email, and/or job title here "
                    "(e.g. `7878656543 john@x.com Manager`).\n"
                    "Or reply **No** to skip."
                ),
            )
        return _save_details_and_ask_address(user, draft, cid, text, base_fn=_base)

    # --- address ---
    if phase == "ask_address":
        yn = _yes_no(text)
        if yn is False:
            draft["phase"] = "ask_associate"
            _save_draft(user, draft)
            return _base(
                reply=(
                    "Associate this contact with an account?\n"
                    "- **Yes** or paste the **Account Name** now\n"
                    "- **No** — leave as is / ask for anything else"
                ),
            )
        if yn is True and not _looks_like_address(text):
            draft["phase"] = "collect_address"
            _save_draft(user, draft)
            return _base(
                reply=(
                    "Share the address in one line, e.g. "
                    "`22 Landdorf Drive Madison WI 53705` "
                    "or `12 MG Road, Bengaluru, KA, 560001`"
                ),
            )
        if _looks_like_address(text):
            draft["phase"] = "collect_address"
            _save_draft(user, draft)
            return _handle_post_create(user, draft, text)
        return _base(
            reply="Paste an address now, or reply **Yes** / **No**.",
        )

    if phase == "collect_address":
        if not _looks_like_address(text):
            yn = _yes_no(text)
            if yn is False:
                draft["phase"] = "ask_associate"
                _save_draft(user, draft)
                return _handle_post_create(user, draft, "no")
            return _base(
                reply=(
                    "That doesn’t look like an address. Paste e.g. "
                    "`22 Landdorf Drive Madison WI 53705` or "
                    "`12 MG Road, Bengaluru, KA, 560001`, or **No** to skip."
                ),
            )
        addr, city, state, zipcode = _parse_address_line(text)
        att = _attach_address(cid, addr, city, state, zipcode, username=user)
        draft["phase"] = "ask_associate"
        _save_draft(user, draft)
        note = "Address attached." if att.get("ok") else f"Address save issue: {att.get('summary')}"
        return _base(
            reply=(
                f"{note}\n\n"
                "Do you want to associate this contact with an **existing account**, "
                "or **create a new account** and associate?\n"
                "- **Yes** — then share the Account Name\n"
                "- **No** — leave as is, or ask for any other assistance"
            ),
            action_taken="contact_address_done",
        )

    # --- account associate ---
    if phase == "ask_associate":
        yn = _yes_no(text)
        if yn is False:
            clear_draft(user)
            return _base(
                reply=f"OK — left **{fn} {ln}** without an account link.\n\n{_ANYTHING_ELSE}",
                action_taken="contact_done",
            )
        if yn is True:
            # "yes Alpha Telecom..." → use remainder as account name if present
            rest = re.sub(r"(?i)^\s*yes[,.\s:-]*", "", text).strip()
            if rest and _looks_like_account_name(rest):
                draft["phase"] = "ask_account_name"
                _save_draft(user, draft)
                return _handle_post_create(user, draft, rest)
            draft["phase"] = "ask_account_name"
            _save_draft(user, draft)
            return _base(
                reply=(
                    "Please share the **Account Name**.\n"
                    "Existing → reuse; missing → create + associate (upsert)."
                ),
            )
        # User pasted account name without saying Yes
        if _looks_like_account_name(text):
            draft["phase"] = "ask_account_name"
            _save_draft(user, draft)
            return _handle_post_create(user, draft, text)
        return _base(
            reply=(
                "Associate with an account?\n"
                "- Paste the **Account Name** now, or **Yes** / **No**"
            ),
        )

    if phase == "ask_account_name":
        name = text.strip()
        m = re.search(r"(?:account(?:\s*name)?)\s*[:=]?\s*(.+)$", name, re.I)
        if m:
            name = m.group(1).strip().strip("\"'")
        if not name or _yes_no(name) is not None:
            return _base(reply="Please type the **Account Name** (e.g. `Alpha Telecom Ph2AI Demo`).")
        upsert = _resolve_or_create_account(name, user)
        if not upsert.get("ok") or not upsert.get("Id"):
            return _base(
                reply=(
                    f"{upsert.get('summary') or 'Account upsert failed.'}\n"
                    "Try another Account Name, or say **no** to skip."
                ),
            )
        link = _link_contact_to_account(cid, upsert["Id"], username=user)
        clear_draft(user)
        created_bit = (
            "created new account and linked"
            if upsert.get("created")
            else "linked to existing account"
        )
        if not link.get("ok"):
            return _base(
                reply=(
                    f"Account **{upsert.get('Name')}** (`{upsert.get('Id')}`) is ready, "
                    f"but linking failed.\n{link.get('summary')}\n\n{_ANYTHING_ELSE}"
                ),
            )
        return _base(
            reply=(
                f"Done — contact **{fn} {ln}** {created_bit} "
                f"**{upsert.get('Name')}** (`{upsert.get('Id')}`).\n\n{_ANYTHING_ELSE}"
            ),
            action_taken="contact_associated",
            data={"contact_id": cid, "account": upsert},
        )

    clear_draft(user)
    return _base(reply=_ANYTHING_ELSE)


def process_contact_message(message: str, login: str) -> Dict[str, Any]:
    """Step flow: name → create → optional details → address → account.

    Returns {"switch_away": True, ...} when the message is clearly another Lab topic
    so the lab agent can clear the draft and route elsewhere.
    """
    user = (login or "TRAINEE00").upper()
    text = (message or "").strip()
    lower = text.lower()

    if lower in {"cancel", "never mind", "stop", "abort"}:
        clear_draft(user)
        return {
            "reply": f"Cancelled.\n\n{_ANYTHING_ELSE}",
            "active_user": user,
            "mode": "lab",
            "engine": "contact-assistant",
        }

    draft = _load_draft(user)
    post_phases = {
        "ask_more_details",
        "collect_details",
        "ask_address",
        "collect_address",
        "ask_associate",
        "ask_account_name",
        "done",
    }

    # Different Lab topic → leave contact flow (contact already saved if post-create)
    if draft and is_switch_away_intent(text) and not is_contact_intent(text):
        clear_draft(user)
        return {
            "switch_away": True,
            "active_user": user,
            "mode": "lab",
            "engine": "contact-assistant",
        }

    # Explicit new create → drop leftover unfinished post-create draft
    if is_contact_intent(text) and draft.get("phase") in post_phases:
        clear_draft(user)
        draft = {}

    if draft.get("phase") in post_phases - {"done"}:
        return _handle_post_create(user, draft, text)

    # Start / continue name collection
    if not draft or is_contact_intent(text):
        if not draft or draft.get("phase") != "ask_name":
            draft = {"active": True, "phase": "ask_name"}
        fn, ln = _parse_name_from_message(text)
        if fn:
            draft["first_name"] = fn
        if ln:
            draft["last_name"] = ln
        _save_draft(user, draft)
        if not draft.get("first_name") or not draft.get("last_name"):
            return {
                "reply": _ask_for_name(user),
                "active_user": user,
                "mode": "lab",
                "engine": "contact-assistant",
                "action_taken": "contact_ask_name",
            }

    draft["active"] = True
    draft.setdefault("phase", "ask_name")
    _parse_field_assignments(text, draft)
    if not draft.get("first_name") or not draft.get("last_name"):
        fn, ln = _parse_name_from_message(text)
        if fn and not draft.get("first_name"):
            draft["first_name"] = fn
        if ln and not draft.get("last_name"):
            draft["last_name"] = ln
    _save_draft(user, draft)

    if not draft.get("first_name") or not draft.get("last_name"):
        return {
            "reply": _ask_for_name(user),
            "active_user": user,
            "mode": "lab",
            "engine": "contact-assistant",
            "action_taken": "contact_ask_name",
        }

    fn, ln = draft["first_name"].strip(), draft["last_name"].strip()
    result = create_contact_record(
        first_name=fn,
        last_name=ln,
        account_id="",
        account_name="",
        email="",
        phone="",
        job_title="",
        username=user,
    )
    if not result.get("ok"):
        clear_draft(user)
        return {
            "reply": f"Could not save the Contact.\n\n{result.get('summary') or result}",
            "active_user": user,
            "mode": "lab",
            "engine": "contact-assistant",
            "action_taken": "contact_create_failed",
        }

    cid = result.get("Id")
    draft = {
        "active": True,
        "phase": "ask_more_details",
        "contact": {"Id": cid, "First Name": fn, "Last Name": ln},
        "first_name": fn,
        "last_name": ln,
    }
    _save_draft(user, draft)
    return {
        "reply": (
            f"Contact **{fn} {ln}** (`{cid}`) is created.\n\n"
            "Add phone / email / job title now — paste them in one line "
            "(no need to say Yes first), e.g. `7878656543 john@x.com Manager`.\n"
            "Or reply **No** to skip."
        ),
        "active_user": user,
        "mode": "lab",
        "engine": "contact-assistant",
        "action_taken": "contact_created",
        "data": result,
    }
