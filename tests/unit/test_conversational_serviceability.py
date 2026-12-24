
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app, get_store
from backend.app.workflow.store import WorkflowStore
@pytest.mark.parametrize("result,confirmed", [
    ({"pincode":"560001","valid":True,"serviceable":True}, True),
    ({"pincode":"560001","valid":True,"serviceable":False}, False),
    ({"pincode":"560001","valid":False,"serviceable":True}, False),
    ({"pincode":"600001","valid":True,"serviceable":True}, False),
    (None, False),
])
def test_serviceability_confirmation(tmp_path, monkeypatch, result, confirmed):
    store = WorkflowStore(tmp_path / "serviceability.sqlite3")
    store.ingest_case("ndr-pin", "awb-pin", "en")
    case = store.set_pending_action("ndr-pin", "correct_address")
    payload = {
        "line1":"12 Example Road",
        "landmark":"Park",
        "city":"Bengaluru",
        "pincode":"560001",
    }
    store.save_proposal("ndr-pin", case.pending_action_id, payload)
    calls = []
    def lookup(pin):
        calls.append(pin)
        if result is None:
            raise TimeoutError("Simulated timeout")
        return result
    monkeypatch.setattr(
        "backend.app.integrations.tms.client.validate_pincode",
        lookup,
    )
    app.dependency_overrides[get_store] = lambda: store
    try:
        client = TestClient(app)
        response = client.post(
            "/api/cases/ndr-pin/simulate-turn",
            headers={"Authorization":"Bearer test-placeholder-ops-token"},
            json={"text":"Yes"},
        )
        assert response.status_code == 200
        assert response.json()["action_confirmed"] is confirmed
        assert response.json()["tms_action_executed"] is False
        assert calls == ["560001"]
        assert store.get_proposal(case.pending_action_id) == payload
        assert bool(store.get_case("ndr-pin").action_confirmed) is confirmed
    finally:
        app.dependency_overrides.clear()
