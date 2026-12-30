from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.db.session import get_db
from app.schemas.logs import LogPruneRequest, LogPruneResponse, RunLogOut
from app.services.log_service import LogService

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("", response_model=list[RunLogOut])
def list_logs(
    run_id: int | None = Query(default=None),
    level: str | None = Query(default=None),
    node_name: str | None = Query(default=None),
    q: str | None = Query(default=None),
    before_id: int | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[RunLogOut]:
    rows = LogService.list_logs(
        db,
        run_id=run_id,
        level=level,
        node_name=node_name,
        q=q,
        before_id=before_id,
        limit=limit,
    )
    return [RunLogOut.model_validate(r) for r in rows]


@router.get("/download")
def download_logs(
    run_id: int | None = Query(default=None),
    level: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    content = LogService.export_jsonl(db, run_id=run_id, level=level)
    filename = f"zozo-run-{run_id}.jsonl" if run_id else "zozo-logs.jsonl"
    return Response(
        content=content,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/prune", response_model=LogPruneResponse)
def prune_logs(
    body: LogPruneRequest | None = None,
    db: Session = Depends(get_db),
) -> LogPruneResponse:
    days = (
        body.retention_days
        if body and body.retention_days is not None
        else get_settings().log_retention_days
    )
    deleted = LogService.prune_logs(db, retention_days=days)
    return LogPruneResponse(deleted_count=deleted, retention_days=days)
