from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.llm import get_llm
from app.config.settings import SUPPORTED_LLM_PROVIDERS, get_settings
from app.db.session import get_db
from app.schemas.common import MessageResponse
from app.schemas.settings import (
    ConnectionTestResponse,
    EnvSyncApplyResponse,
    EnvSyncPreviewResponse,
    SettingItemOut,
    SettingsUpdateRequest,
    SettingsUpdateResponse,
)
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=list[SettingItemOut])
def list_settings(db: Session = Depends(get_db)) -> list[SettingItemOut]:
    items = SettingsService().list_settings(db)
    return [SettingItemOut(**item) for item in items]


@router.put("", response_model=SettingsUpdateResponse)
def update_settings(
    body: SettingsUpdateRequest,
    db: Session = Depends(get_db),
) -> SettingsUpdateResponse:
    try:
        res = SettingsService().update_settings(
            db, body.updates, sync_env=body.sync_env
        )
        return SettingsUpdateResponse(**res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sync-env/preview", response_model=EnvSyncPreviewResponse)
def preview_env_sync(db: Session = Depends(get_db)) -> EnvSyncPreviewResponse:
    res = SettingsService().preview_env_sync(db)
    return EnvSyncPreviewResponse(**res)


@router.post("/sync-env/apply", response_model=EnvSyncApplyResponse)
def apply_env_sync(db: Session = Depends(get_db)) -> EnvSyncApplyResponse:
    try:
        res = SettingsService().apply_env_sync(db)
        return EnvSyncApplyResponse(**res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/import-env", response_model=MessageResponse)
def import_from_env(db: Session = Depends(get_db)) -> MessageResponse:
    count = SettingsService().import_from_env(db)
    return MessageResponse(ok=True, message=f"Imported {count} settings from .env.")


def _extract_reply_text(reply: object) -> str:
    content = getattr(reply, "content", reply)
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("text"):
                parts.append(str(block["text"]))
        if parts:
            return " ".join(parts).strip()
    return str(content).strip()


@router.post("/test-llm", response_model=ConnectionTestResponse)
def test_llm_connection() -> ConnectionTestResponse:
    settings = get_settings()
    provider = settings.active_llm_provider
    if provider not in SUPPORTED_LLM_PROVIDERS:
        return ConnectionTestResponse(
            ok=False,
            detail=(
                f"Unsupported LLM_PROVIDER: {provider!r}. "
                f"Expected one of: {', '.join(SUPPORTED_LLM_PROVIDERS)}."
            ),
        )
    provider_label = "Gemini" if provider == "gemini" else "Groq"
    key_name = "GEMINI_API_KEY" if provider == "gemini" else "GROQ_API_KEY"
    client = get_llm()
    if client is None:
        if not settings.active_llm_api_key.strip():
            return ConnectionTestResponse(
                ok=False,
                detail=f"{key_name} is not configured for provider '{provider}'.",
            )
        return ConnectionTestResponse(
            ok=False,
            detail=f"Failed to initialize {provider_label} client ({settings.active_llm_model}).",
        )
    try:
        reply = client.invoke("Reply with OK.")
        text = _extract_reply_text(reply)
        return ConnectionTestResponse(
            ok=True,
            detail=f"{provider_label} ({settings.active_llm_model}) responded: {text[:120]}",
        )
    except Exception as exc:
        return ConnectionTestResponse(
            ok=False,
            detail=f"{provider_label} connection failed: {exc}",
        )


@router.post("/test-db", response_model=ConnectionTestResponse)
def test_db_connection(db: Session = Depends(get_db)) -> ConnectionTestResponse:
    try:
        dialect = db.bind.dialect.name if db.bind is not None else "unknown"
        if dialect == "sqlite":
            ver = db.execute(text("SELECT sqlite_version()")).scalar()
        else:
            ver = db.execute(text("SELECT VERSION()")).scalar()
        return ConnectionTestResponse(
            ok=True, detail=f"Connected to {dialect} (version {ver})."
        )
    except Exception as exc:
        return ConnectionTestResponse(ok=False, detail=f"Database error: {exc}")
