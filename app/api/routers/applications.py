from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.applications import (
    ApplicationCreateManual,
    ApplicationDetailOut,
    ApplicationListItem,
    ApplicationUpdate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.application_service import ApplicationService

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("", response_model=PaginatedResponse[ApplicationListItem])
def list_applications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    source: str | None = Query(default=None),
    company_id: int | None = Query(default=None),
    bot_run_id: int | None = Query(default=None),
    skip_reason: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sort_by: str = Query(default="discovered_at"),
    sort_dir: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ApplicationListItem]:
    items, total = ApplicationService.list_applications(
        db,
        page=page,
        page_size=page_size,
        q=q,
        status=status,
        source=source,
        company_id=company_id,
        bot_run_id=bot_run_id,
        skip_reason=skip_reason,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return PaginatedResponse[ApplicationListItem](
        items=[ApplicationListItem.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/export")
def export_applications(
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    status: str | None = Query(default=None),
    source: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    if format == "json":
        items, _ = ApplicationService.list_applications(
            db,
            page=1,
            page_size=5000,
            status=status,
            source=source,
            date_from=date_from,
            date_to=date_to,
        )
        payload = [ApplicationListItem.model_validate(i).model_dump(mode="json") for i in items]
        import json

        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="applications.json"'},
        )

    csv_text = ApplicationService.export_csv(
        db, status=status, source=source, date_from=date_from, date_to=date_to
    )
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="applications.csv"'},
    )


@router.post("", response_model=ApplicationDetailOut, status_code=201)
def create_manual_application(
    body: ApplicationCreateManual,
    db: Session = Depends(get_db),
) -> ApplicationDetailOut:
    app = ApplicationService.create_manual_application(db, body.model_dump())
    detail = ApplicationService.get_application(db, app.id)
    assert detail is not None
    return ApplicationDetailOut.model_validate(detail)


@router.get("/{app_id}", response_model=ApplicationDetailOut)
def get_application_detail(
    app_id: int,
    db: Session = Depends(get_db),
) -> ApplicationDetailOut:
    app = ApplicationService.get_application(db, app_id)
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    return ApplicationDetailOut.model_validate(app)


@router.patch("/{app_id}", response_model=ApplicationDetailOut)
def update_application(
    app_id: int,
    body: ApplicationUpdate,
    db: Session = Depends(get_db),
) -> ApplicationDetailOut:
    updated = ApplicationService.update_application(
        db, app_id, body.model_dump(exclude_unset=True)
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    detail = ApplicationService.get_application(db, app_id)
    assert detail is not None
    return ApplicationDetailOut.model_validate(detail)


@router.delete("/{app_id}", response_model=MessageResponse)
def delete_application(
    app_id: int,
    db: Session = Depends(get_db),
) -> MessageResponse:
    deleted = ApplicationService.delete_application(db, app_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Application not found.")
    return MessageResponse(ok=True, message="Application deleted.")
