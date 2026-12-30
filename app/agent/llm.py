import logging

from langchain_groq import ChatGroq

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


def get_llm(
    *,
    api_key: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> ChatGroq | None:
    """Build a ChatGroq client dynamically from current settings or explicit overrides."""
    settings = get_settings()
    resolved_key = (settings.groq_api_key if api_key is None else api_key).strip()
    if not resolved_key:
        logger.warning("GROQ_API_KEY is not configured; LLM client unavailable.")
        return None

    resolved_model = (settings.groq_model if model is None else model).strip() or "openai/gpt-oss-120b"
    resolved_temp = settings.groq_temperature if temperature is None else temperature

    try:
        return ChatGroq(
            api_key=resolved_key,
            model=resolved_model,
            temperature=resolved_temp,
        )
    except Exception as exc:
        logger.warning("Failed to initialize ChatGroq (%s): %s", resolved_model, exc)
        return None


def init_llm() -> ChatGroq | None:
    """Backwards-compatible wrapper around ``get_llm()``."""
    return get_llm()


# Backwards-compatible module attribute; returns None cleanly when GROQ_API_KEY is unset.
llm: ChatGroq | None = init_llm()
