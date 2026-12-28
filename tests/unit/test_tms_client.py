from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

import backend.app.integrations.tms.client as client

client._ensure_tms_config()


class StubHttpClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def response(status_code, payload=None, headers=None):
    return httpx.Response(
        status_code,
        json=payload,
        headers=headers,
        request=httpx.Request("GET", "https://tms.invalid/test"),
    )


def fixture_json(name):
    return json.loads((Path(__file__).parents[1] / "fixtures" / name).read_text())


def test_get_ndr_events_uses_existing_request_parameters(monkeypatch):
    stub = StubHttpClient([response(200, {"data": [], "next_page": None})])
    monkeypatch.setattr(client, "http_client", stub)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: None)

    result = client.get_ndr_events(page=3, per_page=20)

    assert result == {"data": [], "next_page": None}
    assert stub.calls == [
        (
            "GET",
            "/v1/ndr",
            {"params": {"status": "open", "page": 3, "per_page": 20}},
        )
    ]


def test_client_uses_registry_limiter_for_configured_key():
    assert client.rate_limiter is client.rate_limiter_registry.get(client.API_KEY)


def test_tms_configuration_is_read_again_after_environment_changes(monkeypatch):
    monkeypatch.setattr(client, "http_client", None)
    monkeypatch.setattr(client, "_http_client_config", None)
    monkeypatch.setattr(client, "BASE_URL", None)
    monkeypatch.setattr(client, "API_KEY", None)
    monkeypatch.setattr(client, "rate_limiter", None)

    monkeypatch.setenv("TMS_BASE_URL", "https://first.example.invalid///")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-first-key")
    client._ensure_tms_config()
    first_client = client.http_client
    assert str(first_client.base_url).rstrip("/") == "https://first.example.invalid"
    assert first_client.headers["Authorization"] == "Bearer synthetic-first-key"

    monkeypatch.setenv("TMS_BASE_URL", "http://second.example.invalid/")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-second-key")
    client._ensure_tms_config()
    assert client.http_client is not first_client
    assert str(client.http_client.base_url).rstrip("/") == "http://second.example.invalid"
    assert client.http_client.headers["Authorization"] == "Bearer synthetic-second-key"
    assert client.rate_limiter is client.rate_limiter_registry.get("synthetic-second-key")


def test_source_mode_uses_current_environment(monkeypatch):
    monkeypatch.delenv("TMS_SOURCE_MODE", raising=False)
    monkeypatch.setenv("TMS_BASE_URL", "https://tms.example.invalid")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-test-api-key")
    assert client.get_source_mode() == "live"

    monkeypatch.delenv("TMS_API_KEY")
    assert client.get_source_mode() == "mock"
    monkeypatch.setenv("TMS_SOURCE_MODE", "mock")
    assert client.get_source_mode() == "mock"
    monkeypatch.setenv("TMS_SOURCE_MODE", "unexpected")
    with pytest.raises(client.TMSConfigurationError):
        client.get_source_mode()


@pytest.mark.parametrize("base_url", ["", "ftp://tms.example.invalid", "relative/path"])
def test_tms_base_url_requires_absolute_http_or_https(base_url):
    with pytest.raises(client.TMSConfigurationError):
        client.normalize_base_url(base_url)


def test_get_shipment_and_pincode_validate_only_documented_json_shapes(monkeypatch):
    stub = StubHttpClient(
        [
            response(200, fixture_json("tms_shipment.json")),
            response(200, fixture_json("tms_pincode.json")),
        ]
    )
    monkeypatch.setattr(client, "http_client", stub)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: None)

    shipment = client.get_shipment("AWB / fixture")
    pincode = client.validate_pincode("00411")

    assert shipment["status"] == "NDR"
    assert shipment["timeline"][0]["event"] == "ndr_created"
    assert pincode == fixture_json("tms_pincode.json")
    assert stub.calls[0][1] == "/v1/shipments/AWB%20%2F%20fixture"
    assert stub.calls[1][1] == "/v1/pincodes/00411"


def test_get_ndr_response_requires_documented_page_envelope(monkeypatch):
    stub = StubHttpClient([response(200, {"data": []})])
    monkeypatch.setattr(client, "http_client", stub)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: None)

    with pytest.raises(ValidationError):
        client.get_ndr_events()


def test_request_rejects_non_get_before_http_call(monkeypatch):
    stub = StubHttpClient([])
    monkeypatch.setattr(client, "http_client", stub)

    with pytest.raises(ValueError, match="Only GET"):
        client.request("POST", "/test")

    assert stub.calls == []


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retryable_status_is_classified(status):
    error = httpx.HTTPStatusError(
        "temporary",
        request=httpx.Request("GET", "https://tms.invalid/test"),
        response=response(status),
    )

    assert client.is_retryable_error(error)


def test_nonretryable_status_is_not_retried(monkeypatch):
    stub = StubHttpClient([response(400, {"error": "bad request"})])
    acquired = []
    monkeypatch.setattr(client, "http_client", stub)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: acquired.append(1))

    with pytest.raises(httpx.HTTPStatusError):
        client.request("GET", "/test")

    assert len(stub.calls) == 1
    assert acquired == [1]


@pytest.mark.parametrize("transient_failures", range(5))
def test_transient_http_500_failures_recover_within_retry_bound(
    monkeypatch, transient_failures
):
    failures = [response(500, {"error": "temporary"}) for _ in range(transient_failures)]
    stub = StubHttpClient(failures + [response(200, {"ok": True})])
    monkeypatch.setattr(client, "http_client", stub)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: None)
    monkeypatch.setattr(client, "backoff", lambda retry_state: 0)

    assert client.request("GET", "/test") == {"ok": True}
    assert len(stub.calls) == transient_failures + 1


def test_retry_after_supports_seconds_and_http_date():
    assert client.get_retry_after(response(429, headers={"Retry-After": "4.5"})) == 4.5
    future = datetime.now(timezone.utc) + timedelta(seconds=60)
    delay = client.get_retry_after(
        response(429, headers={"Retry-After": format_datetime(future, usegmt=True)})
    )
    assert 0 <= delay <= 60


def test_retry_after_invalid_value_is_zero():
    assert client.get_retry_after(response(429, headers={"Retry-After": "invalid"})) == 0
