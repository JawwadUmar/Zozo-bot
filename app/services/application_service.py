from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.db.enums import ApplicationSource, ApplicationStatus, ConnectionStatus
from app.db.models import ApplicationStatusHistory, Company, JobApplication

_APPLIED_STATUSES = {
    ApplicationStatus.SUBMITTED.value,
    ApplicationStatus.INTERVIEW.value,
    ApplicationStatus.OFFER.value,
    ApplicationStatus.REJECTED.value,
    ApplicationStatus.WITHDRAWN.value,
}


def normalize_company_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


class ApplicationService:
    """CRUD, filtering, deduplication, and export for job applications."""

    @staticmethod
    def get_or_create_company(
        session: Session,
        name: str,
        *,
        linkedin_company_url: str | None = None,
    ) -> Company | None:
        cleaned = " ".join(name.strip().split())
        if not cleaned:
            return None
        normalized = normalize_company_name(cleaned)
        company = session.scalar(
            select(Company).where(Company.normalized_name == normalized)
        )
        if company is None:
            company = Company(
                name=cleaned,
                normalized_name=normalized,
                linkedin_company_url=linkedin_company_url,
            )
            session.add(company)
            session.flush()
        elif linkedin_company_url and not company.linkedin_company_url:
            company.linkedin_company_url = linkedin_company_url
        return company

    @staticmethod
    def find_by_linkedin_job_id(
        session: Session, linkedin_job_id: str
    ) -> JobApplication | None:
        if not linkedin_job_id:
            return None
        return session.scalar(
            select(JobApplication).where(
                JobApplication.linkedin_job_id == linkedin_job_id
            )
        )

    @staticmethod
    def list_applications(
        session: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
        status: str | None = None,
        source: str | None = None,
        company_id: int | None = None,
        bot_run_id: int | None = None,
        skip_reason: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        sort_by: str = "discovered_at",
        sort_dir: str = "desc",
    ) -> tuple[list[JobApplication], int]:
        stmt = select(JobApplication)
        count_stmt = select(func.count(JobApplication.id))

        filters = []
        if q and q.strip():
            like = f"%{q.strip()}%"
            filters.append(
                or_(
                    JobApplication.job_title.ilike(like),
                    JobApplication.company_name_raw.ilike(like),
                    JobApplication.location.ilike(like),
                    JobApplication.job_description.ilike(like),
                )
            )
        if status:
            filters.append(JobApplication.status == status)
        if source:
            filters.append(JobApplication.source == source)
        if company_id is not None:
            filters.append(JobApplication.company_id == company_id)
        if bot_run_id is not None:
            filters.append(JobApplication.bot_run_id == bot_run_id)
        if skip_reason:
            filters.append(JobApplication.skip_reason == skip_reason)
        if date_from is not None:
            filters.append(
                func.coalesce(JobApplication.applied_date, func.date(JobApplication.discovered_at))
                >= date_from
            )
        if date_to is not None:
            filters.append(
                func.coalesce(JobApplication.applied_date, func.date(JobApplication.discovered_at))
                <= date_to
            )

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        sort_columns = {
            "discovered_at": JobApplication.discovered_at,
            "applied_at": JobApplication.applied_at,
            "job_title": JobApplication.job_title,
            "company_name_raw": JobApplication.company_name_raw,
            "status": JobApplication.status,
            "updated_at": JobApplication.updated_at,
        }
        col = sort_columns.get(sort_by, JobApplication.discovered_at)
        order_fn = asc if sort_dir.lower() == "asc" else desc
        stmt = stmt.order_by(order_fn(col), desc(JobApplication.id))

        offset = max(page - 1, 0) * page_size
        stmt = stmt.offset(offset).limit(page_size)

        items = list(session.scalars(stmt).all())
        total = int(session.scalar(count_stmt) or 0)
        return items, total

    @staticmethod
    def get_application(session: Session, app_id: int) -> JobApplication | None:
        stmt = (
            select(JobApplication)
            .where(JobApplication.id == app_id)
            .options(
                selectinload(JobApplication.answers),
                selectinload(JobApplication.status_history),
                selectinload(JobApplication.company),
            )
        )
        return session.scalar(stmt)

    @classmethod
    def create_manual_application(
        cls, session: Session, payload: dict[str, Any]
    ) -> JobApplication:
        company_name = (payload.get("company_name") or "").strip()
        company = cls.get_or_create_company(session, company_name)
        status = payload.get("status") or ApplicationStatus.SUBMITTED.value
        now = utc_now()
        applied_at: datetime | None = payload.get("applied_at")
        if applied_at is None and status in _APPLIED_STATUSES:
            applied_at = now
        applied_date = payload.get("applied_date") or (applied_at.date() if applied_at else None)

        app = JobApplication(
            company_id=company.id if company else None,
            linkedin_job_id=payload.get("linkedin_job_id") or None,
            job_title=payload["job_title"].strip(),
            company_name_raw=company_name,
            job_url=payload.get("job_url"),
            location=payload.get("location"),
            posting_time_raw=payload.get("posting_time_raw"),
            job_description=payload.get("job_description"),
            source=ApplicationSource.MANUAL.value,
            status=status,
            recruiter_name=payload.get("recruiter_name"),
            recruiter_profile_url=payload.get("recruiter_profile_url"),
            connection_status=payload.get("connection_status") or ConnectionStatus.NONE.value,
            connection_note=payload.get("connection_note"),
            notes=payload.get("notes"),
            discovered_at=now,
            applied_at=applied_at,
            applied_date=applied_date,
        )
        session.add(app)
        session.flush()
        session.add(
            ApplicationStatusHistory(
                application_id=app.id,
                from_status=None,
                to_status=status,
                changed_by="user",
                note="Manually added",
                changed_at=now,
            )
        )
        session.commit()
        session.refresh(app)
        return app

    @staticmethod
    def update_application(
        session: Session,
        app_id: int,
        payload: dict[str, Any],
        *,
        changed_by: str = "user",
    ) -> JobApplication | None:
        app = session.get(JobApplication, app_id)
        if app is None:
            return None

        now = utc_now()
        new_status = payload.get("status")
        if new_status and new_status != app.status:
            prev_status = app.status
            app.status = new_status
            if new_status in _APPLIED_STATUSES and app.applied_at is None:
                app.applied_at = now
                app.applied_date = now.date()
            session.add(
                ApplicationStatusHistory(
                    application_id=app.id,
                    from_status=prev_status,
                    to_status=new_status,
                    changed_by=changed_by,
                    note=payload.get("status_note"),
                    changed_at=now,
                )
            )

        for field in (
            "recruiter_name",
            "recruiter_profile_url",
            "connection_status",
            "connection_note",
            "notes",
            "job_url",
            "location",
        ):
            if field in payload:
                setattr(app, field, payload[field])

        session.commit()
        session.refresh(app)
        return app

    @staticmethod
    def delete_application(session: Session, app_id: int) -> bool:
        app = session.get(JobApplication, app_id)
        if app is None:
            return False
        session.delete(app)
        session.commit()
        return True

    @classmethod
    def export_csv(cls, session: Session, **filters: Any) -> str:
        items, _ = cls.list_applications(session, page=1, page_size=5000, **filters)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "linkedin_job_id",
                "job_title",
                "company",
                "location",
                "status",
                "source",
                "skip_reason",
                "job_url",
                "applied_at",
                "discovered_at",
                "recruiter_name",
                "connection_status",
                "notes",
            ]
        )
        for item in items:
            writer.writerow(
                [
                    item.id,
                    item.linkedin_job_id or "",
                    item.job_title,
                    item.company_name_raw,
                    item.location or "",
                    item.status,
                    item.source,
                    item.skip_reason or "",
                    item.job_url or "",
                    item.applied_at.isoformat() if item.applied_at else "",
                    item.discovered_at.isoformat() if item.discovered_at else "",
                    item.recruiter_name or "",
                    item.connection_status,
                    item.notes or "",
                ]
            )
        return buf.getvalue()
