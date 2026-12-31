from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = PROJECT_ROOT / ".env"

_TRUE_VALUES = {"1", "true", "yes", "y", "on"}
_FALSE_VALUES = {"0", "false", "no", "n", "off"}

SUPPORTED_LLM_PROVIDERS = ("groq", "gemini")
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text == "":
        return default
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    raise ValueError(f"Invalid boolean setting value: {value!r}")


class AppSettings(BaseSettings):
    """Lazy, non-crashing application settings loaded from `.env` and environment."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # LinkedIn account & search
    linkedin_email: str = Field(default="", alias="LINKEDIN_EMAIL")
    linkedin_password: str = Field(default="", alias="LINKEDIN_PASSWORD")
    linkedin_job_link: str = Field(default="", alias="LINKEDIN_JOB_LINK")
    phone_number: str = Field(default="", alias="PHONE_NUMBER")

    # LLM Provider (groq | gemini)
    llm_provider: str = Field(default="groq", alias="LLM_PROVIDER")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_model: str = Field(default=DEFAULT_GROQ_MODEL, alias="GROQ_MODEL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default=DEFAULT_GEMINI_MODEL, alias="GEMINI_MODEL")
    groq_temperature: float = Field(default=0.3, alias="GROQ_TEMPERATURE")
    enable_llm_job_evaluation: bool = Field(default=True, alias="ENABLE_LLM_JOB_EVALUATION")

    # Automation behavior
    human_delay_min_sec: float = Field(default=2.0, alias="HUMAN_DELAY_MIN_SEC")
    human_delay_max_sec: float = Field(default=5.0, alias="HUMAN_DELAY_MAX_SEC")
    max_applications_per_run: int = Field(default=25, alias="MAX_APPLICATIONS_PER_RUN")
    dry_run_default: bool = Field(default=False, alias="DRY_RUN_DEFAULT")
    daily_application_goal: int = Field(default=15, alias="DAILY_APPLICATION_GOAL")

    # Legacy / config-only hiring team outreach fields
    auto_connect_hiring_team: bool = Field(default=False, alias="AUTO_CONNECT_HIRING_TEAM")
    connection_note_template: str = Field(
        default=(
            "Hi {name}, I applied for the {job_title} role at {company}. "
            "I would be glad to connect and follow updates from your hiring team."
        ),
        alias="CONNECTION_NOTE_TEMPLATE",
    )

    # Database & local server (defaults to local SQLite file; override DATABASE_URL for MySQL)
    database_url: str = Field(
        default=f"sqlite:///{(PROJECT_ROOT / 'data' / 'zozo_bot.db').as_posix()}",
        alias="DATABASE_URL",
    )
    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    # Logging & storage
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_retention_days: int = Field(default=30, alias="LOG_RETENTION_DAYS")
    data_dir: str = Field(default="", alias="DATA_DIR")

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _validate_llm_provider(cls, value: Any) -> str:
        if value is None:
            return "groq"
        text = str(value).strip().lower()
        return text or "groq"

    @field_validator("enable_llm_job_evaluation", mode="before")
    @classmethod
    def _validate_enable_llm(cls, value: Any) -> bool:
        return _parse_bool(value, default=True)

    @field_validator("dry_run_default", "auto_connect_hiring_team", mode="before")
    @classmethod
    def _validate_false_default_bools(cls, value: Any) -> bool:
        return _parse_bool(value, default=False)

    @field_validator("groq_temperature", "human_delay_min_sec", "human_delay_max_sec", mode="before")
    @classmethod
    def _validate_empty_float(cls, value: Any, info: Any) -> Any:
        if value == "" or value is None:
            defaults = {
                "groq_temperature": 0.3,
                "human_delay_min_sec": 2.0,
                "human_delay_max_sec": 5.0,
            }
            return defaults[info.field_name]
        return value

    @field_validator(
        "max_applications_per_run",
        "daily_application_goal",
        "api_port",
        "log_retention_days",
        mode="before",
    )
    @classmethod
    def _validate_empty_int(cls, value: Any, info: Any) -> Any:
        if value == "" or value is None:
            defaults = {
                "max_applications_per_run": 25,
                "daily_application_goal": 15,
                "api_port": 8000,
                "log_retention_days": 30,
            }
            return defaults[info.field_name]
        return value

    @property
    def data_directory(self) -> Path:
        if self.data_dir.strip():
            return Path(self.data_dir).expanduser().resolve()
        return PROJECT_ROOT / "data"

    @property
    def user_data_directory(self) -> Path:
        return self.data_directory / "session"

    @property
    def resumes_directory(self) -> Path:
        return self.data_directory / "resumes"

    @property
    def logs_directory(self) -> Path:
        return self.data_directory / "logs"

    @property
    def has_linkedin_credentials(self) -> bool:
        return bool(self.linkedin_email.strip() and self.linkedin_password.strip())

    @property
    def active_llm_provider(self) -> str:
        return self.llm_provider.strip().lower() or "groq"

    @property
    def has_groq_api_key(self) -> bool:
        return bool(self.groq_api_key.strip())

    @property
    def has_gemini_api_key(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def active_llm_api_key(self) -> str:
        provider = self.active_llm_provider
        if provider == "gemini":
            return self.gemini_api_key
        if provider == "groq":
            return self.groq_api_key
        return ""

    @property
    def active_llm_model(self) -> str:
        provider = self.active_llm_provider
        if provider == "gemini":
            return self.gemini_model.strip() or DEFAULT_GEMINI_MODEL
        if provider == "groq":
            return self.groq_model.strip() or DEFAULT_GROQ_MODEL
        return ""

    @property
    def has_llm_api_key(self) -> bool:
        return bool(self.active_llm_api_key.strip())

    def missing_required_credentials(self) -> list[str]:
        missing: list[str] = []
        if not self.linkedin_email.strip():
            missing.append("LINKEDIN_EMAIL")
        if not self.linkedin_password.strip():
            missing.append("LINKEDIN_PASSWORD")
        if self.enable_llm_job_evaluation:
            provider = self.active_llm_provider
            if provider == "groq":
                if not self.groq_api_key.strip():
                    missing.append("GROQ_API_KEY")
            elif provider == "gemini":
                if not self.gemini_api_key.strip():
                    missing.append("GEMINI_API_KEY")
            else:
                missing.append(f"LLM_PROVIDER (unsupported: {provider})")
        return missing


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached settings loaded lazily without crashing on missing credentials."""
    return AppSettings()


def reload_settings() -> AppSettings:
    """Clear cache and reload settings from `.env` and process environment."""
    get_settings.cache_clear()
    return get_settings()
