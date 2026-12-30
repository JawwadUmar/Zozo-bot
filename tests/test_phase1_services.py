import logging
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.enums import ApplicationSource, ApplicationStatus, FilterMatchMode, FilterRuleType
from app.db.models import AppSetting, FilterRule, JobApplication
from app.db.seed import seed_database
from app.services.analytics_service import AnalyticsService
from app.services.application_service import ApplicationService
from app.services.env_sync_service import EnvSyncService
from app.services.filter_service import FilterService
from app.services.settings_service import SettingsService
from app.utils.redaction import SecretRedactingFilter, redact_text


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


def test_seed_database_is_idempotent(db_session: Session):
    first = seed_database(db_session)
    assert first["filter_rules_added"] == 0
    assert first["settings_added"] > 0
    assert first["profiles_added"] == 1

    second = seed_database(db_session)
    assert second == {"filter_rules_added": 0, "settings_added": 0, "profiles_added": 0}

    # Secrets must never be stored in app_settings.value
    secret_rows = db_session.scalars(
        select(AppSetting).where(AppSetting.is_secret.is_(True))
    ).all()
    assert secret_rows
    assert all(row.value is None for row in secret_rows)


def test_filter_service_rules_and_evaluation(db_session: Session):
    FilterService.create_rule(
        db_session,
        rule_type=FilterRuleType.EXCLUDED_COMPANY.value,
        pattern="Acme Staffing",
        match_mode=FilterMatchMode.CONTAINS.value,
    )
    FilterService.create_rule(
        db_session,
        rule_type=FilterRuleType.EXCLUDED_TITLE_KEYWORD.value,
        pattern=r"\bIntern\b",
        match_mode=FilterMatchMode.REGEX.value,
    )
    FilterService.create_rule(
        db_session,
        rule_type=FilterRuleType.REQUIRED_KEYWORD.value,
        pattern="Python",
        match_mode=FilterMatchMode.CONTAINS.value,
    )
    FilterService.create_rule(
        db_session,
        rule_type=FilterRuleType.PREFERRED_KEYWORD.value,
        pattern="FastAPI",
        match_mode=FilterMatchMode.CONTAINS.value,
    )

    with pytest.raises(ValueError, match="Invalid regular expression"):
        FilterService.create_rule(
            db_session,
            rule_type=FilterRuleType.EXCLUDED_TITLE_KEYWORD.value,
            pattern="[unclosed",
            match_mode=FilterMatchMode.REGEX.value,
        )

    res_company = FilterService.evaluate_job(
        db_session,
        title="Backend Engineer",
        company_name="Acme Staffing LLC",
        description="Python FastAPI",
    )
    assert not res_company.allowed
    assert res_company.skip_reason == "excluded_company"

    res_title = FilterService.evaluate_job(
        db_session,
        title="Software Intern",
        company_name="Good Corp",
        description="Python FastAPI",
    )
    assert not res_title.allowed
    assert res_title.skip_reason == "excluded_title"

    res_missing_req = FilterService.evaluate_job(
        db_session,
        title="Backend Engineer",
        company_name="Good Corp",
        description="Java Spring Boot",
    )
    assert not res_missing_req.allowed
    assert res_missing_req.skip_reason == "missing_required_keyword"

    res_ok = FilterService.evaluate_job(
        db_session,
        title="Senior Backend Engineer",
        company_name="Good Corp",
        description="Build APIs with Python and FastAPI.",
    )
    assert res_ok.allowed
    assert res_ok.preferred_matches == ["FastAPI"]


def test_env_sync_preserves_comments_masks_secrets_and_rejects_injection():
    with tempfile.TemporaryDirectory() as tmp:
        env_path = Path(tmp) / ".env"
        env_path.write_text(
            '# Keep this comment\n'
            'UNMANAGED_KEY="custom_val"\n'
            'LINKEDIN_PASSWORD="super_secret_password"\n'
            'GROQ_MODEL="old-model"\n',
            encoding="utf-8",
        )
        svc = EnvSyncService(env_path)

        preview = svc.preview_masked_diff(
            {"LINKEDIN_PASSWORD": "new_secret_value_1234", "GROQ_MODEL": "llama-3.3-70b"},
            secret_keys={"LINKEDIN_PASSWORD"},
        )
        assert preview["has_changes"] is True
        assert "super_secret_password" not in preview["unified_diff"]
        assert "new_secret_value_1234" not in preview["unified_diff"]
        assert "••••••••1234" in preview["unified_diff"]

        with pytest.raises(ValueError, match="newline"):
            svc.write_updates({"GROQ_MODEL": "bad\nINJECTED=1"})

        svc.write_updates(
            {"LINKEDIN_PASSWORD": "new_secret_value_1234", "GROQ_MODEL": "llama-3.3-70b"},
            secret_keys={"LINKEDIN_PASSWORD"},
        )
        backup = Path(tmp) / ".env.bak"
        assert backup.exists()
        text = env_path.read_text(encoding="utf-8")
        assert "# Keep this comment" in text
        assert 'UNMANAGED_KEY="custom_val"' in text
        assert 'GROQ_MODEL="llama-3.3-70b"' in text
        assert 'LINKEDIN_PASSWORD="new_secret_value_1234"' in text


def test_settings_service_never_wipes_secret_on_masked_or_blank(db_session: Session):
    seed_database(db_session)
    with tempfile.TemporaryDirectory() as tmp:
        env_path = Path(tmp) / ".env"
        env_path.write_text('GROQ_API_KEY="gsk_initial_9999"\n', encoding="utf-8")
        svc = SettingsService(EnvSyncService(env_path))

        # Blank or masked placeholder should keep existing secret
        svc.update_settings(
            db_session,
            {"groq_api_key": "••••••••9999", "groq_model": "new-model"},
            sync_env=True,
        )
        assert 'GROQ_API_KEY="gsk_initial_9999"' in env_path.read_text(encoding="utf-8")

        # DB row for secret remains NULL
        row = db_session.scalar(select(AppSetting).where(AppSetting.key == "groq_api_key"))
        assert row is not None and row.value is None

        # Explicit new secret updates .env
        svc.update_settings(db_session, {"groq_api_key": "gsk_updated_1111"}, sync_env=True)
        assert 'GROQ_API_KEY="gsk_updated_1111"' in env_path.read_text(encoding="utf-8")


def test_secret_redacting_filter():
    raw = "Authorization: Bearer tok_abc12345 password=my_pass_99"
    redacted = redact_text(raw, extra_secrets=["my_secret_xyz"])
    assert "tok_abc12345" not in redacted
    assert "my_pass_99" not in redacted
    assert "***REDACTED***" in redacted

    filt = SecretRedactingFilter(extra_secrets=["my_secret_xyz"])
    rec = logging.LogRecord("app", logging.INFO, __file__, 1, "Key is %s", ("my_secret_xyz",), None)
    assert filt.filter(rec)
    assert "my_secret_xyz" not in rec.getMessage()


def test_application_crud_and_analytics_gap_filling(db_session: Session):
    today = date(2026, 12, 30)
    yesterday = today - timedelta(days=1)

    app1 = ApplicationService.create_manual_application(
        db_session,
        {
            "job_title": "Backend Engineer",
            "company_name": "Acme Corp",
            "status": ApplicationStatus.SUBMITTED.value,
            "applied_at": datetime(2026, 12, 30, 10, 0, 0),
        },
    )
    ApplicationService.update_application(
        db_session,
        app1.id,
        {"status": ApplicationStatus.INTERVIEW.value, "status_note": "Phone screen scheduled"},
    )

    detail = ApplicationService.get_application(db_session, app1.id)
    assert detail is not None
    assert len(detail.status_history) == 2

    # Add a skipped bot application yesterday
    db_session.add(
        JobApplication(
            job_title="Wordpress Dev",
            company_name_raw="Old Co",
            source=ApplicationSource.BOT.value,
            status=ApplicationStatus.SKIPPED.value,
            skip_reason="excluded_title",
            discovered_at=datetime(2026, 12, 29, 9, 0, 0),
        )
    )
    db_session.commit()

    summary = AnalyticsService.get_summary(db_session, days=7, daily_goal=10, today=today)
    assert summary["total_submitted"] == 1
    assert summary["applied_today"] == 1
    assert summary["interviews_total"] == 1
    assert summary["skipped_total"] == 1

    trends = AnalyticsService.get_daily_trends(
        db_session,
        date_from=yesterday - timedelta(days=1),
        date_to=today,
    )
    assert len(trends) == 3
    assert trends[0]["discovered"] == 0
    assert trends[1]["skipped"] == 1
    assert trends[2]["manual"] == 1
