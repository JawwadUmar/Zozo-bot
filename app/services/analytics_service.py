from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.db.enums import ApplicationSource, ApplicationStatus
from app.db.models import BotRun, JobApplication

_SUBMITTED_FUNNEL_STATUSES = {
    ApplicationStatus.SUBMITTED.value,
    ApplicationStatus.INTERVIEW.value,
    ApplicationStatus.OFFER.value,
    ApplicationStatus.REJECTED.value,
    ApplicationStatus.WITHDRAWN.value,
}


class AnalyticsService:
    """Computes dashboard KPIs, gap-filled daily trends, and breakdowns."""

    @staticmethod
    def get_summary(
        session: Session,
        *,
        days: int = 30,
        daily_goal: int = 15,
        today: date | None = None,
    ) -> dict[str, Any]:
        today_date = today or utc_now().date()
        window_start = today_date - timedelta(days=max(days - 1, 0))
        seven_days_ago = today_date - timedelta(days=6)

        all_rows = session.execute(
            select(
                JobApplication.status,
                JobApplication.source,
                JobApplication.applied_date,
                func.date(JobApplication.discovered_at).label("discovered_date"),
            )
        ).all()

        total_discovered = len(all_rows)
        total_submitted = 0
        applied_today = 0
        applied_last_7d = 0
        skipped_total = 0
        failed_total = 0
        interviews_total = 0
        offers_total = 0
        window_submitted = 0
        window_skipped = 0

        for status, _source, applied_date, discovered_date in all_rows:
            eff_date = applied_date or (
                date.fromisoformat(str(discovered_date)) if discovered_date else None
            )
            if status in _SUBMITTED_FUNNEL_STATUSES:
                total_submitted += 1
                if eff_date == today_date:
                    applied_today += 1
                if eff_date and eff_date >= seven_days_ago:
                    applied_last_7d += 1
                if eff_date and eff_date >= window_start:
                    window_submitted += 1
            elif status == ApplicationStatus.SKIPPED.value:
                skipped_total += 1
                if eff_date and eff_date >= window_start:
                    window_skipped += 1
            elif status == ApplicationStatus.FAILED.value:
                failed_total += 1

            if status == ApplicationStatus.INTERVIEW.value:
                interviews_total += 1
            elif status == ApplicationStatus.OFFER.value:
                offers_total += 1

        evaluated_denom = total_submitted + skipped_total
        acceptance_rate = round((total_submitted / evaluated_denom) * 100, 1) if evaluated_denom else 0.0
        response_rate = (
            round(((interviews_total + offers_total) / total_submitted) * 100, 1)
            if total_submitted
            else 0.0
        )
        avg_daily_7d = round(applied_last_7d / 7.0, 2)
        goal_progress = min(round((applied_today / max(daily_goal, 1)) * 100, 1), 100.0)

        active_run = session.scalar(
            select(BotRun)
            .where(BotRun.status.in_(["queued", "running", "paused_hitl", "stopping"]))
            .order_by(BotRun.id.desc())
        )

        return {
            "total_discovered": total_discovered,
            "total_submitted": total_submitted,
            "applied_today": applied_today,
            "avg_daily_7d": avg_daily_7d,
            "skipped_total": skipped_total,
            "failed_total": failed_total,
            "interviews_total": interviews_total,
            "offers_total": offers_total,
            "acceptance_rate_pct": acceptance_rate,
            "response_rate_pct": response_rate,
            "daily_goal": daily_goal,
            "daily_goal_progress_pct": goal_progress,
            "window_days": days,
            "window_submitted": window_submitted,
            "window_skipped": window_skipped,
            "active_run_id": active_run.id if active_run else None,
            "active_run_status": active_run.status if active_run else None,
        }

    @staticmethod
    def get_daily_trends(
        session: Session,
        *,
        date_from: date,
        date_to: date,
    ) -> list[dict[str, Any]]:
        if date_to < date_from:
            raise ValueError("date_to must be on or after date_from.")

        rows = session.execute(
            select(
                JobApplication.status,
                JobApplication.source,
                JobApplication.applied_date,
                func.date(JobApplication.discovered_at).label("discovered_date"),
            )
        ).all()

        buckets: dict[date, dict[str, int]] = {}
        cursor = date_from
        while cursor <= date_to:
            buckets[cursor] = {
                "submitted": 0,
                "manual": 0,
                "skipped": 0,
                "failed": 0,
                "discovered": 0,
            }
            cursor += timedelta(days=1)

        for status, source, applied_date, discovered_date in rows:
            eff_date = applied_date or (
                date.fromisoformat(str(discovered_date)) if discovered_date else None
            )
            if eff_date is None or eff_date < date_from or eff_date > date_to:
                continue
            bucket = buckets[eff_date]
            bucket["discovered"] += 1
            if status in _SUBMITTED_FUNNEL_STATUSES:
                if source == ApplicationSource.MANUAL.value:
                    bucket["manual"] += 1
                else:
                    bucket["submitted"] += 1
            elif status == ApplicationStatus.SKIPPED.value:
                bucket["skipped"] += 1
            elif status == ApplicationStatus.FAILED.value:
                bucket["failed"] += 1

        return [
            {"date": d.isoformat(), **counts}
            for d, counts in sorted(buckets.items(), key=lambda kv: kv[0])
        ]

    @staticmethod
    def get_breakdowns(session: Session, *, days: int = 30) -> dict[str, Any]:
        cutoff = utc_now() - timedelta(days=days)

        status_rows = session.execute(
            select(JobApplication.status, func.count(JobApplication.id))
            .where(JobApplication.discovered_at >= cutoff)
            .group_by(JobApplication.status)
        ).all()

        skip_rows = session.execute(
            select(
                func.coalesce(JobApplication.skip_reason, "other"),
                func.count(JobApplication.id),
            )
            .where(
                JobApplication.discovered_at >= cutoff,
                JobApplication.status == ApplicationStatus.SKIPPED.value,
            )
            .group_by(func.coalesce(JobApplication.skip_reason, "other"))
        ).all()

        company_rows = session.execute(
            select(
                JobApplication.company_name_raw,
                func.count(JobApplication.id).label("total"),
            )
            .where(
                JobApplication.discovered_at >= cutoff,
                JobApplication.company_name_raw != "",
            )
            .group_by(JobApplication.company_name_raw)
            .order_by(func.count(JobApplication.id).desc())
            .limit(10)
        ).all()

        recent_apps = list(
            session.scalars(
                select(JobApplication)
                .order_by(JobApplication.discovered_at.desc(), JobApplication.id.desc())
                .limit(10)
            ).all()
        )

        return {
            "status_breakdown": [{"status": s, "count": int(c)} for s, c in status_rows],
            "skip_reasons": [{"reason": r, "count": int(c)} for r, c in skip_rows],
            "top_companies": [{"company": name, "count": int(cnt)} for name, cnt in company_rows],
            "recent_applications": [
                {
                    "id": a.id,
                    "job_title": a.job_title,
                    "company_name_raw": a.company_name_raw,
                    "status": a.status,
                    "source": a.source,
                    "discovered_at": a.discovered_at.isoformat(),
                    "applied_at": a.applied_at.isoformat() if a.applied_at else None,
                }
                for a in recent_apps
            ],
        }
