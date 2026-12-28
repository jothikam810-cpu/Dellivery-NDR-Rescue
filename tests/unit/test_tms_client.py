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


def test_runtime_tms_configuration_is_read_again_and_normalized(monkeypatch):
    monkeypatch.setenv("TMS_BASE_URL", "  https://first.tms.invalid///  ")
    monkeypatch.setenv("TMS_API_KEY", " first-key ")
    monkeypatch.setenv("TMS_TIMEOUT_SECONDS", "22")
    client._ensure_tms_config()
    first_client = client.http_client
    assert str(first_client.base_url) == "https://first.tms.invalid/"
    assert first_client.headers["Authorization"] == "Bearer first-key"
    assert first_client.timeout.read == 22

    monkeypatch.setenv("TMS_BASE_URL", "https://second.tms.invalid")
    monkeypatch.setenv("TMS_API_KEY", "second-key")
    client._ensure_tms_config()

    assert client.http_client is not first_client
    assert first_client.is_closed
    assert client.http_client.headers["Authorization"] == "Bearer second-key"
    client.http_client.close()


@pytest.mark.parametrize(
    "base_url",
    ["", "ftp://tms.invalid", "https:///missing-host", "https://tms.invalid:bad"],
)
def test_runtime_tms_configuration_rejects_invalid_base_url(monkeypatch, base_url):
    monkeypatch.setenv("TMS_BASE_URL", base_url)
    monkeypatch.setenv("TMS_API_KEY", "placeholder")

    with pytest.raises(client.TMSConfigurationError, match="TMS_BASE_URL"):
        client._ensure_tms_config()


def test_missing_tms_api_key_reports_environment_variable(monkeypatch):
    monkeypatch.setenv("TMS_BASE_URL", "https://tms.invalid")
    monkeypatch.delenv("TMS_API_KEY", raising=False)

    with pytest.raises(client.TMSConfigurationError, match="TMS_API_KEY"):
        client._ensure_tms_config()


def test_tms_base_path_is_preserved_when_joining_endpoint():
    assert client._endpoint_path("/v1/ndr", "https://tms.invalid/tms/") == "v1/ndr"
    assert client._endpoint_path("/v1/ndr", "https://tms.invalid") == "/v1/ndr"


def test_get_shipment_and_pincode_validate_only_documented_json_shapes(monkeypatch):
    client._ensure_tms_config()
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
