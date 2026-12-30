from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models import BotRun
from app.db.session import get_db
from app.schemas.runs import (
    ActiveRunStateOut,
    BotRunOut,
    CheckpointResolveRequest,
    HumanCheckpointOut,
    RunCreateRequest,
)
from app.services.run_manager_service import run_manager

router = APIRouter(tags=["runs"])


@router.get("/runs", response_model=list[BotRunOut])
def list_runs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[BotRunOut]:
    return [BotRunOut.model_validate(r) for r in run_manager.list_runs(db, limit=limit)]


@router.get("/runs/active", response_model=ActiveRunStateOut)
def get_active_run_state(db: Session = Depends(get_db)) -> ActiveRunStateOut:
    active = run_manager.get_active_run(db)
    pending = run_manager.list_pending_checkpoints(db)
    return ActiveRunStateOut(
        active_run=BotRunOut.model_validate(active) if active else None,
        pending_checkpoint=HumanCheckpointOut.model_validate(pending[0]) if pending else None,
    )


@router.post("/runs", response_model=BotRunOut, status_code=201)
async def start_run(
    body: RunCreateRequest,
    db: Session = Depends(get_db),
) -> BotRunOut:
    try:
        run = await run_manager.start_run(
            db,
            search_url=body.search_url,
            is_dry_run=body.is_dry_run,
            max_applications=body.max_applications,
        )
        return BotRunOut.model_validate(run)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/runs/{run_id}", response_model=BotRunOut)
def get_run(run_id: int, db: Session = Depends(get_db)) -> BotRunOut:
    run = db.get(BotRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Bot run not found.")
    return BotRunOut.model_validate(run)


@router.post("/runs/{run_id}/stop", response_model=BotRunOut)
async def stop_run(run_id: int, db: Session = Depends(get_db)) -> BotRunOut:
    run = await run_manager.stop_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Bot run not found.")
    return BotRunOut.model_validate(run)


@router.get("/checkpoints/pending", response_model=list[HumanCheckpointOut])
def list_pending_checkpoints(db: Session = Depends(get_db)) -> list[HumanCheckpointOut]:
    return [
        HumanCheckpointOut.model_validate(cp)
        for cp in run_manager.list_pending_checkpoints(db)
    ]


@router.post("/checkpoints/{checkpoint_id}/resolve", response_model=HumanCheckpointOut)
def resolve_checkpoint(
    checkpoint_id: int,
    body: CheckpointResolveRequest,
    db: Session = Depends(get_db),
) -> HumanCheckpointOut:
    try:
        cp = run_manager.resolve_checkpoint(db, checkpoint_id, body.action)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if cp is None:
        raise HTTPException(status_code=404, detail="Checkpoint not found.")
    return HumanCheckpointOut.model_validate(cp)
