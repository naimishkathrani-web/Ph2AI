import asyncio
import base64
from dataclasses import replace
from urllib.parse import parse_qs

import httpx
import pytest

from lab import exotel_probe as probe


LOAD_LAB_FILE = probe._load_lab_file
SID = "abcdef0123456789abcdef0123456789"
ENV = {
    "EXOTEL_TEST_TO": "+919876543210",
    "LAB_ALLOWED_NUMBERS": "+919876543210,+14155552671",
    "EXOTEL_API_KEY": "private-api-key",
    "EXOTEL_API_TOKEN": "private-api-token",
    "EXOTEL_ACCOUNT_SID": "private-account-sid",
    "EXOTEL_CALLER_ID": "+917948504917",
    "LAB_PUBLIC_BASE_URL": "https://voice.example.com",
    "LAB_TOKEN": "private-lab-token-" + "x" * 32,
    "LAB_BRIDGE_ID": "practice-bridge-0001",
}


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for name in (*ENV, "LAB_ALLOW_OUTBOUND", "LAB_SAMPLE_RATE", "EXOTEL_API_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(probe, "_load_lab_file", lambda: None)


def test_default_dry_run_never_creates_http_client(monkeypatch):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    monkeypatch.setattr(probe.httpx, "AsyncClient", lambda **kwargs: pytest.fail("unexpected HTTP client"))
    result = asyncio.run(probe.run_probe(probe.ProbeConfig.from_environ()))
    assert result == probe.ProbeResult("echo", "ready")


def test_cli_defaults_to_dry_run_and_does_not_print_configuration(monkeypatch, capsys):
    monkeypatch.setattr(probe.httpx, "AsyncClient", lambda **kwargs: pytest.fail("unexpected HTTP client"))
    assert probe.main([]) == 0
    output = capsys.readouterr().out
    assert output.strip() == "dry-run mode=echo status=ready"
    assert all(value not in output for value in ENV.values())


def test_execute_requires_second_environment_gate():
    requests = []
    transport = httpx.MockTransport(lambda request: requests.append(request))
    with pytest.raises(probe.ProbeError, match="outbound_disabled"):
        asyncio.run(probe.run_probe(probe.ProbeConfig.from_environ(), execute=True, transport=transport))
    assert requests == []


@pytest.mark.parametrize("mode", ["echo", "bridge"])
@pytest.mark.parametrize("api_base", ["https://api.in.exotel.com", "https://api.exotel.com"])
def test_execute_sends_one_authenticated_bounded_request(monkeypatch, mode, api_base):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    monkeypatch.setenv("EXOTEL_API_BASE_URL", api_base)
    calls = []

    def handler(request):
        calls.append(request)
        assert request.method == "POST"
        assert str(request.url) == f"{api_base}/v1/Accounts/private-account-sid/Calls/connect"
        expected_auth = base64.b64encode(b"private-api-key:private-api-token").decode()
        assert request.headers["authorization"] == "Basic " + expected_auth
        fields = parse_qs(request.content.decode())
        path = f"/lab/echo/{ENV['LAB_TOKEN']}"
        if mode == "bridge":
            path = f"/lab/bridge/{ENV['LAB_TOKEN']}/{ENV['LAB_BRIDGE_ID']}/B"
        assert fields == {
            "From": [ENV["EXOTEL_TEST_TO"]],
            "CallerId": [ENV["EXOTEL_CALLER_ID"]],
            "StreamUrl": [f"wss://voice.example.com{path}?sample-rate=8000"],
            "StreamType": ["bidirectional"],
            "Record": ["false"],
            "TimeLimit": ["120"],
        }
        return httpx.Response(200, json={"Call": {"Sid": SID, "Status": "queued"}})

    result = asyncio.run(probe.run_probe(
        probe.ProbeConfig.from_environ(mode), execute=True, transport=httpx.MockTransport(handler)
    ))
    assert result == probe.ProbeResult(mode, "queued", SID, dry_run=False)
    assert len(calls) == 1


def test_successful_xml_response(monkeypatch):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    transport = httpx.MockTransport(lambda request: httpx.Response(
        201, text=f"<TwilioResponse><Call><Sid>{SID}</Sid><Status>in-progress</Status></Call></TwilioResponse>"
    ))
    result = asyncio.run(probe.run_probe(probe.ProbeConfig.from_environ(), execute=True, transport=transport))
    assert result.call_sid == SID
    assert result.status == "in-progress"


def test_normalizes_explicit_country_codes_without_guessing(monkeypatch):
    monkeypatch.setenv("EXOTEL_TEST_TO", "+91 (98765) 43210")
    config = probe.ProbeConfig.from_environ()
    assert config.test_to == "+919876543210"
    assert probe.normalize_e164("+1 415-555-2671") == "+14155552671"


@pytest.mark.parametrize("value", [
    "9876543210", "919876543210", "+91987654321", "+9198765432101",
    "+0014155552671", "+12", "+919876543210;extension=1", "+９１９８７６５４３２１０",
])
def test_rejects_non_e164_and_ambiguous_phone_numbers(monkeypatch, value):
    monkeypatch.setenv("EXOTEL_TEST_TO", value)
    with pytest.raises(probe.ProbeError, match="invalid_phone_format"):
        probe.ProbeConfig.from_environ()


def test_rejects_destination_outside_allowlist(monkeypatch):
    monkeypatch.setenv("EXOTEL_TEST_TO", "+919000000000")
    with pytest.raises(probe.ProbeError, match="destination_not_allowlisted"):
        probe.ProbeConfig.from_environ()


@pytest.mark.parametrize("name,value", [
    ("EXOTEL_API_BASE_URL", "http://api.in.exotel.com"),
    ("EXOTEL_API_BASE_URL", "https://api.in.exotel.com.evil.example"),
    ("EXOTEL_API_BASE_URL", "https://user:password@api.in.exotel.com"),
    ("EXOTEL_API_BASE_URL", "https://api.in.exotel.com/v1"),
    ("EXOTEL_API_BASE_URL", "https://api.in.exotel.com?token=secret"),
    ("EXOTEL_API_BASE_URL", "https://api.in.exotel.com:443"),
    ("LAB_PUBLIC_BASE_URL", "http://voice.example.com"),
    ("LAB_PUBLIC_BASE_URL", "https://localhost"),
    ("LAB_PUBLIC_BASE_URL", "https://127.0.0.1"),
    ("LAB_PUBLIC_BASE_URL", "https://10.0.0.1"),
    ("LAB_PUBLIC_BASE_URL", "https://[::1]"),
    ("LAB_PUBLIC_BASE_URL", "https://8.8.8.8"),
    ("LAB_PUBLIC_BASE_URL", "https://voice.internal"),
    ("LAB_PUBLIC_BASE_URL", "https://voice.example.com/path"),
    ("LAB_PUBLIC_BASE_URL", "https://user:password@voice.example.com"),
    ("LAB_PUBLIC_BASE_URL", "https://voice.example.com?token=secret"),
    ("LAB_PUBLIC_BASE_URL", "https://voice.example.com#secret"),
    ("LAB_PUBLIC_BASE_URL", "https://voice.example.com:8443"),
    ("LAB_TOKEN", "token/another-path"),
    ("LAB_BRIDGE_ID", "../unexpected"),
    ("EXOTEL_ACCOUNT_SID", "../../unexpected"),
])
def test_rejects_unsafe_urls_and_path_identifiers(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(probe.ProbeError):
        probe.ProbeConfig.from_environ("bridge")


@pytest.mark.parametrize("value", ["bad", "1", "48000"])
def test_sample_rate_is_limited_to_supported_pcm_rates(monkeypatch, value):
    monkeypatch.setenv("LAB_SAMPLE_RATE", value)
    with pytest.raises(probe.ProbeError, match="invalid_sample_rate"):
        probe.ProbeConfig.from_environ()


def test_sample_rate_can_be_set_for_stream_url():
    assert probe.ProbeConfig.from_environ(sample_rate=16000).stream_url.endswith("?sample-rate=16000")


@pytest.mark.parametrize("value", [0, 121, 999, True])
def test_time_limit_cannot_exceed_two_minutes(value):
    with pytest.raises(probe.ProbeError, match="invalid_time_limit"):
        replace(probe.ProbeConfig.from_environ(), time_limit=value)


@pytest.mark.parametrize("status_code", [302, 400, 401, 429, 500, 503])
def test_http_errors_are_redacted_and_not_retried(monkeypatch, status_code):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    config = probe.ProbeConfig.from_environ()
    calls = []
    sensitive = " ".join(ENV.values()) + config.stream_url

    def handler(request):
        calls.append(request)
        return httpx.Response(status_code, text=sensitive, headers={"location": "https://example.com/redirect"})

    with pytest.raises(probe.ProbeError) as caught:
        asyncio.run(probe.run_probe(config, execute=True, transport=httpx.MockTransport(handler)))
    assert str(caught.value) == f"http_{status_code}"
    assert all(value not in str(caught.value) for value in (*ENV.values(), config.stream_url))
    assert len(calls) == 1


def test_network_error_is_redacted_and_never_retried(monkeypatch):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    config = probe.ProbeConfig.from_environ()
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout(" ".join(ENV.values()) + config.stream_url, request=request)

    with pytest.raises(probe.ProbeError, match="request_failed") as caught:
        asyncio.run(probe.run_probe(config, execute=True, transport=httpx.MockTransport(handler)))
    assert str(caught.value) == "request_failed"
    assert len(calls) == 1


@pytest.mark.parametrize("body", [
    {"Call": {"Sid": "+919876543210", "Status": "queued"}},
    {"Call": {"Sid": ENV["LAB_TOKEN"], "Status": "queued"}},
    {"Call": {"Status": "queued"}},
    {"error": "private-api-token"},
])
def test_malformed_or_sensitive_response_id_is_not_printable(monkeypatch, body):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    with pytest.raises(probe.ProbeError, match="invalid_response"):
        asyncio.run(probe.run_probe(
            probe.ProbeConfig.from_environ(), execute=True,
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body)),
        ))


def test_untrusted_response_status_is_replaced_with_fixed_status(monkeypatch):
    monkeypatch.setenv("LAB_ALLOW_OUTBOUND", "1")
    result = asyncio.run(probe.run_probe(
        probe.ProbeConfig.from_environ(), execute=True,
        transport=httpx.MockTransport(lambda request: httpx.Response(
            200, json={"Call": {"Sid": SID, "Status": " ".join(ENV.values())}}
        )),
    ))
    assert result.status == "accepted"


def test_cli_invalid_config_is_redacted(monkeypatch, capsys):
    monkeypatch.setenv("LAB_PUBLIC_BASE_URL", "https://private-api-key:private-api-token@voice.example.com")
    assert probe.main([]) == 1
    output = capsys.readouterr().out
    assert output.strip() == "dry-run mode=echo status=invalid_public_base"
    assert "private-api" not in output


def test_explicit_lab_dotenv_loader_does_not_read_legacy_dotenv(monkeypatch, tmp_path):
    monkeypatch.delenv("EXOTEL_TEST_TO")
    monkeypatch.delenv("LEGACY_MUST_NOT_LOAD", raising=False)
    (tmp_path / ".env").write_text("EXOTEL_TEST_TO=+919000000000\nLEGACY_MUST_NOT_LOAD=secret\n")
    lab_file = tmp_path / ".env.lab"
    lab_file.write_text("EXOTEL_TEST_TO=+919876543210\n")
    monkeypatch.setattr(probe, "LAB_ENV_PATH", lab_file)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(probe, "_load_lab_file", LOAD_LAB_FILE)
    probe._load_lab_file()
    assert probe.os.environ["EXOTEL_TEST_TO"] == "+919876543210"
    assert "LEGACY_MUST_NOT_LOAD" not in probe.os.environ


def test_config_repr_contains_no_credentials_or_telephone_numbers():
    output = repr(probe.ProbeConfig.from_environ())
    assert all(value not in output for value in ENV.values())
