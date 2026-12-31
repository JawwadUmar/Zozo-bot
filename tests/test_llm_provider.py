import io
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.llm import get_llm
from app.api.main import create_app
from app.config.settings import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    AppSettings,
)
from app.db.base import Base
from app.db.models import AppSetting
from app.db.seed import seed_database
from app.db.session import get_db
from app.services.env_sync_service import EnvSyncService
from app.services.resume_parser_service import (
    ParsedResumeSchema,
    ResumeParserService,
)
from app.services.settings_service import SettingsService
from app.utils.redaction import redact_text


def _make_docx_bytes(text: str) -> bytes:
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


def test_settings_provider_helpers_and_missing_credentials():
    groq_settings = AppSettings(
        _env_file=None,
        linkedin_email="a@example.com",
        linkedin_password="pw",
        llm_provider="groq",
        groq_api_key="gsk_123",
        gemini_api_key="",
    )
    assert groq_settings.active_llm_provider == "groq"
    assert groq_settings.active_llm_model == DEFAULT_GROQ_MODEL
    assert groq_settings.has_groq_api_key is True
    assert groq_settings.has_gemini_api_key is False
    assert groq_settings.has_llm_api_key is True
    assert groq_settings.missing_required_credentials() == []

    gemini_missing = AppSettings(
        _env_file=None,
        linkedin_email="a@example.com",
        linkedin_password="pw",
        llm_provider="  GEMINI  ",
        groq_api_key="gsk_123",
        gemini_api_key="",
    )
    assert gemini_missing.active_llm_provider == "gemini"
    assert gemini_missing.active_llm_model == DEFAULT_GEMINI_MODEL
    assert gemini_missing.has_llm_api_key is False
    assert gemini_missing.missing_required_credentials() == ["GEMINI_API_KEY"]

    gemini_ok = AppSettings(
        _env_file=None,
        linkedin_email="a@example.com",
        linkedin_password="pw",
        llm_provider="gemini",
        groq_api_key="",
        gemini_api_key="AQ.test_key",
        gemini_model="gemini-3.5-flash",
    )
    assert gemini_ok.active_llm_model == "gemini-3.5-flash"
    assert gemini_ok.has_llm_api_key is True
    assert gemini_ok.missing_required_credentials() == []

    unsupported = AppSettings(
        _env_file=None,
        linkedin_email="a@example.com",
        linkedin_password="pw",
        llm_provider="openai",
    )
    assert unsupported.missing_required_credentials() == ["LLM_PROVIDER (unsupported: openai)"]

    disabled_eval = AppSettings(
        _env_file=None,
        linkedin_email="a@example.com",
        linkedin_password="pw",
        llm_provider="gemini",
        gemini_api_key="",
        enable_llm_job_evaluation=False,
    )
    assert disabled_eval.missing_required_credentials() == []


def test_get_llm_switches_between_groq_and_gemini():
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_groq import ChatGroq

    groq_settings = AppSettings(
        _env_file=None,
        llm_provider="groq",
        groq_api_key="gsk_test",
        groq_model="openai/gpt-oss-120b",
        groq_temperature=0.2,
    )
    with patch("app.agent.llm.get_settings", return_value=groq_settings):
        client = get_llm()
        assert isinstance(client, ChatGroq)
        assert client.model_name == "openai/gpt-oss-120b"

    gemini_settings = AppSettings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="AQ.test_dummy",
        gemini_model="gemini-3.5-flash-lite",
        groq_temperature=0.4,
    )
    with patch("app.agent.llm.get_settings", return_value=gemini_settings):
        client = get_llm()
        assert isinstance(client, ChatGoogleGenerativeAI)
        assert client.model == "gemini-3.5-flash-lite"

    missing_gemini = AppSettings(_env_file=None, llm_provider="gemini", gemini_api_key="")
    with patch("app.agent.llm.get_settings", return_value=missing_gemini):
        assert get_llm() is None

    unsupported = AppSettings(_env_file=None, llm_provider="unknown")
    with patch("app.agent.llm.get_settings", return_value=unsupported):
        assert get_llm() is None


def test_redaction_masks_gemini_api_key():
    fake_settings = AppSettings(_env_file=None, gemini_api_key="AQ.super_secret_gemini_key")
    with patch("app.utils.redaction.get_settings", return_value=fake_settings):
        out = redact_text("Header key AQ.super_secret_gemini_key failed")
    assert "AQ.super_secret_gemini_key" not in out
    assert "***REDACTED***" in out


def test_settings_service_validates_provider_and_preserves_gemini_secret(db_session: Session):
    seed_database(db_session)
    with tempfile.TemporaryDirectory() as tmp:
        env_path = Path(tmp) / ".env"
        env_path.write_text('GEMINI_API_KEY="AQ.initial_9876"\n', encoding="utf-8")
        svc = SettingsService(EnvSyncService(env_path))

        with pytest.raises(ValueError, match="Invalid llm_provider"):
            svc.update_settings(db_session, {"llm_provider": "anthropic"}, sync_env=True)

        svc.update_settings(
            db_session,
            {"llm_provider": " GEMINI ", "gemini_api_key": "••••••••9876"},
            sync_env=True,
        )
        env_text = env_path.read_text(encoding="utf-8")
        assert 'LLM_PROVIDER="gemini"' in env_text
        assert 'GEMINI_API_KEY="AQ.initial_9876"' in env_text

        row = db_session.scalar(select(AppSetting).where(AppSetting.key == "gemini_api_key"))
        assert row is not None and row.value is None


def test_health_and_test_llm_endpoints_for_gemini():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with factory() as s:
        seed_database(s)

    def _override_db():
        db: Session = factory()
        try:
            yield db
        finally:
            db.close()

    gemini_settings = AppSettings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="AQ.test_secret",
        gemini_model="gemini-3.5-flash-lite",
    )
    fake_client = MagicMock()
    fake_client.invoke.return_value = SimpleNamespace(
        content=[{"type": "text", "text": "OK.", "extras": {"signature": "abc"}}]
    )

    app = create_app()
    app.dependency_overrides[get_db] = _override_db
    try:
        with (
            patch("app.api.main._reconcile_stale_runs"),
            patch("app.api.routers.health.get_settings", return_value=gemini_settings),
            patch("app.api.routers.settings.get_settings", return_value=gemini_settings),
            patch("app.api.routers.settings.get_llm", return_value=fake_client),
        ):
            with TestClient(app) as client:
                health = client.get("/api/health").json()
                assert health["llm_provider"] == "gemini"
                assert health["has_gemini_api_key"] is True
                assert health["has_llm_api_key"] is True

                test_res = client.post("/api/settings/test-llm").json()
                assert test_res["ok"] is True
                assert "Gemini (gemini-3.5-flash-lite) responded: OK." in test_res["detail"]

        missing_settings = AppSettings(_env_file=None, llm_provider="gemini", gemini_api_key="")
        with (
            patch("app.api.main._reconcile_stale_runs"),
            patch("app.api.routers.settings.get_settings", return_value=missing_settings),
            patch("app.api.routers.settings.get_llm", return_value=None),
        ):
            with TestClient(app) as client:
                test_res = client.post("/api/settings/test-llm").json()
                assert test_res["ok"] is False
                assert "GEMINI_API_KEY" in test_res["detail"]
    finally:
        engine.dispose()


def test_resume_parser_uses_gemini_model_attr_and_warning(db_session: Session):
    seed_database(db_session)
    with tempfile.TemporaryDirectory() as tmp:
        gemini_missing = AppSettings(
            _env_file=None, data_dir=tmp, llm_provider="gemini", gemini_api_key=""
        )
        docx_bytes = _make_docx_bytes("Jane Doe\njane@example.com\nPython")
        with patch("app.services.resume_parser_service.get_settings", return_value=gemini_missing):
            resume = ResumeParserService.save_upload(
                db_session, filename="r.docx", content=docx_bytes
            )
            with patch("app.services.resume_parser_service.get_llm", return_value=None):
                preview = ResumeParserService.parse_resume(db_session, resume.id)
            assert "GEMINI_API_KEY" in (preview["warning"] or "")

            structured = MagicMock()
            structured.invoke.return_value = ParsedResumeSchema(full_name="Jane Doe")
            fake_gemini = SimpleNamespace(
                model="gemini-3.5-flash-lite",
                with_structured_output=MagicMock(return_value=structured),
            )
            preview_ok = ResumeParserService.parse_resume(
                db_session, resume.id, llm_client=fake_gemini
            )
            assert preview_ok["llm_model_used"] == "gemini-3.5-flash-lite"
