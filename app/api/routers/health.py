from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.db.models import BotRun, CandidateProfile, Resume
from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_connected = False
    db_error: str | None = None
    has_profile = False
    has_active_resume = False
    active_run_id: int | None = None
    active_run_status: str | None = None

    try:
        db.execute(text("SELECT 1"))
        db_connected = True
        has_profile = (
            db.scalar(
                select(CandidateProfile.id).where(CandidateProfile.is_active.is_(True))
            )
            is not None
        )
        has_active_resume = (
            db.scalar(select(Resume.id).where(Resume.is_active.is_(True))) is not None
        )
        active_run = db.scalar(
            select(BotRun)
            .where(BotRun.status.in_(["queued", "running", "paused_hitl", "stopping"]))
            .order_by(BotRun.id.desc())
        )
        if active_run:
            active_run_id = active_run.id
            active_run_status = active_run.status
    except Exception as exc:
        db_error = str(exc)

    return {
        "status": "ok" if db_connected else "degraded",
        "db_connected": db_connected,
        "db_error": db_error,
        "has_linkedin_credentials": settings.has_linkedin_credentials,
        "llm_provider": settings.active_llm_provider,
        "has_groq_api_key": settings.has_groq_api_key,
        "has_gemini_api_key": settings.has_gemini_api_key,
        "has_llm_api_key": settings.has_llm_api_key,
        "missing_credentials": settings.missing_required_credentials(),
        "has_profile": has_profile,
        "has_active_resume": has_active_resume,
        "active_run_id": active_run_id,
        "active_run_status": active_run_status,
    }
