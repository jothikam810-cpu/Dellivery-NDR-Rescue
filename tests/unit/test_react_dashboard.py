from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app

def test_react_dashboard_or_legacy_fallback():
    client = TestClient(app)
    dist = Path(__file__).resolve().parents[2] / "frontend" / "react" / "dist" / "index.html"
    response = client.get("/ui/", follow_redirects=False)
    if dist.is_file():
        assert response.status_code == 200
        assert 'id="root"' in response.text
        assert "/ui/assets/" in response.text
    else:
        assert response.status_code in {302, 307, 308}
        assert response.headers["location"] == "/"
    assert client.get("/").status_code == 200
