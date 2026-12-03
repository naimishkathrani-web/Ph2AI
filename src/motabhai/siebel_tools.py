"""Siebel tool declarations and executors for Gemini Live + shared chat helpers."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from motabhai.siebel import SiebelClient, SiebelRestError

logger = logging.getLogger(__name__)
_client = SiebelClient()

SIEBEL_FUNCTION_DECLARATIONS: List[Dict[str, Any]] = [
    {
        "name": "query_accounts",
        "description": "List Siebel Accounts visible to the authenticated employee position.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "page_size": {"type": "INTEGER", "description": "Max accounts to return (default 8)"},
            },
        },
    },
    {
        "name": "query_contacts",
        "description": "List contacts under a Siebel Account name.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "account_name": {
                    "type": "STRING",
                    "description": "Account name, e.g. Alpha Telecom Ph2AI Demo",
                },
            },
            "required": ["account_name"],
        },
    },
    {
        "name": "query_service_requests",
        "description": "List Service Requests under a Siebel Account.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "account_name": {"type": "STRING"},
            },
            "required": ["account_name"],
        },
    },
    {
        "name": "lookup_customer_by_phone",
        "description": "Find Vodacomm customer Contact/Account by caller phone (ANI).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "phone_number": {"type": "STRING", "description": "Caller phone including country code if available"},
            },
            "required": ["phone_number"],
        },
    },
    {
        "name": "create_service_request",
        "description": "Create a high-priority Service Request in Siebel for the customer issue.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "abstract": {"type": "STRING"},
                "description": {"type": "STRING"},
                "account_id": {"type": "STRING"},
                "contact_id": {"type": "STRING"},
                "phone_number": {
                    "type": "STRING",
                    "description": "If account/contact ids unknown, look up by this phone first",
                },
            },
            "required": ["abstract"],
        },
    },
    {
        "name": "update_account_description",
        "description": "Update an Account Description. Used to demonstrate position visibility denials.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "account_name": {"type": "STRING"},
                "description": {"type": "STRING"},
            },
            "required": ["account_name", "description"],
        },
    },
    {
        "name": "query_assets",
        "description": "List Assets under a Siebel Account for the Vodacomm customer.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "account_name": {"type": "STRING"},
            },
            "required": ["account_name"],
        },
    },
    {
        "name": "request_asset_modification",
        "description": "File a Self-Service modify request against a customer asset by creating a Service Request.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "account_name": {"type": "STRING"},
                "asset_name_or_id": {"type": "STRING"},
                "modification_request": {"type": "STRING"},
                "phone_number": {"type": "STRING"},
            },
            "required": ["modification_request"],
        },
    },
]


def live_tools_config() -> List[Dict[str, Any]]:
    """Tools list for LiveConnectConfig (Siebel functions + Google Search)."""
    return [
        {"function_declarations": SIEBEL_FUNCTION_DECLARATIONS},
        {"google_search": {}},
    ]


def _summarize_accounts(items: List[Dict[str, Any]]) -> str:
    if not items:
        return "No accounts are visible to this Siebel position."
    lines = [f"Found {len(items)} account(s):"]
    for a in items:
        lines.append(
            f"- {a.get('Name')} (Location: {a.get('Location') or 'N/A'} | Id: {a.get('Id')})"
        )
    return "\n".join(lines)


_DEMO_ACCOUNT_IDS = {
    "alpha telecom ph2ai demo": "1-1DE5",
    "alpha": "1-1DE5",
    "ph2ai test account demo": "1-1DDT",
    "coral coast hotels": "1-EOG",
}


def _resolve_account_id(account_name: str, username: str, password: str) -> Optional[str]:
    name = (account_name or "").strip()
    if not name:
        return None
    # Already a ROW_ID
    if " " not in name and name[:1].isdigit():
        return name
    known = _DEMO_ACCOUNT_IDS.get(name.lower())
    if known:
        return known
    try:
        accts = _client.query_accounts(
            search_spec=f"[Name] = '{name.replace(chr(39), chr(39) + chr(39))}'",
            page_size=5,
            username=username,
            password=password,
        )
        if accts:
            return accts[0].get("Id")
    except Exception:
        pass
    # Fallback: scan visible accounts for name match
    try:
        for a in _client.query_accounts(page_size=20, username=username, password=password):
            an = (a.get("Name") or "")
            if an.lower() == name.lower() or name.lower() in an.lower():
                return a.get("Id")
    except Exception:
        pass
    return None


def execute_siebel_tool(
    name: str,
    args: Optional[Dict[str, Any]],
    *,
    username: str,
    password: Optional[str] = None,
    default_phone: str = "+919876543210",
) -> Dict[str, Any]:
    """Execute one Siebel tool and return a JSON-serializable result for Gemini."""
    args = args or {}
    user = (username or "TRAINEE10").upper()
    pwd = password or user
    try:
        if name == "query_accounts":
            page_size = int(args.get("page_size") or 8)
            items = _client.query_accounts(page_size=page_size, username=user, password=pwd)
            # Position-based list visibility can return empty even when owned Ids are readable.
            # Fall back to known demo account Ids for Options 3/4/5 personas.
            if not items:
                demo_ids = {
                    "TRAINEE10": ["1-1DE5", "1-1DDT"],
                    "TRAINEE11": ["1-EOG"],  # Coral Coast Hotels — Care Rep John ownership
                    "TRAINEE12": ["1-1DE5"],
                }.get(user, [])
                resolved = []
                for aid in demo_ids:
                    try:
                        resolved.append(_client.get_account(aid, username=user, password=pwd))
                    except SiebelRestError:
                        continue
                items = [r for r in resolved if r]
            return {"ok": True, "summary": _summarize_accounts(items), "count": len(items), "items": items}

        if name == "query_contacts":
            account_name = args.get("account_name") or "Alpha Telecom Ph2AI Demo"
            items = _client.query_contacts_by_account(account_name, username=user, password=pwd)
            if not items:
                return {"ok": True, "summary": f"No contacts found under '{account_name}'.", "items": []}
            lines = [f"Found {len(items)} contact(s) under '{account_name}':"]
            for c in items:
                nm = f"{c.get('First Name', '')} {c.get('Last Name', '')}".strip()
                lines.append(f"- {nm} | Phone: {c.get('Cellular Phone #') or c.get('Work Phone #') or 'N/A'}")
            return {"ok": True, "summary": "\n".join(lines), "items": items}

        if name == "query_service_requests":
            account_name = args.get("account_name") or "Alpha Telecom Ph2AI Demo"
            account_id = _resolve_account_id(account_name, user, pwd) or account_name
            items = _client.query_service_requests_by_account(account_id, username=user, password=pwd)
            if not items:
                # Also try by name if Id path returned empty
                items = _client.query_service_requests_by_account(account_name, username=user, password=pwd)
            if not items:
                return {"ok": True, "summary": f"No service requests under '{account_name}'.", "items": []}
            lines = [f"Found {len(items)} SR(s) under '{account_name}':"]
            for s in items:
                lines.append(
                    f"- SR #{s.get('SR Number') or s.get('Id')}: {s.get('Abstract')} "
                    f"(Status: {s.get('Status')}, Priority: {s.get('Priority')})"
                )
            return {"ok": True, "summary": "\n".join(lines), "items": items}

        if name == "lookup_customer_by_phone":
            phone = args.get("phone_number") or default_phone
            customer = _client.lookup_customer_by_phone(phone, username=user, password=pwd)
            if not customer:
                return {"ok": False, "summary": f"No Siebel Contact matched phone {phone}."}
            return {
                "ok": True,
                "summary": (
                    f"Matched {customer.get('full_name')} under account {customer.get('account_name')} "
                    f"(contact_id={customer.get('contact_id')}, account_id={customer.get('account_id')})."
                ),
                "customer": customer,
            }

        if name == "create_service_request":
            phone = args.get("phone_number") or default_phone
            account_id = args.get("account_id")
            contact_id = args.get("contact_id")
            if not account_id or not contact_id:
                customer = _client.lookup_customer_by_phone(phone, username=user, password=pwd)
                if customer:
                    account_id = account_id or customer.get("account_id")
                    contact_id = contact_id or customer.get("contact_id")
            sr = _client.create_service_request(
                abstract=args.get("abstract") or "Customer support request",
                description=args.get("description") or "",
                account_id=account_id,
                contact_id=contact_id,
                username=user,
                password=pwd,
            )
            sr_num = sr.get("SR Number") or sr.get("Id")
            return {
                "ok": True,
                "summary": f"Created Service Request #{sr_num} in Siebel (Open / High).",
                "sr_number": sr_num,
                "item": sr,
            }

        if name == "update_account_description":
            account_name = args.get("account_name") or "Alpha Telecom Ph2AI Demo"
            description = args.get("description") or ""
            account_id = _resolve_account_id(account_name, user, pwd)
            if not account_id:
                return {
                    "ok": False,
                    "summary": (
                        f"Account '{account_name}' was not found or is not visible to {user} "
                        "(Siebel position visibility)."
                    ),
                }
            updated = _client.update_account(
                account_id,
                {"Description": description},
                username=user,
                password=pwd,
            )
            return {
                "ok": True,
                "summary": f"Account '{account_name}' description updated by {user}.",
                "item": updated,
            }

        if name == "query_assets":
            account_name = args.get("account_name") or "Alpha Telecom Ph2AI Demo"
            items = _client.query_assets_by_account(account_name, username=user, password=pwd)
            if not items:
                return {"ok": True, "summary": f"No assets found under '{account_name}'.", "items": []}
            lines = [f"Found {len(items)} asset(s) under '{account_name}':"]
            for a in items:
                lines.append(
                    f"- {a.get('Name') or a.get('Product Name') or a.get('Id')} "
                    f"(Status: {a.get('Status') or a.get('Asset Status') or 'N/A'} | Id: {a.get('Id')})"
                )
            return {"ok": True, "summary": "\n".join(lines), "items": items}

        if name == "request_asset_modification":
            account_name = args.get("account_name") or "Alpha Telecom Ph2AI Demo"
            asset_ref = args.get("asset_name_or_id") or "customer asset"
            mod = args.get("modification_request") or "Asset modification requested"
            phone = args.get("phone_number") or default_phone
            customer = _client.lookup_customer_by_phone(phone, username=user, password=pwd)
            account_id = (customer or {}).get("account_id")
            contact_id = (customer or {}).get("contact_id")
            if not account_id:
                account_id = _resolve_account_id(account_name, user, pwd)
            abstract = f"Asset Modify Request: {asset_ref}"
            description = (
                f"Self-service asset modification request via Ph2AI.\n"
                f"Account: {account_name}\nAsset: {asset_ref}\nRequest: {mod}"
            )
            sr = _client.create_service_request(
                abstract=abstract,
                description=description,
                account_id=account_id,
                contact_id=contact_id,
                username=user,
                password=pwd,
            )
            sr_num = sr.get("SR Number") or sr.get("Id")
            return {
                "ok": True,
                "summary": f"Logged asset modify request as Service Request #{sr_num} for {asset_ref}.",
                "sr_number": sr_num,
                "item": sr,
            }

        if name == "create_account":
            acct_name = (args.get("name") or "").strip()
            if not acct_name:
                return {"ok": False, "summary": "Account Name is required before create."}
            location = (args.get("location") or "").strip()
            description = (args.get("description") or f"Created via Trainee Lab by {user}").strip()
            try:
                created = _client.create_account(
                    name=acct_name,
                    location=location,
                    description=description,
                    username=user,
                    password=pwd,
                )
            except SiebelRestError as e:
                # REST insert can fail (e.g. SBL-APS-00802 / org user-key). Coach UI path.
                return {
                    "ok": False,
                    "summary": (
                        f"Siebel REST could not insert Account '{acct_name}' ({e.siebel_code or e.status_code}).\n\n"
                        "**UI coach (Call Center → Accounts → New):**\n"
                        f"- Name: `{acct_name}`\n"
                        f"- Location: `{location or '(set your city)'}`\n"
                        f"- Description: `{description}`\n"
                        "- Save (Ctrl+S). Success = account appears in your list.\n"
                        f"_Raw: {e.explanation}_"
                    ),
                    "siebel_code": e.siebel_code,
                    "status_code": e.status_code,
                    "ui_coached": True,
                }
            rid = created.get("Id")
            return {
                "ok": True,
                "summary": (
                    f"Created Account '{acct_name}'"
                    + (f" in {location}" if location else "")
                    + (f" (Id: {rid})." if rid else ".")
                ),
                "item": created,
            }

        if name.lower().startswith("delete") or name.lower() in {"remove_record", "delete_record"}:
            return {
                "ok": False,
                "summary": "Delete operations are disabled in Trainee Lab / Ph2AI Siebel chat.",
            }

        return {"ok": False, "summary": f"Unknown Siebel tool: {name}"}
    except SiebelRestError as e:
        logger.warning("Siebel tool %s failed for %s: %s", name, user, e.explanation)
        return {
            "ok": False,
            "summary": e.explanation,
            "siebel_code": e.siebel_code,
            "status_code": e.status_code,
        }
    except Exception as e:
        logger.exception("Unexpected error in Siebel tool %s", name)
        return {"ok": False, "summary": f"Tool error: {e}"}


def tool_result_for_gemini(result: Dict[str, Any]) -> Dict[str, Any]:
    """Compact payload for FunctionResponse.response."""
    return {
        "result": result.get("summary") or json.dumps(result),
        "ok": bool(result.get("ok")),
        "sr_number": result.get("sr_number"),
        "siebel_code": result.get("siebel_code"),
    }
