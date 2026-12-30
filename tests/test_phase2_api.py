import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.main import create_app
from app.db.base import Base, utc_now
from app.db.seed import seed_database
from app.db.session import get_db
from app.services.env_sync_service import EnvSyncService
from app.services.log_service import LogService, broadcaster
from app.services.settings_service import SettingsService


@pytest.fixture()
def api_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with factory() as seed_session:
        seed_database(seed_session)

    def _override_get_db():
        db: Session = factory()
        try:
            yield db
        finally:
            db.close()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_env = Path(tmp) / ".env"
        tmp_env.write_text(
            'LINKEDIN_PASSWORD="init_secret_pw"\nGROQ_API_KEY="gsk_init_1234"\n',
            encoding="utf-8",
        )

        app = create_app()
        app.dependency_overrides[get_db] = _override_get_db

        # Patch SettingsService default EnvSyncService path so tests never touch repo .env
        orig_init = SettingsService.__init__

        def _patched_settings_init(self, env_sync=None):
            orig_init(self, env_sync=env_sync or EnvSyncService(tmp_env))

        with (
            patch("app.api.main._reconcile_stale_runs"),
            patch.object(SettingsService, "__init__", _patched_settings_init),
        ):
            with TestClient(app) as client:
                yield client, factory, tmp_env

    engine.dispose()


def test_health_and_openapi_docs(api_client):
    client, _, _ = api_client
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["db_connected"] is True
    assert body["has_profile"] is True

    docs = client.get("/docs")
    assert docs.status_code == 200
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert "/api/applications" in schema.json()["paths"]


def test_applications_crud_dashboard_and_export(api_client):
    client, _, _ = api_client

    create_resp = client.post(
        "/api/applications",
        json={
            "job_title": "Staff Python Engineer",
            "company_name": "Vector Labs",
            "location": "Remote",
            "status": "submitted",
            "job_description": "FastAPI + MySQL backend role.",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    app_id = created["id"]
    assert created["source"] == "manual"
    assert len(created["status_history"]) == 1

    # Update status to interview
    patch_resp = client.patch(
        f"/api/applications/{app_id}",
        json={"status": "interview", "status_note": "Tech screen booked", "notes": "Strong match"},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["status"] == "interview"
    assert len(patched["status_history"]) == 2

    # Search & list
    list_resp = client.get("/api/applications", params={"q": "Vector"})
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Export CSV & JSON
    csv_resp = client.get("/api/applications/export", params={"format": "csv"})
    assert csv_resp.status_code == 200
    assert "Staff Python Engineer" in csv_resp.text

    json_resp = client.get("/api/applications/export", params={"format": "json"})
    assert json_resp.status_code == 200
    assert json_resp.json()[0]["company_name_raw"] == "Vector Labs"

    # Dashboard endpoints
    summary = client.get("/api/dashboard/summary").json()
    assert summary["total_submitted"] == 1
    assert summary["interviews_total"] == 1

    trends = client.get("/api/dashboard/daily-trends", params={"days": 7}).json()
    assert len(trends) == 7

    breakdowns = client.get("/api/dashboard/breakdowns").json()
    assert len(breakdowns["top_companies"]) == 1

    # Delete
    del_resp = client.delete(f"/api/applications/{app_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/applications/{app_id}").status_code == 404


def test_filters_crud_and_tester(api_client):
    client, _, _ = api_client

    bad = client.post(
        "/api/filters",
        json={"rule_type": "excluded_title_keyword", "pattern": "[bad", "match_mode": "regex"},
    )
    assert bad.status_code == 400

    bulk = client.post(
        "/api/filters/bulk",
        json={"rule_type": "required_keyword", "patterns": ["Python", "FastAPI"], "match_mode": "contains"},
    )
    assert bulk.status_code == 201
    assert len(bulk.json()["created"]) == 2

    test_ok = client.post(
        "/api/filters/test",
        json={
            "title": "Senior Backend Engineer",
            "company_name": "Good Co",
            "description": "Python and FastAPI",
        },
    )
    assert test_ok.status_code == 200
    assert test_ok.json()["allowed"] is True

    excluded = client.post(
        "/api/filters",
        json={
            "rule_type": "excluded_company",
            "pattern": "Tata Consultancy Services",
            "match_mode": "contains",
        },
    )
    assert excluded.status_code == 201

    test_excluded = client.post(
        "/api/filters/test",
        json={
            "title": "Backend Engineer",
            "company_name": "Tata Consultancy Services",
            "description": "Python",
        },
    )
    assert test_excluded.status_code == 200
    assert test_excluded.json()["allowed"] is False
    assert test_excluded.json()["skip_reason"] == "excluded_company"


def test_settings_masking_and_env_sync(api_client):
    client, _, tmp_env = api_client

    items = client.get("/api/settings").json()
    groq_item = next(i for i in items if i["key"] == "groq_api_key")
    assert groq_item["is_secret"] is True
    assert groq_item["value"] is None
    assert groq_item["is_set"] is True
    assert groq_item["masked_hint"] == "••••••••1234"

    # Masked placeholder must not overwrite real secret
    upd = client.put(
        "/api/settings",
        json={"updates": {"groq_api_key": "••••••••1234", "daily_application_goal": "20"}},
    )
    assert upd.status_code == 200
    assert 'GROQ_API_KEY="gsk_init_1234"' in tmp_env.read_text(encoding="utf-8")

    preview = client.post("/api/settings/sync-env/preview").json()
    assert "gsk_init_1234" not in preview["unified_diff"]

    db_test = client.post("/api/settings/test-db").json()
    assert db_test["ok"] is True


def test_logs_and_websocket_stream(api_client):
    client, factory, _ = api_client

    with factory() as session:
        LogService.write_log(session, message="Old log", level="INFO", timestamp=utc_now() - timedelta(days=45))
        LogService.write_log(session, message="Recent log", level="WARNING", node_name="should_apply")

    logs = client.get("/api/logs", params={"level": "WARNING"}).json()
    assert len(logs) == 1
    assert logs[0]["message"] == "Recent log"

    pruned = client.post("/api/logs/prune", json={"retention_days": 30}).json()
    assert pruned["deleted_count"] == 1

    # WebSocket live broadcast & replay
    ev = broadcaster.publish("log", {"level": "INFO", "message": "WS hello"})
    with client.websocket_connect(f"/ws/events?after_id={ev['event_id'] - 1}") as ws:
        received = ws.receive_json()
        assert received["type"] == "log"
        assert received["payload"]["message"] == "WS hello"

        ws.send_text("ping")
        assert ws.receive_json()["type"] == "pong"
