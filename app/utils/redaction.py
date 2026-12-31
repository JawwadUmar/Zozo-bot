import logging
import re
from collections.abc import Iterable
from urllib.parse import urlparse

from app.config.settings import get_settings

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)
_KV_SECRET_RE = re.compile(
    r"((?:password|passwd|api[_-]?key|secret|token)\s*[=:]\s*['\"]?)([^\s'\",;&]+)",
    re.IGNORECASE,
)


def collect_known_secrets(extra_secrets: Iterable[str] = ()) -> list[str]:
    """Gather non-empty secret strings to scrub from logs."""
    settings = get_settings()
    candidates: list[str] = [
        settings.linkedin_password,
        settings.groq_api_key,
        settings.gemini_api_key,
    ]
    try:
        parsed_db = urlparse(settings.database_url)
        if parsed_db.password:
            candidates.append(parsed_db.password)
    except Exception:
        pass
    candidates.extend(extra_secrets)
    # Longest first to avoid partial replacement leaving fragments.
    unique = {s for s in candidates if isinstance(s, str) and len(s) >= 4}
    return sorted(unique, key=len, reverse=True)


def redact_text(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Mask known secrets, Bearer tokens, and inline secret key-value pairs."""
    if not text:
        return text
    masked = text
    for secret in collect_known_secrets(extra_secrets):
        if secret in masked:
            masked = masked.replace(secret, "***REDACTED***")
    masked = _BEARER_RE.sub(r"\1***REDACTED***", masked)
    masked = _KV_SECRET_RE.sub(r"\1***REDACTED***", masked)
    return masked


class SecretRedactingFilter(logging.Filter):
    """Logging filter that scrubs secrets from log messages and args."""

    def __init__(self, extra_secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._extra_secrets = tuple(extra_secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            redacted = redact_text(rendered, self._extra_secrets)
            if redacted != rendered:
                record.msg = redacted
                record.args = ()
            elif isinstance(record.msg, str):
                record.msg = redact_text(record.msg, self._extra_secrets)
        except Exception:
            pass
        return True
