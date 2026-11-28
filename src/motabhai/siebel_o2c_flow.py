"""Guided Opportunity → Quote → Order → Asset flow for Trainee Lab chat.

Uses SQL spine (REST Integration Objects lack reliable user keys / Order IO).
Steps mirror classroom Auto Quote / Auto Order / Auto Asset buttons.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from motabhai.siebel_tools import _resolve_account_id, execute_siebel_tool

logger = logging.getLogger(__name__)

_DRAFTS: Dict[str, Dict[str, Any]] = {}
_DRAFT_DIR = Path(os.getenv("SIEBEL_LAB_DRAFT_DIR", r"C:\Dev\Ph2AI\data\lab_drafts"))
_SQLPLUS = os.getenv("SIEBEL_SQLPLUS", r"C:\app\oracle\product\19.0.0\dbhome_1\bin\sqlplus.exe")
_DB = os.getenv("SIEBEL_DB_CONN", "SIEBEL/SIEBEL123@127.0.0.1:1521/SIEBDB")

_PRICE_LIST_ID = "1-TRN-PLST-01"
_PRICE_LIST_NAME = "Standard Telecom Price List"
_DEFAULT_PRODUCT = {"id": "1-DZO", "name": "Business Broadband 100", "price": 60}
_PRODUCTS = {
    "business broadband 100": _DEFAULT_PRODUCT,
    "bb100": _DEFAULT_PRODUCT,
    "bb-100": _DEFAULT_PRODUCT,
    "broadband 100": _DEFAULT_PRODUCT,
    "business broadband 200": {"id": "1-DZY", "name": "Business Broadband 200", "price": 100},
    "bb200": {"id": "1-DZY", "name": "Business Broadband 200", "price": 100},
    "managed business router": {"id": "1-E0I", "name": "Managed Business Router", "price": 120},
    "router": {"id": "1-E0I", "name": "Managed Business Router", "price": 120},
    "broadband installation": {"id": "1-E08", "name": "Broadband Installation", "price": 50},
    "installation": {"id": "1-E08", "name": "Broadband Installation", "price": 50},
}

_ANYTHING_ELSE = "Do you need help with anything else?"


def _draft_path(login: str) -> Path:
    _DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", (login or "TRAINEE00").upper())
    return _DRAFT_DIR / f"o2c_{safe}.json"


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
        logger.warning("Could not persist o2c draft: %s", e)


def clear_draft(login: str) -> None:
    key = (login or "").upper()
    _DRAFTS.pop(key, None)
    try:
        p = _draft_path(key)
        if p.is_file():
            p.unlink()
    except Exception:
        pass


def has_draft(login: str) -> bool:
    return bool(_load_draft(login))


def is_o2c_intent(message: str) -> bool:
    m = (message or "").lower()
    # Normalize fancy arrows/dashes from UI chips
    m = (
        m.replace("→", " to ")
        .replace("➔", " to ")
        .replace("—", " to ")
        .replace("–", " to ")
        .replace("→", " to ")
    )
    keys = (
        "create opportunity",
        "create an opportunity",
        "new opportunity",
        "convert this opty",
        "convert opty",
        "convert opportunity",
        "auto quote",
        "auto order",
        "auto asset",
        "opportunity to quote",
        "opty to quote",
        "quote to order",
        "order to asset",
        "opp to quote",
        "opp to order",
        "opp to asset",
        "opty to order",
        "opty to asset",
        "opportunity to order",
        "opportunity to asset",
        "opp → quote",
        "opportunity → quote",
        "walk opportunity",
        "guide me through opportunity",
        "create opty",
        "commercial spine",
        "o2c",
    )
    if any(k in m for k in keys):
        return True
    if "opportunity" in m and any(w in m for w in ("create", "new", "convert", "quote", "order", "asset")):
        return True
    # Chip text: "Opp — Order — Asset" / "Opp to Order to Asset"
    if re.search(r"\bopp(ortunity|ty)?\b", m) and "order" in m and "asset" in m:
        return True
    return False


def _sql(sql: str) -> str:
    proc = subprocess.run(
        [_SQLPLUS, "-S", _DB],
        input=sql,
        capture_output=True,
        text=True,
        timeout=90,
    )
    return (proc.stdout or "") + (proc.stderr or "")


def _esc(val: str) -> str:
    return (val or "").replace("'", "''")


def _yes(message: str) -> bool:
    m = (message or "").strip().lower()
    return m in {"y", "yes", "yeah", "yep", "ok", "okay", "sure", "do it", "proceed", "continue", "submit", "verify", "convert"}


def _no(message: str) -> bool:
    m = (message or "").strip().lower()
    return m in {"n", "no", "nope", "skip", "leave it", "leave it as is", "cancel", "stop"}


def _postn_for(login: str) -> str:
    out = _sql(
        f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0
SELECT NVL(C.PR_HELD_POSTN_ID,'0-5220') FROM SIEBEL.S_USER U
 JOIN SIEBEL.S_CONTACT C ON C.ROW_ID=U.ROW_ID
 WHERE U.LOGIN='{_esc(login)}';
EXIT
"""
    )
    for line in out.splitlines():
        line = line.strip()
        if line and not line.startswith("SELECT") and "ORA-" not in line:
            return line
    return "0-5220"


def _resolve_account(name: str, login: str) -> Tuple[str, str]:
    """Return (account_id, account_name). Upsert if missing."""
    name = (name or "").strip()
    if not name:
        return "", ""
    aid = _resolve_account_id(name, login, login) or ""
    if aid:
        return aid, name
    # SQL lookup
    out = _sql(
        f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0
SELECT ROW_ID||'|'||NAME FROM SIEBEL.S_ORG_EXT
 WHERE UPPER(NAME)=UPPER('{_esc(name)}') AND ROWNUM=1;
EXIT
"""
    )
    for line in out.splitlines():
        line = line.strip()
        if "|" in line:
            parts = line.split("|", 1)
            return parts[0], parts[1]
    # create via tool
    result = execute_siebel_tool(
        "create_account",
        {"name": name, "location": "Lab", "description": f"Created during O2C by {login}"},
        username=login,
    )
    item = (result or {}).get("item") or {}
    aid = item.get("Id") or ""
    if not aid:
        # SQL create minimal account party
        aid = f"1-LABA{uuid.uuid4().hex[:7].upper()}"
        _sql(
            f"""
SET DEFINE OFF
INSERT INTO SIEBEL.S_PARTY (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ADMIN_ADJ_FLG, ED_DELETED_FLG, ED_ENABLED_FLG, PARTY_TYPE_CD, PARTY_UID, ROOT_PARTY_FLG, NAME
) VALUES (
  '{aid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'N','N','Y','Organization','{aid}','N','{_esc(name)}'
);
INSERT INTO SIEBEL.S_ORG_EXT (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  PAR_ROW_ID, BU_ID, NAME, LOC, CUST_STAT_CD
) VALUES (
  '{aid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '{aid}', '0-R9NH', '{_esc(name)}', 'Lab', 'Active'
);
COMMIT;
EXIT
"""
        )
    return aid, name


def _resolve_product(text: str) -> Dict[str, Any]:
    m = (text or "").strip().lower()
    if not m:
        return dict(_DEFAULT_PRODUCT)
    for key, prod in _PRODUCTS.items():
        if key in m:
            return dict(prod)
    # bare name match
    out = _sql(
        f"""
SET HEADING OFF FEEDBACK OFF PAGESIZE 0
SELECT P.ROW_ID||'|'||P.NAME||'|'||NVL(I.STD_PRI_UNIT,0)
  FROM SIEBEL.S_PROD_INT P
  LEFT JOIN SIEBEL.S_PRI_LST_ITEM I ON I.PROD_ID=P.ROW_ID AND I.PRI_LST_ID='{_PRICE_LIST_ID}'
 WHERE UPPER(P.NAME) LIKE UPPER('%{_esc(text.strip())}%') AND ROWNUM=1;
EXIT
"""
    )
    for line in out.splitlines():
        if "|" in line:
            pid, pname, price = line.strip().split("|", 2)
            try:
                pr = float(price)
            except Exception:
                pr = 60.0
            return {"id": pid, "name": pname, "price": pr}
    return dict(_DEFAULT_PRODUCT)


def _parse_fields(message: str, draft: Dict[str, Any]) -> None:
    text = message or ""
    m = re.search(r"(?:account(?:\s*name)?)\s*[:=]\s*[\"']?([^\"'\n,]+)", text, re.I)
    if m:
        draft["account_name"] = m.group(1).strip()
    m = re.search(r"(?:oppty|opty|opportunity)(?:\s*name)?\s*[:=]\s*[\"']?([^\"'\n,]+)", text, re.I)
    if m:
        draft["opty_name"] = m.group(1).strip()
    m = re.search(r"(?:product(?:\s*name)?)\s*[:=]\s*[\"']?([^\"'\n,]+)", text, re.I)
    if m:
        draft["product_name"] = m.group(1).strip()
    m = re.search(r"(?:price\s*list)\s*[:=]\s*[\"']?([^\"'\n,]+)", text, re.I)
    if m:
        draft["price_list_name"] = m.group(1).strip()
    # free-form: under Account X
    if not draft.get("account_name"):
        m = re.search(r"\bunder\s+([A-Za-z0-9][\w\s&\-.']+)$", text.strip(), re.I)
        if m:
            draft["account_name"] = m.group(1).strip()
    # "create opportunity Foo for Account Bar"
    if not draft.get("opty_name"):
        m = re.search(
            r"(?:opportunity|opty)\s+(.+?)(?:\s+for\s+|\s+under\s+|\s+account\s+|$)",
            text,
            re.I,
        )
        if m:
            name = m.group(1).strip(" .")
            if name.lower() not in {"", "please", "now", "an", "a", "new"}:
                draft["opty_name"] = name
    if not draft.get("account_name"):
        m = re.search(r"(?:for|under|account)\s+([A-Za-z0-9][\w\s&\-.']+)", text, re.I)
        if m:
            cand = m.group(1).strip(" .")
            if cand.lower() not in {"me", "us", "an opportunity", "opportunity"}:
                draft["account_name"] = cand


def _create_opportunity(draft: Dict[str, Any], login: str) -> Dict[str, Any]:
    aid, aname = _resolve_account(draft.get("account_name") or "", login)
    if not aid:
        return {"ok": False, "error": "Account Name is required."}
    opty_name = (draft.get("opty_name") or f"{aname} - Lab Broadband Opportunity").strip()
    prod = _resolve_product(draft.get("product_name") or "")
    postn = _postn_for(login)
    oid = f"1-LABO{uuid.uuid4().hex[:7].upper()}"
    sql = f"""
SET DEFINE OFF
INSERT INTO SIEBEL.S_OPTY (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  BU_ID, CLOSED_FLG, EXEC_PRIORITY_FLG, HST_AFFL_FLG, INACTIVE_FLG, NAME,
  ONDEMAND_SYNC_FLG, PR_BU_DNRM_FLG, PR_BU_MANL_FLG, PR_BU_SYS_FLG, REVN_SPLIT_FLG,
  SUM_COMMIT_FLG, TEMPLATE_FLG, CURCY_CD, STATUS_CD, PR_DEPT_OU_ID, PR_POSTN_ID,
  SUM_REVN_AMT, SUM_WIN_PROB, SECURE_FLG
) VALUES (
  '{oid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '0-R9NH', 'N', 'N', 'N', 'N', '{_esc(opty_name)}',
  'N', 'N', 'N', 'N', 'N',
  'N', 'N', 'USD', 'Open', '{aid}', '{postn}',
  {float(prod['price'])}, 50, 'N'
);
INSERT INTO SIEBEL.S_OPTY_BU (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  BU_ID, OPTY_ID, OPTY_INACTIVE_FLG, OPTY_NAME, SUM_COMMIT_FLG, SYNC_STATUS_CD,
  SUM_COST_AMT, SUM_DOWNSIDE_AMT, SUM_EFFECTIVE_DT, SUM_MARGIN_AMT, SUM_REVN_AMT, SUM_UPSIDE_AMT, SUM_WIN_PROB
) VALUES (
  '{oid}B', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '0-R9NH', '{oid}', 'N', '{_esc(opty_name)[:100]}', 'N', 'SYNC_ON',
  0, 0, TRUNC(SYSDATE), 0, {float(prod['price'])}, 0, 50
);
INSERT INTO SIEBEL.S_OPTY_POSTN (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  COMMITTED_FLG, EST_CMPNS_FLG, FCST_CLS_DT, FCST_PROB, FCST_REVN,
  OPTY_BU_ID, OPTY_CLOSED_FLG, OPTY_ID, OPTY_INACTIVE_FLG, OPTY_NAME,
  POSITION_ID, PRIORITY_FLG, ROW_STATUS, SUM_COMMIT_FLG,
  CREDIT_ALLC_PCT, FCST_REVN_CURCY_CD, STATUS, SUM_REVN_AMT, SUM_WIN_PROB, SUM_EFFECTIVE_DT
) VALUES (
  '{oid}P', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'N', 'N', TRUNC(SYSDATE), 50, {float(prod['price'])},
  '0-R9NH', 'N', '{oid}', 'N', '{_esc(opty_name)[:100]}',
  '{postn}', 'N', 'N', 'N',
  100, 'USD', 'ASSIGNED', {float(prod['price'])}, 50, TRUNC(SYSDATE)
);
COMMIT;
EXIT
"""
    out = _sql(sql)
    if "ORA-" in out.upper() and "COMMIT" not in out.upper():
        logger.error("create opty SQL error: %s", out[-500:])
        return {"ok": False, "error": out[-300:]}
    draft.update(
        {
            "account_id": aid,
            "account_name": aname,
            "opty_id": oid,
            "opty_name": opty_name,
            "product_id": prod["id"],
            "product_name": prod["name"],
            "product_price": prod["price"],
            "step": "await_convert_quote",
        }
    )
    return {"ok": True, "opty_id": oid, "opty_name": opty_name, "account_name": aname, "product": prod}


def _auto_quote(draft: Dict[str, Any], login: str) -> Dict[str, Any]:
    qid = f"1-LABQ{uuid.uuid4().hex[:7].upper()}"
    qnum = f"LAB-Q-{uuid.uuid4().hex[:6].upper()}"
    qi = f"{qid}I"
    pl_name = (draft.get("price_list_name") or _PRICE_LIST_NAME).strip()
    pl_id = _PRICE_LIST_ID
    if "simple" in pl_name.lower() and "standard" not in pl_name.lower():
        # classroom only has Standard Telecom — map Simple → Standard
        pl_name = _PRICE_LIST_NAME
    price = float(draft.get("product_price") or 60)
    sql = f"""
SET DEFINE OFF
INSERT INTO SIEBEL.S_DOC_QUOTE (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ACTIVE_CFG_FLG, BU_ID, CRDT_CHK_PASSD_FLG, NAME, NEW_PROD_GROUP_FLG, OPEN_ORDER_FLG,
  PRD_GRP_DIRTY_FLG, QUOTE_NUM, REV_NUM, TEMPLATE_FLG, TEST_QUOTE_FLG,
  TARGET_OU_ID, OPTY_ID, PRI_LST_ID, STAT_CD, CURCY_CD, DESC_TEXT
) VALUES (
  '{qid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'N', '0-R9NH', 'Y', '{_esc(draft.get("opty_name") or "Lab Quote")}', 'N', 'N',
  'N', '{qnum}', 1, 'N', 'N',
  '{draft["account_id"]}', '{draft["opty_id"]}', '{pl_id}', 'In Progress', 'USD',
  'Lab Auto Quote via Ph2AI chat by {_esc(login)}'
);
INSERT INTO SIEBEL.S_DOC_QUOTE_BU (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  BU_ID, DOC_QTE_NUM, DOC_QTE_REV_NUM, DOC_QUOTE_ID, DOC_QUOTE_NAME
) VALUES (
  '{qid}B', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '0-R9NH', '{qnum}', 1, '{qid}', '{_esc((draft.get("opty_name") or "Lab")[:50])}'
);
INSERT INTO SIEBEL.S_QUOTE_ITEM (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ALW_PART_SHIP_FLG, BILLABLE_FLG, DISCNT_SRC_CD, EXCL_PRICING_FLG, FCST_FLG, LATE_FLG,
  LN_NUM, MSQ_PRDCFG_VLD_FLG, OVRD_REPRICE_FLG, PROMO_ITEM_FLG, SD_ID, SINGLE_SRC_FLG,
  THIRD_PARTY_FLG, TIER_PRI_FLG, PROD_ID, QTY_REQ, UNIT_PRI, NET_PRI, ROOT_QUOTE_ITEM_ID
) VALUES (
  '{qi}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'Y','Y','None','N','Y','N', 1, 'Y','N','N', '{qid}', 'N', 'N','N',
  '{draft["product_id"]}', 1, {price}, {price}, '{qi}'
);
COMMIT;
EXIT
"""
    out = _sql(sql)
    if "ORA-" in out and "COMMIT" not in out:
        return {"ok": False, "error": out[-300:]}
    draft.update(
        {
            "quote_id": qid,
            "quote_num": qnum,
            "quote_item_id": qi,
            "price_list_id": pl_id,
            "price_list_name": pl_name,
            "step": "await_verify_quote",
        }
    )
    return {"ok": True, "quote_id": qid, "quote_num": qnum}


def _auto_order(draft: Dict[str, Any], login: str) -> Dict[str, Any]:
    oid = f"1-LABR{uuid.uuid4().hex[:7].upper()}"
    onum = f"LAB-O-{uuid.uuid4().hex[:6].upper()}"
    oi = f"{oid}I"
    postn = _postn_for(login)
    price = float(draft.get("product_price") or 60)
    sql = f"""
SET DEFINE OFF
UPDATE SIEBEL.S_DOC_QUOTE SET STAT_CD='Order Placed', MODIFICATION_NUM=MODIFICATION_NUM+1, LAST_UPD=SYSDATE
 WHERE ROW_ID='{draft["quote_id"]}';
INSERT INTO SIEBEL.S_ORDER (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ACTIVE_FLG, ALW_PART_SHIP_FLG, APPROVED_FLG, AUTO_RECV_FLG, BILLABLE_FLG, BU_ID,
  CRDT_CHK_PASSD_FLG, DISPLAY_LINE_FLG, DOCNUM_GNRTD_FLG, EXMPT_APP_FLG, EXP_TO_ICTXN_FLG,
  FREEZE_FLG, FULFIL_LOCKED_FLG, HOLD_FLG, MANUAL_FLG, NEED_NETCHANGE_FLG, ORDER_CAT_CD,
  ORDER_NUM, ORDER_TYPE_ID, PR_REP_DNRM_FLG, PR_REP_MANL_FLG, PR_REP_SYS_FLG, REV_NUM,
  STATUS_CHG_FLG, TAX_EXEMPT_FLG, TEST_ORDER_FLG, TRACK_REV_FLG,
  ACCNT_ID, PRI_LST_ID, QUOTE_ID, STATUS_CD, ORDER_DT, CURCY_CD, PR_POSTN_ID
) VALUES (
  '{oid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'Y','Y','Y','N','Y','0-R9NH',
  'Y','Y','N','N','N',
  'N','N','N','N','N','Sales',
  '{onum}', '0-D14E', 'N','N','N', 1,
  'N','N','N','N',
  '{draft["account_id"]}', '{draft["price_list_id"]}', '{draft["quote_id"]}', 'Open', SYSDATE, 'USD', '{postn}'
);
INSERT INTO SIEBEL.S_ORDER_BU (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  BU_ID, ORDER_CAT_CD, ORDER_ID, ORDER_NUM
) VALUES (
  '{oid}B', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0', '0-R9NH', 'Sales', '{oid}', '{onum}'
);
INSERT INTO SIEBEL.S_ORDER_ITEM (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ALW_PART_SHIP_FLG, AUTO_RECV_FLG, BILLABLE_FLG, CANCEL_FLG, COMPLMNTRY_FLG, CUSTOMIZED_FLG,
  DISCNT_SRC_CD, DISPLAY_FLG, EXCL_PRICING_FLG, HOLD_FLG, LATE_FLG, LN_NUM, LOANER_FLG,
  ORDER_ID, OVERALL_DIM_FLG, OVRD_REPRICE_FLG, PROCESSED_FLG, PROMO_ITEM_FLG, ROLLUP_FLG,
  SHIP_COMPLETE_FLG, SHIP_TOGETHER_FLG, SINGLE_SRC_FLG, SOLN_VALID_FLG, WRNTY_RCVR_FLG,
  PROD_ID, QTY_REQ, UNIT_PRI, STATUS_CD, ROOT_ORDER_ITEM_ID, QUOTE_ITEM_ID
) VALUES (
  '{oi}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  'Y','N','Y','N','N','N',
  'None','Y','N','N','N', 1, 'N',
  '{oid}', 'N','N','N','N','N',
  'N','N','N','Y','N',
  '{draft["product_id"]}', 1, {price}, 'Open', '{oi}', '{draft["quote_item_id"]}'
);
COMMIT;
EXIT
"""
    out = _sql(sql)
    if "ORA-" in out and "COMMIT" not in out:
        return {"ok": False, "error": out[-300:]}
    draft.update({"order_id": oid, "order_num": onum, "order_item_id": oi, "step": "await_verify_order"})
    return {"ok": True, "order_id": oid, "order_num": onum}


def _complete_and_asset(draft: Dict[str, Any], login: str) -> Dict[str, Any]:
    aid = f"1-LABS{uuid.uuid4().hex[:7].upper()}"
    anum = f"LAB-AST-{uuid.uuid4().hex[:6].upper()}"
    aname = f"{draft.get('account_name') or 'Lab'} - {draft.get('product_name') or 'Product'}"
    sql = f"""
SET DEFINE OFF
UPDATE SIEBEL.S_ORDER_ITEM SET STATUS_CD='Complete', PROCESSED_FLG='Y',
  MODIFICATION_NUM=MODIFICATION_NUM+1, LAST_UPD=SYSDATE
 WHERE ROW_ID='{draft["order_item_id"]}';
UPDATE SIEBEL.S_ORDER SET STATUS_CD='Complete',
  MODIFICATION_NUM=MODIFICATION_NUM+1, LAST_UPD=SYSDATE
 WHERE ROW_ID='{draft["order_id"]}';
INSERT INTO SIEBEL.S_ASSET (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ASSET_NUM, AUTO_SR_FLG, BU_ID, COMP_UND_WRNTY_FLG, CUSTOMIZABLE_FLG, DMNDNG_DR_FLG,
  FLEET_FLG, HH_CONSUMED_FLG, PROD_UND_WRNTY_FLG, REFERENCEABLE_FLG, SRL_NUM_VRFD_FLG,
  TEST_ASSET_FLG, UND_MFG_WRNTY_FLG, NAME, STATUS_CD, PROD_ID, OWNER_ACCNT_ID,
  ORIG_ORDER_ID, INSTALL_DT, SERIAL_NUM, ROOT_ASSET_ID, PR_POSTN_ID
) VALUES (
  '{aid}', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '{anum}', 'N', '0-R9NH', 'N','N','N',
  'N','N','N','N','N',
  'N','N', '{_esc(aname)[:100]}', 'Active', '{draft["product_id"]}', '{draft["account_id"]}',
  '{draft["order_id"]}', SYSDATE, '{anum}', '{aid}', '{_postn_for(login)}'
);
INSERT INTO SIEBEL.S_ASSET_BU (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ASSET_ID, ASSET_NUM, BU_ID
) SELECT '{aid}B', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0', '{aid}', '{anum}', '0-R9NH'
FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM SIEBEL.S_ASSET_BU WHERE ASSET_ID='{aid}' AND BU_ID='0-R9NH');
INSERT INTO SIEBEL.S_ASSET_POSTN (
  ROW_ID, CREATED, CREATED_BY, LAST_UPD, LAST_UPD_BY, MODIFICATION_NUM, CONFLICT_ID,
  ASSET_ID, ASSET_NUM, POSITION_ID, ASGN_DNRM_FLG, ASGN_MANL_FLG, ASGN_SYS_FLG
) SELECT '{aid}P', SYSDATE, '0-1', SYSDATE, '0-1', 0, '0',
  '{aid}', '{anum}', '{_postn_for(login)}', 'N', 'Y', 'N'
FROM DUAL WHERE NOT EXISTS (
  SELECT 1 FROM SIEBEL.S_ASSET_POSTN WHERE ASSET_ID='{aid}' AND POSITION_ID='{_postn_for(login)}'
);
COMMIT;
EXIT
"""
    out = _sql(sql)
    if "ORA-" in out and "COMMIT" not in out:
        return {"ok": False, "error": out[-300:]}
    draft.update({"asset_id": aid, "asset_num": anum, "asset_name": aname, "step": "done"})
    return {"ok": True, "asset_id": aid, "asset_num": anum, "asset_name": aname}


def process_o2c_message(message: str, login: str) -> Dict[str, Any]:
    login = (login or "TRAINEE00").upper()
    msg = (message or "").strip()
    lower = msg.lower()

    if lower in {"cancel", "stop", "reset", "start over"}:
        clear_draft(login)
        return {
            "reply": "Cleared the Opportunity→Asset draft. Say **create opportunity** to start again.",
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_cancelled",
        }

    draft = _load_draft(login)
    if not draft:
        draft = {"step": "collect", "login": login}
        _parse_fields(msg, draft)
        _save_draft(login, draft)

    step = draft.get("step") or "collect"

    # --- collect fields ---
    if step == "collect":
        _parse_fields(msg, draft)
        missing = []
        if not draft.get("account_name"):
            missing.append("Account Name")
        if not draft.get("opty_name"):
            missing.append("Opportunity Name")
        if missing:
            _save_draft(login, draft)
            return {
                "reply": (
                    "**New Opportunity → Quote → Order → Asset**\n\n"
                    "I need:\n"
                    + "\n".join(f"- **{m}**" for m in missing)
                    + "\n- Product (optional — default **Business Broadband 100**)\n\n"
                    "Example: `Account Name: Alpha Telecom Ph2AI Demo, Opportunity Name: Alpha Fiber Upgrade, Product: Business Broadband 100`"
                ),
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_fields",
            }
        if not draft.get("product_name"):
            draft["product_name"] = _DEFAULT_PRODUCT["name"]
        created = _create_opportunity(draft, login)
        if not created.get("ok"):
            clear_draft(login)
            return {
                "reply": f"Could not create Opportunity: `{created.get('error')}`. Try again.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_opty_failed",
            }
        _save_draft(login, draft)
        return {
            "reply": (
                f"Created Opportunity **{draft['opty_name']}** (`{draft['opty_id']}`) "
                f"under **{draft['account_name']}** with product **{draft['product_name']}**.\n\n"
                "Convert this opportunity into a **Quote** (Auto Quote)?\n"
                "- **Yes** — I will create the quote, set **Standard Telecom Price List**, and add the product line\n"
                "- **No** — leave the opportunity as is"
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_opty_created",
            "data": draft,
        }

    if step == "await_convert_quote":
        if _no(msg):
            clear_draft(login)
            return {
                "reply": f"Left Opportunity **{draft.get('opty_name')}** as is.\n\n{_ANYTHING_ELSE}",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_stopped_at_opty",
            }
        if not _yes(msg) and "quote" not in lower and "convert" not in lower:
            return {
                "reply": "Convert this opportunity into a Quote now? Reply **Yes** or **No**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_convert",
            }
        # optional price list in same message
        _parse_fields(msg, draft)
        draft.setdefault("price_list_name", _PRICE_LIST_NAME)
        q = _auto_quote(draft, login)
        if not q.get("ok"):
            return {
                "reply": f"Auto Quote failed: `{q.get('error')}`. Say **Yes** to retry or **cancel**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_quote_failed",
            }
        _save_draft(login, draft)
        return {
            "reply": (
                f"Auto Quote done — Quote **{draft['quote_num']}** (`{draft['quote_id']}`).\n"
                f"- Price List: **{draft['price_list_name']}**\n"
                f"- Line: **{draft['product_name']}** @ ${draft['product_price']}\n"
                f"- Status: **In Progress**\n\n"
                "Verify this quote (lines + price list look good)?\n- **Yes** / **No**"
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_quote_created",
            "data": draft,
        }

    if step == "await_verify_quote":
        if _no(msg):
            return {
                "reply": (
                    f"Quote **{draft.get('quote_num')}** left In Progress. "
                    "Say **Yes** when ready to verify, or **cancel**."
                ),
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_quote_not_verified",
            }
        if not _yes(msg) and "verify" not in lower and "submit" not in lower:
            return {
                "reply": "Verify the quote now? Reply **Yes** or **No**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_verify_quote",
            }
        draft["step"] = "await_submit_quote"
        _save_draft(login, draft)
        return {
            "reply": (
                f"Quote **{draft['quote_num']}** verified.\n\n"
                "Submit the quote (triggers **Auto Order**)?\n- **Yes** — create Order and share Order Id\n- **No**"
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_quote_verified",
        }

    if step == "await_submit_quote":
        if _no(msg):
            return {
                "reply": "OK — quote stays verified/In Progress. Say **Yes** to submit (Auto Order) when ready.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_quote_not_submitted",
            }
        if not _yes(msg) and "submit" not in lower and "order" not in lower:
            return {
                "reply": "Submit quote and run Auto Order? Reply **Yes** or **No**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_submit_quote",
            }
        o = _auto_order(draft, login)
        if not o.get("ok"):
            return {
                "reply": f"Auto Order failed: `{o.get('error')}`. Say **Yes** to retry.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_order_failed",
            }
        _save_draft(login, draft)
        return {
            "reply": (
                f"Quote submitted → **Auto Order** created.\n"
                f"- Order Number: **{draft['order_num']}**\n"
                f"- Order Id: `{draft['order_id']}`\n"
                f"- Status: **Open** (line Open)\n\n"
                "Verify the order looks good?\n- **Yes** / **No**"
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_order_created",
            "data": draft,
        }

    if step == "await_verify_order":
        if _no(msg):
            return {
                "reply": f"Order **{draft.get('order_num')}** left Open. Say **Yes** when ready to verify.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_order_not_verified",
            }
        if not _yes(msg) and "verify" not in lower and "submit" not in lower:
            return {
                "reply": "Verify the order now? Reply **Yes** or **No**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_verify_order",
            }
        draft["step"] = "await_submit_order"
        _save_draft(login, draft)
        return {
            "reply": (
                f"Order **{draft['order_num']}** verified.\n\n"
                "Submit the order? This will:\n"
                "1. Set line item status → **Complete**\n"
                "2. Set order header → **Complete**\n"
                "3. Trigger **Auto Asset** under the account\n\n"
                "Reply **Yes** to finish end-to-end, or **No**."
            ),
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_order_verified",
        }

    if step == "await_submit_order":
        if _no(msg):
            return {
                "reply": "OK — order stays Open. Say **Yes** to submit (Complete + Auto Asset) when ready.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_order_not_submitted",
            }
        if not _yes(msg) and "submit" not in lower and "complete" not in lower and "asset" not in lower:
            return {
                "reply": "Submit order (Complete lines/header + Auto Asset)? Reply **Yes** or **No**.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_ask_submit_order",
            }
        a = _complete_and_asset(draft, login)
        if not a.get("ok"):
            return {
                "reply": f"Complete/Auto Asset failed: `{a.get('error')}`. Say **Yes** to retry.",
                "active_user": login,
                "mode": "lab",
                "engine": "o2c-assistant",
                "action_taken": "o2c_asset_failed",
            }
        summary = (
            f"**Order completed end to end.**\n\n"
            f"- Opportunity: **{draft['opty_name']}** (`{draft['opty_id']}`)\n"
            f"- Quote: **{draft['quote_num']}** (`{draft['quote_id']}`)\n"
            f"- Order: **{draft['order_num']}** (`{draft['order_id']}`) — **Complete**\n"
            f"- Asset: **{draft['asset_name']}** (`{draft['asset_id']}` / {draft['asset_num']}) "
            f"under account **{draft['account_name']}**\n\n"
            f"{_ANYTHING_ELSE}"
        )
        clear_draft(login)
        return {
            "reply": summary,
            "active_user": login,
            "mode": "lab",
            "engine": "o2c-assistant",
            "action_taken": "o2c_completed",
            "data": {
                "opty_id": draft.get("opty_id"),
                "quote_id": draft.get("quote_id"),
                "order_id": draft.get("order_id"),
                "asset_id": draft.get("asset_id"),
            },
        }

    # unknown step — reset
    clear_draft(login)
    return {
        "reply": "O2C draft was in an unknown state and was cleared. Say **create opportunity** to start.",
        "active_user": login,
        "mode": "lab",
        "engine": "o2c-assistant",
        "action_taken": "o2c_reset",
    }
