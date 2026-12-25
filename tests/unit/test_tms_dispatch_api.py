from fastapi.testclient import TestClient
from backend.app.main import app, get_store
from backend.app.workflow.store import WorkflowStore


def test_accepted_without_readback_escalates_then_reconciles_read_only(monkeypatch, tmp_path):
    store = WorkflowStore(tmp_path / "dispatch.sqlite3")
    store.ingest_case("n", "awb", "en")
    store.set_pending_action("n", "convert_prepaid")
    store.confirm_pending_action("n")
    calls = []
    remote = {"awb": "awb", "payment_mode": "COD"}
    monkeypatch.setenv("TMS_WRITES_ENABLED", "true")
    monkeypatch.setattr("backend.app.main.execute_tms_action", lambda *args: calls.append(args))
    monkeypatch.setattr("backend.app.integrations.tms.client.get_shipment", lambda awb: remote.copy())
    app.dependency_overrides[get_store] = lambda: store
    try:
        client = TestClient(app)
        headers = {"Authorization": "Bearer test-placeholder-ops-token"}
        url = "/api/cases/n/execute-action"
        result = client.post(url, headers=headers, json={})
        assert result.status_code == 200
        assert result.json()["outcome"] == "tms_write_accepted_unverified"
        assert result.json()["action_verified"] is False
        assert result.json()["delivery_verified"] is False
        assert store.get_case("n").state == "escalated"
        assert client.post(url, headers=headers, json={}).status_code == 409
        reconcile = "/api/cases/n/reconcile-action"
        assert client.post(reconcile).status_code == 401
        assert client.post(reconcile, headers=headers).json()["action_verified"] is False
        remote["payment_mode"] = "prepaid"
        checked = client.post(reconcile, headers=headers)
        assert checked.status_code == 200
        assert checked.json()["action_verified"] is True
        assert checked.json()["delivery_verified"] is False
        assert store.get_case("n").state == "resolved"
        assert len(calls) == 1
    finally:
        app.dependency_overrides.clear()
