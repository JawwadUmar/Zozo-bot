import os

from app.config.settings import (
    PROJECT_ROOT as _PROJECT_ROOT,
    _parse_bool,
    get_settings,
    reload_settings,
)


def _env_bool(name: str, default: str = "false") -> bool:
    raw = os.getenv(name, default)
    return _parse_bool(raw, default=_parse_bool(default, default=False))


_settings = get_settings()

EMAIL = _settings.linkedin_email
PASSWORD = _settings.linkedin_password
JOBLINK = _settings.linkedin_job_link
ENABLE_LLM_JOB_EVALUATION = _settings.enable_llm_job_evaluation

PROJECT_ROOT = str(_PROJECT_ROOT)
DATA_DIRECTORY = str(_settings.data_directory)

# PATH WHERE SESSION DATA IS SAVED [DON'T COMMIT THIS PATH !!!]
USER_DATA_DIRECTORY = str(_settings.user_data_directory)

__all__ = [
    "EMAIL",
    "PASSWORD",
    "JOBLINK",
    "ENABLE_LLM_JOB_EVALUATION",
    "PROJECT_ROOT",
    "DATA_DIRECTORY",
    "USER_DATA_DIRECTORY",
    "_env_bool",
    "get_settings",
    "reload_settings",
]
