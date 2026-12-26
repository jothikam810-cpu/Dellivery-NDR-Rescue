from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app

def test_root_redirects_to_react_dashboard():
    client = TestClient(app)
    dist = Path(__file__).resolve().parents[2] / "frontend" / "react" / "dist" / "index.html"
    response = client.get("/ui/", follow_redirects=False)
    if dist.is_file():
        assert response.status_code == 200
        assert 'id="root"' in response.text
        assert "/ui/assets/" in response.text
    else:
        assert response.status_code == 404
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 307
    assert root.headers["location"] == "/ui/"
