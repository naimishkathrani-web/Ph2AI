"""Manually probe an Exotel Voice AI call; validation-only unless enabled twice.

This module never reads the legacy application's .env or imports the application.
Only the command-line entry point loads the lab's explicitly named .env.lab file.
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import os
from dataclasses import dataclass, field
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

import httpx
from dotenv import load_dotenv


LAB_ENV_PATH = Path(__file__).resolve().parents[1] / ".env.lab"
API_BASES = frozenset({"https://api.in.exotel.com", "https://api.exotel.com"})
SAMPLE_RATES = frozenset({8000, 16000, 24000})
CALL_STATUSES = frozenset(
    {"queued", "in-progress", "completed", "failed", "busy", "no-answer", "canceled"}
)
_IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_LAB_TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}\Z")
_BRIDGE_ID = re.compile(r"[A-Za-z0-9_-]{16,64}\Z")
_SID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{7,127}\Z")
_E164 = re.compile(r"\+[1-9][0-9]{7,14}\Z")


class ProbeError(Exception):
    """A fixed, safe status code, never provider text or environment values."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ProbeError("missing_configuration")
    return value


def normalize_e164(value: str) -> str:
    """Require an explicit country code; never infer +91 from local digits.

    ASCII display separators may be removed, but all remaining characters must
    satisfy E.164 syntax. Indian numbers additionally need ten national digits.
    This validates format, not assignment or reachability of a telephone number.
    """
    if not isinstance(value, str):
        raise ProbeError("invalid_phone_format")
    normalized = value.strip().translate(str.maketrans("", "", " ()-"))
    if not _E164.fullmatch(normalized):
        raise ProbeError("invalid_phone_format")
    if normalized.startswith("+91") and len(normalized) != 13:
        raise ProbeError("invalid_phone_format")
    return normalized


def _api_base(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
        if (
            parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or parts.path not in ("", "/")
            or parts.port is not None
        ):
            raise ProbeError("invalid_api_base")
        canonical = urlunsplit((parts.scheme, parts.netloc, "", "", ""))
    except (ValueError, TypeError):
        raise ProbeError("invalid_api_base") from None
    if canonical not in API_BASES:
        raise ProbeError("invalid_api_base")
    return canonical


def _public_base(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
        host = parts.hostname or ""
        if (
            parts.scheme != "https"
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or parts.path not in ("", "/")
            or parts.port not in (None, 443)
            or not host
            or len(host) > 253
            or "." not in host
            or host.endswith(".")
        ):
            raise ProbeError("invalid_public_base")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ProbeError("invalid_public_base")
        if host.rsplit(".", 1)[-1].lower() in {
            "localhost", "local", "internal", "invalid", "test", "example",
            "home", "lan", "onion", "localdomain",
        }:
            raise ProbeError("invalid_public_base")
        labels = host.split(".")
        if any(
            not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
            for label in labels
        ):
            raise ProbeError("invalid_public_base")
        return urlunsplit(("https", parts.netloc, "", "", ""))
    except (ValueError, TypeError):
        raise ProbeError("invalid_public_base") from None


@dataclass(frozen=True, slots=True)
class ProbeConfig:
    mode: str
    test_to: str = field(repr=False)
    allowed_numbers: tuple[str, ...] = field(repr=False)
    api_key: str = field(repr=False)
    api_token: str = field(repr=False)
    account_sid: str = field(repr=False)
    caller_id: str = field(repr=False)
    public_base_url: str = field(repr=False)
    lab_token: str = field(repr=False)
    api_base_url: str = field(default="https://api.in.exotel.com", repr=False)
    bridge_id: str = field(default="", repr=False)
    sample_rate: int = 8000
    allow_outbound: bool = False
    time_limit: int = 120

    def __post_init__(self) -> None:
        if self.mode not in {"echo", "bridge"}:
            raise ProbeError("invalid_mode")
        if type(self.sample_rate) is not int or self.sample_rate not in SAMPLE_RATES:
            raise ProbeError("invalid_sample_rate")
        if type(self.time_limit) is not int or not 1 <= self.time_limit <= 120:
            raise ProbeError("invalid_time_limit")
        if not self.api_key or not self.api_token:
            raise ProbeError("missing_configuration")
        if any(c in self.api_key + self.api_token for c in "\r\n\x00"):
            raise ProbeError("invalid_credentials")
        if not _IDENTIFIER.fullmatch(self.account_sid):
            raise ProbeError("invalid_account")
        if not _LAB_TOKEN.fullmatch(self.lab_token):
            raise ProbeError("invalid_lab_token")
        if self.mode == "bridge" and not _BRIDGE_ID.fullmatch(self.bridge_id):
            raise ProbeError("invalid_bridge_id")
        allowed = tuple(normalize_e164(number) for number in self.allowed_numbers)
        destination = normalize_e164(self.test_to)
        if not allowed or destination not in allowed:
            raise ProbeError("destination_not_allowlisted")
        object.__setattr__(self, "test_to", destination)
        object.__setattr__(self, "allowed_numbers", allowed)
        object.__setattr__(self, "caller_id", normalize_e164(self.caller_id))
        object.__setattr__(self, "api_base_url", _api_base(self.api_base_url))
        object.__setattr__(self, "public_base_url", _public_base(self.public_base_url))

    @classmethod
    def from_environ(
        cls, mode: str = "echo", sample_rate: int | None = None
    ) -> "ProbeConfig":
        """Read only os.environ; no implicit dotenv discovery or old app imports."""
        try:
            rate = sample_rate if sample_rate is not None else int(os.environ.get("LAB_SAMPLE_RATE", "8000"))
        except ValueError:
            raise ProbeError("invalid_sample_rate") from None
        return cls(
            mode=mode,
            test_to=_required("EXOTEL_TEST_TO"),
            allowed_numbers=tuple(_required("LAB_ALLOWED_NUMBERS").split(",")),
            api_key=_required("EXOTEL_API_KEY"),
            api_token=_required("EXOTEL_API_TOKEN"),
            account_sid=_required("EXOTEL_ACCOUNT_SID"),
            caller_id=_required("EXOTEL_CALLER_ID"),
            public_base_url=_required("LAB_PUBLIC_BASE_URL"),
            lab_token=_required("LAB_TOKEN"),
            api_base_url=os.environ.get("EXOTEL_API_BASE_URL", "https://api.in.exotel.com"),
            bridge_id=os.environ.get("LAB_BRIDGE_ID", "").strip(),
            sample_rate=rate,
            allow_outbound=os.environ.get("LAB_ALLOW_OUTBOUND") == "1",
        )

    @property
    def stream_url(self) -> str:
        host = urlsplit(self.public_base_url).netloc
        path = f"/lab/echo/{self.lab_token}"
        if self.mode == "bridge":
            path = f"/lab/bridge/{self.lab_token}/{self.bridge_id}/B"
        return urlunsplit(("wss", host, path, urlencode({"sample-rate": self.sample_rate}), ""))

    def _request_data(self) -> dict[str, str]:
        return {
            "From": self.test_to,
            "CallerId": self.caller_id,
            "StreamUrl": self.stream_url,
            "StreamType": "bidirectional",
            "Record": "false",
            "TimeLimit": str(self.time_limit),
        }


@dataclass(frozen=True, slots=True)
class ProbeResult:
    mode: str
    status: str
    call_sid: str | None = None
    dry_run: bool = True


def _response_result(response: httpx.Response, config: ProbeConfig) -> ProbeResult:
    if len(response.content) > 65536:
        raise ProbeError("invalid_response")
    call: dict[str, object] | None = None
    try:
        body = response.json()
        if isinstance(body, dict) and isinstance(body.get("Call"), dict):
            call = body["Call"]
    except ValueError:
        pass
    if call is None:
        if b"<!DOCTYPE" in response.content.upper() or b"<!ENTITY" in response.content.upper():
            raise ProbeError("invalid_response")
        try:
            root = ET.fromstring(response.content)
            element = next((el for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "Call"), None)
            if element is not None:
                call = {el.tag.rsplit("}", 1)[-1]: el.text for el in element}
        except (ET.ParseError, ValueError):
            raise ProbeError("invalid_response") from None
    sid = call.get("Sid") if call else None
    if not isinstance(sid, str) or not _SID.fullmatch(sid) or sid.isdecimal():
        raise ProbeError("invalid_response")
    private_values = (
        config.api_key, config.api_token, config.account_sid, config.lab_token,
        config.test_to.lstrip("+"), config.caller_id.lstrip("+"), config.public_base_url,
    )
    if any(value and value in sid for value in private_values):
        raise ProbeError("invalid_response")
    status = call.get("Status") if call else None
    safe_status = status if isinstance(status, str) and status in CALL_STATUSES else "accepted"
    return ProbeResult(config.mode, safe_status, sid, dry_run=False)


async def run_probe(
    config: ProbeConfig,
    *,
    execute: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ProbeResult:
    """Validate by default. The execution branch performs exactly one POST.

    Tests inject httpx.MockTransport. No create-call retries or redirects occur;
    a timeout has an unknown provider outcome and must not trigger another call.
    """
    if not execute:
        return ProbeResult(config.mode, "ready")
    if config.allow_outbound is not True:
        raise ProbeError("outbound_disabled")
    endpoint = f"{config.api_base_url}/v1/Accounts/{config.account_sid}/Calls/connect"
    try:
        async with httpx.AsyncClient(
            transport=transport,
            auth=httpx.BasicAuth(config.api_key, config.api_token),
            timeout=httpx.Timeout(15, connect=5),
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = await client.post(endpoint, data=config._request_data())
    except (httpx.HTTPError, OSError, ValueError):
        raise ProbeError("request_failed") from None
    if not 200 <= response.status_code < 300:
        raise ProbeError(f"http_{response.status_code}")
    return _response_result(response, config)


def _load_lab_file() -> None:
    load_dotenv(dotenv_path=LAB_ENV_PATH, override=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an Exotel lab probe; dry-run is the default.")
    parser.add_argument("--mode", choices=("echo", "bridge"), default="echo")
    parser.add_argument("--sample-rate", type=int, choices=sorted(SAMPLE_RATES))
    parser.add_argument("--execute", action="store_true", help="Also requires LAB_ALLOW_OUTBOUND=1.")
    args = parser.parse_args(argv)
    try:
        _load_lab_file()
        config = ProbeConfig.from_environ(args.mode, args.sample_rate)
        result = asyncio.run(run_probe(config, execute=args.execute))
    except ProbeError as error:
        label = "execute-error" if args.execute else "dry-run"
        print(f"{label} mode={args.mode} status={error.code}")
        return 1
    label = "dry-run" if result.dry_run else "executed"
    output = f"{label} mode={result.mode} status={result.status}"
    if result.call_sid:
        output += f" CallSid={result.call_sid}"
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
