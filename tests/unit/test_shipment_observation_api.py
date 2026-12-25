from fastapi.testclient import TestClient
from backend.app.main import app, get_store
from backend.app.workflow.store import WorkflowStore

def test_shipment_refresh_read_only_and_authenticated(monkeypatch, tmp_path):
    store = WorkflowStore(tmp_path / "observations.sqlite3")
    store.ingest_case("n", "awb", "en")
    calls = []
    def read(awb):
        calls.append(awb)
        return {"awb":awb,"status":"NDR","timeline":[
            {"at":"2026-12-24T10:00:00+05:30","event":"ndr_created","detail":"private address"}]}
    monkeypatch.setattr("backend.app.integrations.tms.client.get_shipment",read)
    app.dependency_overrides[get_store] = lambda: store
    try:
        client = TestClient(app)
        url = "/api/cases/n/refresh-shipment"
        headers = {"Authorization":"Bearer test-placeholder-ops-token"}
        assert client.post(url).status_code == 401
        assert not calls
        response = client.post(url,headers=headers)
        assert response.status_code == 200
        assert calls == ["awb"]
        assert response.json()["timeline"][0]["event"] == "ndr_created"
        assert "private address" not in response.text
        detail = client.get("/api/cases/n",headers=headers)
        assert detail.json()["shipment_observation"]["status"] == "ndr"
        assert client.get("/api/metrics",headers=headers).json()["rescued"] is None
    finally:
        app.dependency_overrides.clear()
