"""Siebel CRM Inbound REST API client and error interpreter for Ph2AI.

Provides authenticated CRUD operations against Siebel Business Components,
customer phone (ANI) lookup, and translates technical Siebel errors (SBL-DAT-*, SBL-EAI-*)
into friendly, actionable conversational explanations for trainees and AI callers.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SiebelConfig:
    """Connection settings for Siebel Inbound REST API."""
    base_url: str = os.getenv("SIEBEL_REST_URL", "https://127.0.0.1/siebel/v1.0/data/")
    host_header: str = os.getenv("SIEBEL_HOST_HEADER", "siebelvm.shreejientserv.in")
    verify_ssl: bool = os.getenv("SIEBEL_VERIFY_SSL", "false").lower() in ("true", "1", "yes")
    timeout_sec: float = float(os.getenv("SIEBEL_TIMEOUT_SEC", "15"))
    default_org: str = os.getenv("SIEBEL_DEFAULT_ORG", "Default Organization")
    default_org_id: str = os.getenv("SIEBEL_DEFAULT_ORG_ID", "0-R9NH")


class SiebelRestError(Exception):
    """Encapsulates a Siebel REST failure with both raw technical and conversational details."""
    def __init__(self, status_code: int, raw_error: str, siebel_code: Optional[str] = None, explanation: str = ""):
        self.status_code = status_code
        self.raw_error = raw_error
        self.siebel_code = siebel_code
        self.explanation = explanation or raw_error
        super().__init__(f"HTTP {status_code} [{siebel_code or 'UNKNOWN'}]: {self.explanation}")


def explain_siebel_error(status_code: int, raw_error: str, action: str, entity: str, user: str) -> str:
    """Translates raw Siebel error codes into human-friendly explanations for AI callers."""
    text = raw_error.strip()

    # Extract Siebel error code if present, e.g., (SBL-DAT-00409) or (SBL-EAI-04184)
    code_match = re.search(r"\b(SBL-[A-Z]+-[0-9]+)\b", text)
    code = code_match.group(1) if code_match else None

    # Common Siebel error mapping
    if code == "SBL-DAT-00409" or "cannot be modified because you do not have permission" in text.lower():
        return (
            f"Access Denied: You ({user}) do not have permission to {action} this {entity}. "
            "In Siebel, you have view-only access on this team, or the record is owned by another sales representative."
        )
    if code == "SBL-DAT-00279" or ("permission" in text.lower() and status_code in (401, 403)):
        return (
            f"Permission Denied: Your Siebel position or responsibility does not permit {action} on {entity}."
        )
    if code == "SBL-EAI-04184" or "no inserts allowed" in text.lower():
        return (
            f"Operation Blocked: Inserting new {entity} records is restricted by the Siebel Integration Object configuration."
        )
    if code == "SBL-EAI-50258" or "invalid fields" in text.lower():
        return (
            f"Data Error: One or more fields provided for {entity} do not exist in the Siebel Business Component. Details: {text}"
        )
    if code == "SBL-DAT-00381" or "unique constraint" in text.lower() or "duplicate" in text.lower():
        return (
            f"Duplicate Record: A {entity} with identical user key already exists in Siebel."
        )
    if status_code == 404 or code == "SBL-DAT-00468" or "no data for the requested resource" in text.lower() or "no records exist" in text.lower():
        return (
            f"Record Not Found: No {entity} was found matching the request, or your current Siebel position does not have visibility to view it."
        )
    if status_code == 401:
        return f"Authentication Failed: Invalid Siebel username or password for user '{user}'."

    return f"Siebel {action} on {entity} failed (HTTP {status_code}): {text}"


class SiebelClient:
    """Client for executing authenticated Siebel Inbound REST API calls."""

    def __init__(self, config: Optional[SiebelConfig] = None):
        self.config = config or SiebelConfig()
        self._ssl_ctx = ssl.create_default_context()
        if not self.config.verify_ssl:
            self._ssl_ctx.check_hostname = False
            self._ssl_ctx.verify_mode = ssl.CERT_NONE

    def _safe_url(self, path: str) -> str:
        """Safely encodes URL path while preserving query string."""
        base = self.config.base_url.rstrip("/") + "/"
        clean_path = path.lstrip("/")
        if "?" in clean_path:
            p, q = clean_path.split("?", 1)
            # URL-encode each path segment
            parts = [urllib.parse.quote(seg) for seg in p.split("/")]
            return base + "/".join(parts) + "?" + q
        else:
            parts = [urllib.parse.quote(seg) for seg in clean_path.split("/")]
            return base + "/".join(parts)

    def _build_request(
        self,
        path: str,
        method: str,
        username: str,
        password: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> urllib.request.Request:
        url = self._safe_url(path)
        auth_bytes = f"{username}:{password}".encode("utf-8")
        auth_b64 = base64.b64encode(auth_bytes).decode("ascii")

        headers = {
            "Host": self.config.host_header,
            "Authorization": f"Basic {auth_b64}",
            "Accept": "application/json",
        }

        data_bytes = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data_bytes = json.dumps(body).encode("utf-8")

        return urllib.request.Request(url, data=data_bytes, headers=headers, method=method)

    def execute(
        self,
        path: str,
        method: str = "GET",
        body: Optional[Dict[str, Any]] = None,
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
        entity: str = "record",
    ) -> Dict[str, Any]:
        """Executes a REST request and handles Siebel error mapping."""
        req = self._build_request(path, method, username, password, body)
        action = {"POST": "create", "PUT": "update", "PATCH": "update", "GET": "view", "DELETE": "delete"}.get(method.upper(), method.lower())

        try:
            with urllib.request.urlopen(req, context=self._ssl_ctx, timeout=self.config.timeout_sec) as resp:
                raw_bytes = resp.read()
                if not raw_bytes:
                    return {}
                return json.loads(raw_bytes.decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_content = e.read().decode("utf-8", errors="ignore")
            raw_msg = err_content
            siebel_code = None

            try:
                err_json = json.loads(err_content)
                if isinstance(err_json, dict) and "ERROR" in err_json:
                    raw_msg = str(err_json["ERROR"])
            except Exception:
                pass

            code_match = re.search(r"\b(SBL-[A-Z]+-[0-9]+)\b", raw_msg)
            if code_match:
                siebel_code = code_match.group(1)

            friendly = explain_siebel_error(e.code, raw_msg, action, entity, username)
            logger.warning("Siebel REST error: HTTP %d on %s %s for %s: %s", e.code, method, path, username, raw_msg)
            raise SiebelRestError(e.code, raw_msg, siebel_code, friendly) from e
        except Exception as e:
            logger.error("Network or connection error reaching Siebel REST: %s", e)
            raise SiebelRestError(503, str(e), None, f"Could not reach Siebel server at {self.config.base_url}: {e}") from e

    # --- High-level Business Component operations ---

    def create_account(
        self,
        name: str,
        location: str = "",
        description: str = "",
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
        extra_fields: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new Account record in Siebel."""
        payload: Dict[str, Any] = {
            "Name": name,
            "Location": location,
            "Description": description,
            "Primary Organization": self.config.default_org,
            "Primary Organization Id": self.config.default_org_id,
        }
        if extra_fields:
            payload.update(extra_fields)
        return self.execute("Account/Account", method="POST", body=payload, username=username, password=password, entity="Account")

    def get_account(
        self,
        account_id: str,
        fields: str = "Id,Name,Location,Description",
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> Dict[str, Any]:
        """Retrieve an Account by ROW_ID with specified fields."""
        path = f"Account/Account/{urllib.parse.quote(account_id)}"
        if fields:
            path += f"?fields={urllib.parse.quote(fields)}"
        return self.execute(path, method="GET", username=username, password=password, entity="Account")

    def update_account(
        self,
        account_id: str,
        updates: Dict[str, Any],
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> Dict[str, Any]:
        """Update an existing Account by ROW_ID."""
        path = f"Account/Account/{urllib.parse.quote(account_id)}"
        return self.execute(path, method="PUT", body=updates, username=username, password=password, entity="Account")

    def query_accounts(
        self,
        search_spec: Optional[str] = None,
        page_size: int = 10,
        fields: str = "Id,Name,Location,Description",
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> List[Dict[str, Any]]:
        """Query Accounts accessible to the authenticated user."""
        path = f"Account/Account?pageSize={page_size}"
        if fields:
            path += f"&fields={urllib.parse.quote(fields)}"
        if search_spec:
            path += f"&searchspec={urllib.parse.quote(search_spec)}"
        try:
            res = self.execute(path, method="GET", username=username, password=password, entity="Account")
        except SiebelRestError as e:
            if e.status_code == 404 or e.siebel_code == "SBL-DAT-00468":
                return []
            raise
        items = res.get("items", [])
        if isinstance(items, dict):
            return [items]
        return items if isinstance(items, list) else []

    def query_contacts_by_account(
        self,
        account_name_or_id: str,
        page_size: int = 15,
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> List[Dict[str, Any]]:
        """Retrieve all contacts associated with an account."""
        search_spec = f"[Primary Account Name] = '{account_name_or_id}' OR [Account Id] = '{account_name_or_id}'"
        fields = "Id,First Name,Last Name,Email Address,Cellular Phone #,Work Phone #,Job Title,Primary Account Name"
        path = f"Contact/Contact?pageSize={page_size}&fields={urllib.parse.quote(fields)}&searchspec={urllib.parse.quote(search_spec)}"
        try:
            res = self.execute(path, method="GET", username=username, password=password, entity="Contact")
            items = res.get("items", [])
            return [items] if isinstance(items, dict) else (items if isinstance(items, list) else [])
        except SiebelRestError as e:
            if e.status_code == 404 or e.siebel_code == "SBL-DAT-00468":
                return []
            raise

    def query_service_requests_by_account(
        self,
        account_name_or_id: str,
        page_size: int = 15,
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> List[Dict[str, Any]]:
        """Retrieve all service requests associated with an account."""
        search_spec = f"[Account Id] = '{account_name_or_id}'"
        fields = "Id,SR Number,Abstract,Status,Severity,Priority,Description"
        path = f"Service Request/Service Request?pageSize={page_size}&fields={urllib.parse.quote(fields)}&searchspec={urllib.parse.quote(search_spec)}"
        try:
            res = self.execute(path, method="GET", username=username, password=password, entity="Service Request")
            items = res.get("items", [])
            return [items] if isinstance(items, dict) else (items if isinstance(items, list) else [])
        except SiebelRestError as e:
            if e.status_code == 404 or e.siebel_code == "SBL-DAT-00468":
                return []
            raise

    # Option 5 classroom demo ANI → Naimish / Alpha
    DEMO_ANI_LAST10 = "9876543210"
    DEMO_ANI_CONTACT_ID = "1-PH2AI-C01"
    DEMO_ANI_CUSTOMER: Dict[str, Any] = {
        "type": "contact",
        "contact_id": "1-PH2AI-C01",
        "first_name": "Naimish",
        "last_name": "Kathrani",
        "full_name": "Naimish Kathrani",
        "account_name": "Alpha Telecom Ph2AI Demo",
        "account_id": "1-1DE5",
        "phone": "+919876543210",
        "demo_fallback": True,
    }

    @staticmethod
    def _contact_from_rest(contact: Dict[str, Any], phone_number: str) -> Dict[str, Any]:
        return {
            "type": "contact",
            "contact_id": contact.get("Id", ""),
            "first_name": contact.get("First Name", ""),
            "last_name": contact.get("Last Name", ""),
            "full_name": (
                f"{contact.get('First Name', '')} {contact.get('Last Name', '')}".strip()
                or "Valued Customer"
            ),
            "account_name": contact.get("Primary Account Name", "Vodacomm Telecom"),
            "account_id": contact.get("Account Id", ""),
            "phone": contact.get("Cellular Phone #", phone_number),
        }

    def lookup_customer_by_phone(
        self,
        phone_number: str,
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> Optional[Dict[str, Any]]:
        """Find Contact and associated Account by caller ANI (phone number)."""
        clean = re.sub(r"[^\d+]", "", phone_number)
        last10 = clean[-10:] if len(clean) >= 10 else clean
        fields = "Id,First Name,Last Name,Primary Account Name,Account Id,Cellular Phone #"

        # 0. Known Option-5 demo contact by ROW_ID (searchspec on phone is unreliable here)
        if last10 == self.DEMO_ANI_LAST10:
            try:
                contact = self.execute(
                    f"Contact/Contact/{self.DEMO_ANI_CONTACT_ID}?fields={urllib.parse.quote(fields)}",
                    method="GET",
                    username=username,
                    password=password,
                    entity="Contact",
                )
                if contact.get("Id"):
                    return self._contact_from_rest(contact, phone_number)
            except SiebelRestError:
                pass

        # 1. Search Contact by Cellular / Work / Home phone
        contact_spec = (
            f"[Cellular Phone #] LIKE '*{last10}*' OR "
            f"[Work Phone #] LIKE '*{last10}*' OR "
            f"[Home Phone #] LIKE '*{last10}*'"
        )
        path = f"Contact/Contact?pageSize=1&fields={urllib.parse.quote(fields)}&searchspec={urllib.parse.quote(contact_spec)}"

        try:
            res = self.execute(path, method="GET", username=username, password=password, entity="Contact")
            items = res.get("items", [])
            contact = items[0] if (isinstance(items, list) and items) else (items if isinstance(items, dict) else None)
            if contact and contact.get("Id"):
                return self._contact_from_rest(contact, phone_number)
        except SiebelRestError:
            pass

        # 2. Fallback: Search Account by Main Phone Number
        acct_spec = f"[Main Phone Number] LIKE '*{last10}*'"
        acct_path = f"Account/Account?pageSize=1&fields=Id,Name,Location,Main%20Phone%20Number&searchspec={urllib.parse.quote(acct_spec)}"
        try:
            res_acct = self.execute(acct_path, method="GET", username=username, password=password, entity="Account")
            items_acct = res_acct.get("items", [])
            acct = items_acct[0] if (isinstance(items_acct, list) and items_acct) else (items_acct if isinstance(items_acct, dict) else None)
            if acct and acct.get("Id"):
                return {
                    "type": "account",
                    "contact_id": "",
                    "first_name": "",
                    "last_name": "",
                    "full_name": acct.get("Name", "Valued Customer"),
                    "account_name": acct.get("Name", "Vodacomm Telecom"),
                    "account_id": acct.get("Id", ""),
                    "phone": acct.get("Main Phone Number", phone_number),
                }
        except SiebelRestError:
            pass

        # 3. Demo ANI narrative fallback (still points SR create at Alpha 1-1DE5)
        if last10 == self.DEMO_ANI_LAST10:
            demo = dict(self.DEMO_ANI_CUSTOMER)
            demo["phone"] = phone_number or demo["phone"]
            try:
                acct = self.get_account(
                    demo["account_id"],
                    fields="Id,Name,Location",
                    username=username,
                    password=password,
                )
                if acct.get("Id"):
                    demo["account_name"] = acct.get("Name") or demo["account_name"]
            except SiebelRestError:
                pass
            return demo

        return None

    def query_assets_by_account(
        self,
        account_name_or_id: str,
        page_size: int = 15,
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> List[Dict[str, Any]]:
        """Retrieve Assets associated with an account (by Account Id or Name)."""
        search_spec = (
            f"[Account Id] = '{account_name_or_id}' OR "
            f"[Owner Account Name] = '{account_name_or_id}' OR "
            f"[Account Name] = '{account_name_or_id}'"
        )
        fields = "Id,Name,Product Name,Status,Asset Status,Serial Number,Account Id,Owner Account Name"
        path = (
            f"Asset Management - Asset/Asset Management - Asset"
            f"?pageSize={page_size}&fields={urllib.parse.quote(fields)}"
            f"&searchspec={urllib.parse.quote(search_spec)}"
        )
        try:
            res = self.execute(path, method="GET", username=username, password=password, entity="Asset")
            items = res.get("items", [])
            return [items] if isinstance(items, dict) else (items if isinstance(items, list) else [])
        except SiebelRestError as e:
            if e.status_code == 404 or e.siebel_code == "SBL-DAT-00468":
                return []
            # Fallback BC path used on some telecom installs
            alt = (
                f"Asset/Asset?pageSize={page_size}"
                f"&fields={urllib.parse.quote('Id,Name,Status,Serial Number,Account Id')}"
                f"&searchspec={urllib.parse.quote(search_spec)}"
            )
            try:
                res_alt = self.execute(alt, method="GET", username=username, password=password, entity="Asset")
                items = res_alt.get("items", [])
                return [items] if isinstance(items, dict) else (items if isinstance(items, list) else [])
            except SiebelRestError as e2:
                if e2.status_code == 404 or e2.siebel_code == "SBL-DAT-00468":
                    return []
                raise e

    def create_service_request(
        self,
        abstract: str,
        description: str = "",
        account_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        severity: str = "2-High",
        priority: str = "2-High",
        status: str = "Open",
        username: str = "TRAINEE00",
        password: str = "TRAINEE00",
    ) -> Dict[str, Any]:
        """Create a new Service Request in Siebel."""
        payload: Dict[str, Any] = {
            "Abstract": abstract,
            "Description": description,
            "Lead SR Type": "Service Request",
            "Status": status,
            "Severity": severity,
            "Priority": priority,
        }
        if account_id:
            payload["Account Id"] = account_id
        if contact_id:
            payload["Contact Id"] = contact_id

        res = self.execute("Service Request/Service Request", method="POST", body=payload, username=username, password=password, entity="Service Request")
        item = res.get("items", {}) if isinstance(res.get("items"), dict) else {}
        sr_id = item.get("Id")
        sr_number = item.get("SR Number")

        # If SR Number wasn't returned in the POST result, read it back
        if sr_id and not sr_number:
            try:
                readback = self.execute(f"Service Request/Service Request/{urllib.parse.quote(sr_id)}?fields=Id,SR%20Number,Abstract,Status", method="GET", username=username, password=password)
                sr_number = readback.get("SR Number")
                item["SR Number"] = sr_number
            except Exception:
                pass

        return item
