from datetime import datetime, timedelta
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from backend.app.integrations.tms.schemas import (
    AddressRequest,
    NdrPageResponse,
    NdrQuery,
    OptOutRequest,
    PaymentModeRequest,
    ReattemptRequest,
    RtoRequest,
    SandboxNdrRequest,
    TenantRequest,
    WebhookRegistrationRequest,
)


def next_allowed_date():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    for offset in range(4):
        candidate = today + timedelta(days=offset)
        if candidate.weekday() != 6:
            return candidate
    raise AssertionError("Expected a non-Sunday in the three-day window")


def fixture_json(name):
    return json.loads((Path(__file__).parents[1] / "fixtures" / name).read_text())


def test_reattempt_schema_accepts_documented_date_and_slots():
    value = ReattemptRequest(date=next_allowed_date(), slot="afternoon", note="Call on arrival")

    assert value.slot == "afternoon"
    assert value.model_dump(mode="json")["date"] == next_allowed_date().isoformat()


@pytest.mark.parametrize("slot", ["night", "", "MORNING"])
def test_reattempt_schema_rejects_undocumented_slots(slot):
    with pytest.raises(ValidationError):
        ReattemptRequest(date=next_allowed_date(), slot=slot, note="fixture")


def test_reattempt_schema_rejects_sunday_and_out_of_window():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    days_to_sunday = (6 - today.weekday()) % 7
    sunday = today + timedelta(days=days_to_sunday)
    if days_to_sunday > 3:
        sunday = today + timedelta(days=6)
    for invalid_date in (sunday, today - timedelta(days=1), today + timedelta(days=4)):
        with pytest.raises(ValidationError):
            ReattemptRequest(date=invalid_date, slot="morning", note="fixture")


def test_documented_request_schemas_reject_extra_fields():
    with pytest.raises(ValidationError):
        AddressRequest(line1="1 Main", landmark="Shop", city="Pune", pincode="411001", phone="raw")


def test_documented_request_models_have_expected_keys():
    assert NdrQuery().model_dump(exclude_none=True) == {
        "status": "open",
        "page": 1,
        "per_page": 50,
    }
    assert PaymentModeRequest().model_dump() == {"mode": "prepaid"}
    assert OptOutRequest().model_dump() == {}
    assert RtoRequest(reason="customer refusal").model_dump() == {
        "reason": "customer refusal"
    }
    assert TenantRequest(name="mock tenant").model_dump() == {"name": "mock tenant"}
    assert SandboxNdrRequest(
        reason_code="fixture", language="en", customer_name="Test Customer"
    ).model_dump() == {
        "reason_code": "fixture",
        "language": "en",
        "customer_name": "Test Customer",
    }
    assert str(WebhookRegistrationRequest(url="https://example.invalid/hook").url) == (
        "https://example.invalid/hook"
    )


def test_ndr_page_response_validates_only_documented_envelope():
    result = NdrPageResponse.model_validate(
        {"data": [fixture_json("tms_ndr_event.json")], "next_page": None}
    )
    assert result.next_page is None
    assert result.data[0].ndr_id == "ndr-fixture-001"
    with pytest.raises(ValidationError):
        NdrPageResponse.model_validate({"data": []})


def test_verified_shipment_and_pincode_fixtures_match_adapters():
    from backend.app.integrations.tms.schemas import PincodeResponse, ShipmentResponse

    shipment = ShipmentResponse.model_validate(fixture_json("tms_shipment.json"))
    pincode = PincodeResponse.model_validate(fixture_json("tms_pincode.json"))

    assert shipment.status == "NDR"
    assert shipment.timeline[0].event == "ndr_created"
    assert pincode.valid is True
    assert pincode.serviceable is True
