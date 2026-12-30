from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.db.base import utc_now
from app.db.session import get_db
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> dict:
    goal = get_settings().daily_application_goal
    return AnalyticsService.get_summary(db, days=days, daily_goal=goal)


@router.get("/daily-trends")
def get_daily_trends(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[dict]:
    resolved_to = date_to or utc_now().date()
    resolved_from = date_from or (resolved_to - timedelta(days=days - 1))
    try:
        return AnalyticsService.get_daily_trends(
            db, date_from=resolved_from, date_to=resolved_to
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/breakdowns")
def get_dashboard_breakdowns(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> dict:
    return AnalyticsService.get_breakdowns(db, days=days)
