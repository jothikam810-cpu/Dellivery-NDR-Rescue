from datetime import datetime, timedelta
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from pydantic import ValidationError

import backend.app.integrations.tms.client as client
from backend.app.integrations.tms.idempotency import IdempotencyJournal, OperationState


def fixture_json(name):
    return json.loads((Path(__file__).parents[1] / "fixtures" / name).read_text())


class StubHttpClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def response(status, body=None):
    return httpx.Response(
        status,
        json=body,
        request=httpx.Request("GET", "https://tms.invalid/test"),
    )


def valid_date():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    for offset in range(4):
        candidate = today + timedelta(days=offset)
        if candidate.weekday() != 6:
            return candidate.isoformat()
    raise AssertionError


def use_journal(monkeypatch, tmp_path):
    journal = IdempotencyJournal(tmp_path / "writes.sqlite3")
    monkeypatch.setattr(client, "get_idempotency_journal", lambda: journal)
    monkeypatch.setattr(client.rate_limiter, "acquire", lambda: None)
    monkeypatch.setattr(client, "backoff", lambda retry_state: 0)
    return journal


def test_reattempt_write_sends_typed_payload_and_persistent_key(monkeypatch, tmp_path):
    journal = use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(200, {"accepted": True})])
    monkeypatch.setattr(client, "http_client", stub)

    result = client.schedule_reattempt(
        "awb-fixture-1",
        {"date": valid_date(), "slot": "morning", "note": "customer confirmed"},
        idempotency_key="write-fixture-1",
    )

    method, path, kwargs = stub.calls[0]
    assert (method, path) == ("POST", "/v1/shipments/awb-fixture-1/reattempt")
    assert kwargs["json"]["slot"] == "morning"
    assert kwargs["headers"] == {"Idempotency-Key": "write-fixture-1"}
    assert result.response == {"accepted": True}
    assert journal.reserve(
        "write-fixture-1",
        {
            "method": "POST",
            "path": path,
            "body": kwargs["json"],
        },
    ).state is OperationState.SUCCEEDED


def test_repeat_of_succeeded_key_does_not_send_duplicate_write(monkeypatch, tmp_path):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(200, {"accepted": True})])
    monkeypatch.setattr(client, "http_client", stub)
    body = {"date": valid_date(), "slot": "evening", "note": "confirmed"}

    client.schedule_reattempt("awb-fixture-2", body, idempotency_key="same-key")
    repeated = client.schedule_reattempt("awb-fixture-2", body, idempotency_key="same-key")

    assert len(stub.calls) == 1
    assert repeated.state is OperationState.SUCCEEDED
    assert repeated.response is None


@pytest.mark.parametrize(
    ("method_name", "args", "path", "payload"),
    [
        ("convert_to_prepaid", (), "/payment-mode", {"mode": "prepaid"}),
        ("mark_rto", ("customer refusal",), "/rto", {"reason": "customer refusal"}),
        ("opt_out", (), "/opt-out", {}),
    ],
)
def test_documented_shipment_writes_use_idempotency(
    monkeypatch, tmp_path, method_name, args, path, payload
):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(200, {"ok": True})])
    monkeypatch.setattr(client, "http_client", stub)

    getattr(client, method_name)("awb-write-fixture", *args, idempotency_key=f"key-{method_name}")

    method, actual_path, kwargs = stub.calls[0]
    assert method == "POST"
    assert actual_path == f"/v1/shipments/awb-write-fixture{path}"
    assert kwargs["json"] == payload
    assert kwargs["headers"]["Idempotency-Key"] == f"key-{method_name}"


def test_address_write_fails_closed_without_verified_serviceability_mapping(
    monkeypatch, tmp_path
):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(200, {"coverage": "unknown-shape"})])
    monkeypatch.setattr(client, "http_client", stub)

    with pytest.raises(ValidationError):
        client.correct_address(
            "awb-address",
            {"line1": "10 Example Road", "landmark": "Test shop", "city": "Pune", "pincode": "411001"},
            idempotency_key="address-key",
        )

    assert len(stub.calls) == 1
    assert stub.calls[0][0] == "GET"
    assert stub.calls[0][1] == "/v1/pincodes/411001"


def test_address_write_requires_serviceability_before_mutation(monkeypatch, tmp_path):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient(
        [response(200, {**fixture_json("tms_pincode.json"), "pincode": "411001"}), response(200, {"accepted": True})]
    )
    monkeypatch.setattr(client, "http_client", stub)

    result = client.correct_address(
        "awb-address",
        {"line1": "10 Example Road", "landmark": "Test shop", "city": "Pune", "pincode": "411001"},
        idempotency_key="address-key",
    )

    assert [call[0] for call in stub.calls] == ["GET", "POST"]
    assert stub.calls[1][1] == "/v1/shipments/awb-address/address"
    assert result.response == {"accepted": True}


def test_unsafe_pincode_stops_address_write(monkeypatch, tmp_path):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient(
        [response(200, {"pincode": "411001", "valid": False, "serviceable": False})]
    )
    monkeypatch.setattr(client, "http_client", stub)

    with pytest.raises(ValueError, match="not serviceable"):
        client.correct_address(
            "awb-address",
            {"line1": "10 Example Road", "landmark": "Test shop", "city": "Pune", "pincode": "411001"},
            idempotency_key="address-key",
        )

    assert len(stub.calls) == 1


def test_lost_response_retries_same_key_then_reconciles_and_escalates(
    monkeypatch, tmp_path
):
    journal = use_journal(monkeypatch, tmp_path)
    timeout = httpx.ReadTimeout("lost response")
    stub = StubHttpClient(
        [timeout] * client.MAX_ATTEMPTS
        + [response(200, {"status": "in_transit", "timeline": [{"at": "fixture-time", "event": "scan", "detail": "fixture"}]})]
    )
    monkeypatch.setattr(client, "http_client", stub)
    body = {"date": valid_date(), "slot": "morning", "note": "confirmed"}

    with pytest.raises(client.WriteOutcomeUncertain) as captured:
        client.schedule_reattempt("awb-lost", body, idempotency_key="lost-key")

    assert captured.value.escalation_required is True
    assert captured.value.shipment_snapshot == {
        "status": "in_transit",
        "timeline": [{"at": "fixture-time", "event": "scan", "detail": "fixture"}],
    }
    write_calls = [call for call in stub.calls if call[0] == "POST"]
    assert len(write_calls) == client.MAX_ATTEMPTS
    assert {call[2]["headers"]["Idempotency-Key"] for call in write_calls} == {"lost-key"}
    reservation = journal.reserve(
        "lost-key",
        {"method": "POST", "path": "/v1/shipments/awb-lost/reattempt", "body": body},
    )
    assert reservation.state is OperationState.UNCERTAIN


def test_retryable_http_500_reuses_idempotency_key_then_succeeds(monkeypatch, tmp_path):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(500, {"error": "temporary"}), response(200, {"ok": True})])
    monkeypatch.setattr(client, "http_client", stub)

    client.convert_to_prepaid("awb-prepaid", idempotency_key="prepaid-key")

    assert len(stub.calls) == 2
    assert all(call[2]["headers"]["Idempotency-Key"] == "prepaid-key" for call in stub.calls)


@pytest.mark.parametrize(
    ("invoke", "path", "payload"),
    [
        (lambda: client.create_tenant("mock tenant", idempotency_key="tenant-key"), "/v1/sandbox/tenants", {"name": "mock tenant"}),
        (lambda: client.register_webhook("https://example.invalid/hook", idempotency_key="webhook-key"), "/v1/webhooks", {"url": "https://example.invalid/hook"}),
        (lambda: client.create_sandbox_ndr("fixture", "en", "Test Customer", idempotency_key="ndr-key"), "/v1/sandbox/ndr", {"reason_code": "fixture", "language": "en", "customer_name": "Test Customer"}),
    ],
)
def test_all_other_documented_post_operations_are_typed_and_idempotent(
    monkeypatch, tmp_path, invoke, path, payload
):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([response(200, {"accepted": True})])
    monkeypatch.setattr(client, "http_client", stub)

    invoke()

    method, actual_path, kwargs = stub.calls[0]
    assert method == "POST"
    assert actual_path == path
    assert kwargs["json"] == payload
    assert kwargs["headers"]["Idempotency-Key"] in {
        "tenant-key",
        "webhook-key",
        "ndr-key",
    }

@pytest.mark.parametrize(
    "pincode",
    ["000000", "012345", "abc", "12345", "1234567"],
)
def test_malformed_pincode_never_reaches_tms(
    monkeypatch, tmp_path, pincode
):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([])
    monkeypatch.setattr(client, "http_client", stub)
    with pytest.raises(ValidationError):
        client.correct_address(
            "awb-invalid-pincode",
            {
                "line1": "10 Example Road",
                "landmark": "Test shop",
                "city": "Pune",
                "pincode": pincode,
            },
            idempotency_key="invalid-address-key",
        )
    assert stub.calls == []
@pytest.mark.parametrize(
    ("valid", "serviceable"),
    [(True, False), (False, True), (False, False)],
)
def test_address_requires_both_validity_and_serviceability(
    monkeypatch, tmp_path, valid, serviceable
):
    use_journal(monkeypatch, tmp_path)
    stub = StubHttpClient([
        response(200, {
            "pincode": "411001",
            "valid": valid,
            "serviceable": serviceable,
        })
    ])
    monkeypatch.setattr(client, "http_client", stub)
    with pytest.raises(ValueError, match="not serviceable"):
        client.correct_address(
            "awb-unsafe-address",
            {
                "line1": "10 Example Road",
                "landmark": "Test shop",
                "city": "Pune",
                "pincode": "411001",
            },
            idempotency_key="unsafe-address-key",
        )
    assert len(stub.calls) == 1
    assert stub.calls[0][0] == "GET"
    assert stub.calls[0][1] == "/v1/pincodes/411001"
