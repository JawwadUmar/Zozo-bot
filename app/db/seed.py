from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.excluded_job import (
    DEFAULT_EXCLUDED_COMPANY_KEYWORDS,
    DEFAULT_EXCLUDED_JOB_TITLE_KEYWORDS,
)
from app.config.settings import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    get_settings,
)
from app.db.enums import FilterMatchMode, FilterRuleType
from app.db.models import AppSetting, CandidateProfile, FilterRule
from app.db.session import get_session_factory


@dataclass(frozen=True)
class SettingDefinition:
    key: str
    env_var_name: str
    value_type: str
    category: str
    is_secret: bool
    sync_to_env: bool
    requires_restart: bool
    default: str
    description: str


SETTING_DEFINITIONS: tuple[SettingDefinition, ...] = (
    SettingDefinition(
        key="linkedin_email",
        env_var_name="LINKEDIN_EMAIL",
        value_type="string",
        category="linkedin",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="LinkedIn login email or phone number.",
    ),
    SettingDefinition(
        key="linkedin_password",
        env_var_name="LINKEDIN_PASSWORD",
        value_type="secret",
        category="linkedin",
        is_secret=True,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="LinkedIn login password (stored exclusively in .env).",
    ),
    SettingDefinition(
        key="linkedin_job_link",
        env_var_name="LINKEDIN_JOB_LINK",
        value_type="url",
        category="linkedin",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="Default LinkedIn job search or single job URL.",
    ),
    SettingDefinition(
        key="phone_number",
        env_var_name="PHONE_NUMBER",
        value_type="string",
        category="linkedin",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="Fallback contact phone number for application forms.",
    ),
    SettingDefinition(
        key="llm_provider",
        env_var_name="LLM_PROVIDER",
        value_type="string",
        category="llm",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="groq",
        description="Active LLM provider: 'groq' or 'gemini'.",
    ),
    SettingDefinition(
        key="groq_api_key",
        env_var_name="GROQ_API_KEY",
        value_type="secret",
        category="llm",
        is_secret=True,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="Groq API key for job evaluation, form answers, and resume parsing (stored exclusively in .env).",
    ),
    SettingDefinition(
        key="groq_model",
        env_var_name="GROQ_MODEL",
        value_type="string",
        category="llm",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default=DEFAULT_GROQ_MODEL,
        description="Groq model identifier (used when LLM_PROVIDER is 'groq').",
    ),
    SettingDefinition(
        key="gemini_api_key",
        env_var_name="GEMINI_API_KEY",
        value_type="secret",
        category="llm",
        is_secret=True,
        sync_to_env=True,
        requires_restart=False,
        default="",
        description="Google Gemini API key for job evaluation, form answers, and resume parsing (stored exclusively in .env).",
    ),
    SettingDefinition(
        key="gemini_model",
        env_var_name="GEMINI_MODEL",
        value_type="string",
        category="llm",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default=DEFAULT_GEMINI_MODEL,
        description="Gemini model identifier (used when LLM_PROVIDER is 'gemini').",
    ),
    SettingDefinition(
        key="groq_temperature",
        env_var_name="GROQ_TEMPERATURE",
        value_type="float",
        category="llm",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="0.3",
        description="LLM sampling temperature (0.0 to 1.0) for the active provider.",
    ),
    SettingDefinition(
        key="enable_llm_job_evaluation",
        env_var_name="ENABLE_LLM_JOB_EVALUATION",
        value_type="bool",
        category="llm",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="true",
        description="Use the active LLM provider to evaluate job suitability before opening Easy Apply.",
    ),
    SettingDefinition(
        key="human_delay_min_sec",
        env_var_name="HUMAN_DELAY_MIN_SEC",
        value_type="float",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="2.0",
        description="Minimum randomized delay between browser actions (seconds).",
    ),
    SettingDefinition(
        key="human_delay_max_sec",
        env_var_name="HUMAN_DELAY_MAX_SEC",
        value_type="float",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="5.0",
        description="Maximum randomized delay between browser actions (seconds).",
    ),
    SettingDefinition(
        key="max_applications_per_run",
        env_var_name="MAX_APPLICATIONS_PER_RUN",
        value_type="int",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="25",
        description="Safety cap on submitted applications per bot run.",
    ),
    SettingDefinition(
        key="dry_run_default",
        env_var_name="DRY_RUN_DEFAULT",
        value_type="bool",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="false",
        description="Default new runs to Dry-Run mode (evaluates and fills without clicking Submit).",
    ),
    SettingDefinition(
        key="daily_application_goal",
        env_var_name="DAILY_APPLICATION_GOAL",
        value_type="int",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="15",
        description="Daily submitted applications target shown on the Dashboard.",
    ),
    SettingDefinition(
        key="auto_connect_hiring_team",
        env_var_name="AUTO_CONNECT_HIRING_TEAM",
        value_type="bool",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="false",
        description="Config-only (not yet automated in app/agent): auto-connect with hiring team after apply.",
    ),
    SettingDefinition(
        key="connection_note_template",
        env_var_name="CONNECTION_NOTE_TEMPLATE",
        value_type="template",
        category="automation",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default=(
            "Hi {name}, I applied for the {job_title} role at {company}. "
            "I would be glad to connect and follow updates from your hiring team."
        ),
        description="Config-only (not yet automated in app/agent): template for hiring-team connection notes.",
    ),
    SettingDefinition(
        key="log_level",
        env_var_name="LOG_LEVEL",
        value_type="string",
        category="logging",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="INFO",
        description="Application log verbosity (DEBUG, INFO, WARNING, ERROR).",
    ),
    SettingDefinition(
        key="log_retention_days",
        env_var_name="LOG_RETENTION_DAYS",
        value_type="int",
        category="logging",
        is_secret=False,
        sync_to_env=True,
        requires_restart=False,
        default="30",
        description="Number of days to retain historical logs before pruning.",
    ),
    SettingDefinition(
        key="api_host",
        env_var_name="API_HOST",
        value_type="string",
        category="database",
        is_secret=False,
        sync_to_env=True,
        requires_restart=True,
        default="127.0.0.1",
        description="Local FastAPI bind host (restart required).",
    ),
    SettingDefinition(
        key="api_port",
        env_var_name="API_PORT",
        value_type="int",
        category="database",
        is_secret=False,
        sync_to_env=True,
        requires_restart=True,
        default="8000",
        description="Local FastAPI port (restart required).",
    ),
)


def _format_setting_value(raw: Any) -> str:
    if isinstance(raw, bool):
        return "true" if raw else "false"
    return str(raw) if raw is not None else ""


def seed_database(session: Session) -> dict[str, int]:
    """Idempotently seed filter rules, app settings metadata, and default profile."""
    settings = get_settings()
    stats = {"filter_rules_added": 0, "settings_added": 0, "profiles_added": 0}

    # 1. Seed filter rules from excluded_job.py defaults
    existing_rules = {
        (row.rule_type, row.pattern.lower())
        for row in session.scalars(select(FilterRule)).all()
    }
    seed_pairs: list[tuple[str, str]] = [
        *((FilterRuleType.EXCLUDED_COMPANY.value, c) for c in DEFAULT_EXCLUDED_COMPANY_KEYWORDS),
        *((FilterRuleType.EXCLUDED_TITLE_KEYWORD.value, t) for t in DEFAULT_EXCLUDED_JOB_TITLE_KEYWORDS),
    ]
    for rule_type, pattern in seed_pairs:
        key = (rule_type, pattern.lower())
        if key not in existing_rules:
            session.add(
                FilterRule(
                    rule_type=rule_type,
                    pattern=pattern,
                    match_mode=FilterMatchMode.CONTAINS.value,
                    is_active=True,
                    notes="Seeded from default exclusion list",
                )
            )
            existing_rules.add(key)
            stats["filter_rules_added"] += 1

    # 2. Seed app_settings metadata & initial non-secret values from .env
    existing_settings = {
        row.key: row for row in session.scalars(select(AppSetting)).all()
    }
    for defn in SETTING_DEFINITIONS:
        if defn.key in existing_settings:
            # Ensure metadata fields stay current without clobbering user value
            row = existing_settings[defn.key]
            row.is_secret = defn.is_secret
            row.sync_to_env = defn.sync_to_env
            row.env_var_name = defn.env_var_name
            row.description = defn.description
            row.requires_restart = defn.requires_restart
            if defn.is_secret:
                row.value = None
            continue

        initial_val: str | None = None
        if not defn.is_secret:
            env_val = getattr(settings, defn.key, None)
            formatted = _format_setting_value(env_val)
            initial_val = formatted if formatted != "" else defn.default

        session.add(
            AppSetting(
                key=defn.key,
                value=initial_val,
                value_type=defn.value_type,
                category=defn.category,
                is_secret=defn.is_secret,
                sync_to_env=defn.sync_to_env,
                env_var_name=defn.env_var_name,
                description=defn.description,
                requires_restart=defn.requires_restart,
            )
        )
        stats["settings_added"] += 1

    # 3. Ensure at least one active CandidateProfile exists
    active_profile = session.scalar(
        select(CandidateProfile).where(CandidateProfile.is_active.is_(True))
    )
    if active_profile is None:
        session.add(
            CandidateProfile(
                label="Default Profile",
                is_active=True,
                email=settings.linkedin_email or "",
                phone=settings.phone_number or "",
                summary="",
                field_sources_json={},
            )
        )
        stats["profiles_added"] += 1

    session.commit()
    return stats


def main() -> None:
    factory = get_session_factory()
    with factory() as session:
        stats = seed_database(session)
        print(f"Database seed complete: {stats}")


if __name__ == "__main__":
    main()
