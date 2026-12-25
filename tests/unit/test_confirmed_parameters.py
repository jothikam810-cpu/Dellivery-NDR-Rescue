from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app, get_store
from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.parameters import collect, validate

def test_persistent_payload_and_substitution(tmp_path, monkeypatch):
    store = WorkflowStore(tmp_path / "parameters.sqlite3")
    store.ingest_case("n", "a", "en")
    case = store.set_pending_action("n", "correct_address")
    payload = dict(line1="12 Example Road", landmark="Park", city="Bengaluru", pincode="560001")
    store.save_proposal("n", case.pending_action_id, payload)
    with pytest.raises(ValueError): store.confirm_pending_action("n", {**payload, "pincode":"600001"})
    store.confirm_pending_action("n", payload)
    with pytest.raises(ValueError): store.save_proposal("n", case.pending_action_id, {})
    store = WorkflowStore(store.database_path)
    assert store.get_proposal(case.pending_action_id) == payload
    calls = []
    monkeypatch.setenv("TMS_WRITES_ENABLED", "true")
    monkeypatch.setattr("backend.app.main.execute_tms_action", lambda *args: calls.append(args))
    monkeypatch.setattr("backend.app.integrations.tms.client.get_shipment",
                        lambda awb: {"awb": awb, "address": payload})
    app.dependency_overrides[get_store] = lambda: store
    try:
        client = TestClient(app)
        headers = {"Authorization":"Bearer test-placeholder-ops-token"}
        url = "/api/cases/n/execute-action"
        assert client.post(url, headers=headers, json={"payload":{**payload,"pincode":"600001"}}).status_code == 409
        assert not calls
        assert client.post(url, headers=headers, json={"payload":{}}).status_code == 200
        assert calls[0][2] == payload
    finally: app.dependency_overrides.clear()

@pytest.mark.parametrize("text,slot", [("morning","morning"),("सुबह","morning"),("மாலை","evening"),("shaam","evening")])
def test_slot_collection(text,slot):
    assert collect("schedule_reattempt",text)["slot"] == slot

def test_address_recovery():
    data = collect("correct_address", "line1: 12 Road; landmark: Park; city: Bengaluru; pincode: 123")
    with pytest.raises(ValueError): validate("correct_address",data)
    assert validate("correct_address",collect("correct_address","560001",data))["pincode"] == "560001"

def test_address_pincode_serviceability_requirement():
    data = {"line1": "12 Road", "landmark": "Park", "city": "Bengaluru"}
    # Missing pincode
    with pytest.raises(ValueError):
        validate("correct_address", data)
    # Valid pincode format (e.g. 560001) passes validation
    data["pincode"] = "560001"
    validated = validate("correct_address", data)
    assert validated["pincode"] == "560001"
