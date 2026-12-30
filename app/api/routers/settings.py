from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.llm import get_llm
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


@router.post("/test-llm", response_model=ConnectionTestResponse)
def test_llm_connection() -> ConnectionTestResponse:
    client = get_llm()
    if client is None:
        return ConnectionTestResponse(
            ok=False, detail="GROQ_API_KEY is not configured."
        )
    try:
        reply = client.invoke("Reply with OK.")
        content = getattr(reply, "content", str(reply))
        return ConnectionTestResponse(
            ok=True, detail=f"Groq responded: {str(content).strip()[:120]}"
        )
    except Exception as exc:
        return ConnectionTestResponse(ok=False, detail=f"Groq connection failed: {exc}")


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
