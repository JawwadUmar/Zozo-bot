import logging

from langchain_core.language_models.chat_models import BaseChatModel

from app.config.settings import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    SUPPORTED_LLM_PROVIDERS,
    get_settings,
)

logger = logging.getLogger(__name__)


def get_llm(
    *,
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
) -> BaseChatModel | None:
    """Build a chat model client dynamically for the configured LLM provider."""
    settings = get_settings()
    resolved_provider = (
        settings.active_llm_provider if provider is None else provider
    ).strip().lower() or "groq"
    resolved_temp = settings.groq_temperature if temperature is None else temperature

    if resolved_provider == "groq":
        resolved_key = (settings.groq_api_key if api_key is None else api_key).strip()
        if not resolved_key:
            logger.warning("GROQ_API_KEY is not configured; LLM client unavailable.")
            return None
        resolved_model = (
            settings.groq_model if model is None else model
        ).strip() or DEFAULT_GROQ_MODEL
        try:
            from langchain_groq import ChatGroq

            return ChatGroq(
                api_key=resolved_key,
                model=resolved_model,
                temperature=resolved_temp,
            )
        except Exception as exc:
            logger.warning("Failed to initialize ChatGroq (%s): %s", resolved_model, exc)
            return None

    if resolved_provider == "gemini":
        resolved_key = (settings.gemini_api_key if api_key is None else api_key).strip()
        if not resolved_key:
            logger.warning("GEMINI_API_KEY is not configured; LLM client unavailable.")
            return None
        resolved_model = (
            settings.gemini_model if model is None else model
        ).strip() or DEFAULT_GEMINI_MODEL
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                api_key=resolved_key,
                model=resolved_model,
                temperature=resolved_temp,
            )
        except Exception as exc:
            logger.warning(
                "Failed to initialize ChatGoogleGenerativeAI (%s): %s",
                resolved_model,
                exc,
            )
            return None

    logger.warning(
        "Unsupported LLM_PROVIDER %r; expected one of %s.",
        resolved_provider,
        ", ".join(SUPPORTED_LLM_PROVIDERS),
    )
    return None


def init_llm() -> BaseChatModel | None:
    """Backwards-compatible wrapper around ``get_llm()``."""
    return get_llm()


# Backwards-compatible module attribute; returns None cleanly when active provider key is unset.
llm: BaseChatModel | None = init_llm()
