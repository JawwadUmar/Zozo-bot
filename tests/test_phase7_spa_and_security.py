from fastapi.testclient import TestClient

from app.api.main import create_app


def test_spa_routes_and_api_404_isolation():
    app = create_app()
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "text/html" in root.headers["content-type"]
        assert "Zozo-bot" in root.text

        spa_route = client.get("/applications")
        assert spa_route.status_code == 200
        assert "text/html" in spa_route.headers["content-type"]

        api_missing = client.get("/api/does-not-exist")
        assert api_missing.status_code == 404
