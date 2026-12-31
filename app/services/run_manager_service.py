from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import PROJECT_ROOT, get_settings
from app.db.base import utc_now
from app.db.enums import CheckpointStatus, RunStatus
from app.db.models import BotRun, HumanCheckpoint
from app.services.log_service import broadcaster
from app.worker.db_hooks import EVENT_PREFIX

logger = logging.getLogger(__name__)

_ACTIVE_RUN_STATUSES = [
    RunStatus.QUEUED.value,
    RunStatus.RUNNING.value,
    RunStatus.PAUSED_HITL.value,
    RunStatus.STOPPING.value,
]


class RunManagerService:
    """Supervises the local automation worker subprocess and forwards IPC events."""

    def __init__(self) -> None:
        self._proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task | None = None
        self._active_run_id: int | None = None

    @staticmethod
    def get_active_run(session: Session) -> BotRun | None:
        return session.scalar(
            select(BotRun)
            .where(BotRun.status.in_(_ACTIVE_RUN_STATUSES))
            .order_by(BotRun.id.desc())
        )

    @staticmethod
    def list_runs(session: Session, *, limit: int = 50) -> list[BotRun]:
        return list(
            session.scalars(
                select(BotRun).order_by(BotRun.id.desc()).limit(min(max(limit, 1), 200))
            ).all()
        )

    @staticmethod
    def list_pending_checkpoints(session: Session) -> list[HumanCheckpoint]:
        return list(
            session.scalars(
                select(HumanCheckpoint)
                .where(HumanCheckpoint.status == CheckpointStatus.PENDING.value)
                .order_by(HumanCheckpoint.id.desc())
            ).all()
        )

    @staticmethod
    def resolve_checkpoint(
        session: Session, checkpoint_id: int, action: str
    ) -> HumanCheckpoint | None:
        cp = session.get(HumanCheckpoint, checkpoint_id)
        if cp is None:
            return None
        if cp.status != CheckpointStatus.PENDING.value:
            raise ValueError("Checkpoint has already been resolved or expired.")
        cp.status = CheckpointStatus.RESOLVED.value
        cp.resolution_action = action
        cp.resolved_at = utc_now()
        session.commit()
        session.refresh(cp)
        broadcaster.publish(
            "checkpoint_resolved",
            {"checkpoint_id": cp.id, "bot_run_id": cp.bot_run_id, "action": action},
        )
        return cp

    async def start_run(
        self,
        session: Session,
        *,
        search_url: str | None = None,
        is_dry_run: bool | None = None,
        max_applications: int | None = None,
    ) -> BotRun:
        if self.get_active_run(session) is not None or (
            self._proc is not None and self._proc.returncode is None
        ):
            raise RuntimeError("An automation run is already active.")

        settings = get_settings()
        missing = settings.missing_required_credentials()
        if missing:
            raise ValueError(
                f"Missing required credentials in Settings/.env: {', '.join(missing)}"
            )

        resolved_url = (search_url or settings.linkedin_job_link).strip()
        if not resolved_url:
            raise ValueError("LinkedIn Job Search URL is required before starting a run.")

        dry_run = settings.dry_run_default if is_dry_run is None else is_dry_run
        cap = settings.max_applications_per_run if max_applications is None else max_applications

        run = BotRun(
            status=RunStatus.QUEUED.value,
            search_url=resolved_url,
            is_dry_run=dry_run,
            max_applications=cap,
            config_snapshot_json={
                "llm_provider": settings.active_llm_provider,
                "llm_model": settings.active_llm_model,
                "groq_model": settings.groq_model,
                "gemini_model": settings.gemini_model,
                "enable_llm_job_evaluation": settings.enable_llm_job_evaluation,
                "is_dry_run": dry_run,
                "max_applications": cap,
            },
            started_at=utc_now(),
        )
        session.add(run)
        session.commit()
        session.refresh(run)

        self._active_run_id = run.id
        self._proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "app.worker.runner",
            "--run-id",
            str(run.id),
            cwd=str(Path(PROJECT_ROOT)),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        run.pid = self._proc.pid
        session.commit()
        session.refresh(run)

        self._reader_task = asyncio.create_task(self._pump_subprocess_output(run.id))
        broadcaster.publish(
            "run_status",
            {"bot_run_id": run.id, "status": run.status, "pid": run.pid},
        )
        return run

    async def stop_run(self, session: Session, run_id: int) -> BotRun | None:
        run = session.get(BotRun, run_id)
        if run is None:
            return None
        if run.status not in _ACTIVE_RUN_STATUSES:
            return run

        run.status = RunStatus.STOPPING.value
        session.commit()
        broadcaster.publish(
            "run_status",
            {"bot_run_id": run.id, "status": RunStatus.STOPPING.value},
        )

        proc = self._proc
        if proc is not None and proc.returncode is None and self._active_run_id == run_id:
            try:
                await asyncio.wait_for(proc.wait(), timeout=10.0)
            except asyncio.TimeoutError:
                logger.warning("Worker %d did not stop gracefully; terminating.", run_id)
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    proc.kill()
        session.refresh(run)
        return run

    async def _pump_subprocess_output(self, run_id: int) -> None:
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        try:
            while True:
                raw_line = await proc.stdout.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if line.startswith(EVENT_PREFIX):
                    try:
                        event = json.loads(line[len(EVENT_PREFIX) :])
                        broadcaster.publish(
                            str(event.get("type", "log")),
                            dict(event.get("payload") or {}),
                        )
                    except Exception:
                        pass
                elif line.strip():
                    broadcaster.publish(
                        "log",
                        {
                            "bot_run_id": run_id,
                            "level": "INFO",
                            "logger_name": "worker.stdout",
                            "message": line,
                        },
                    )
        finally:
            await proc.wait()
            if self._active_run_id == run_id:
                self._proc = None
                self._active_run_id = None


run_manager = RunManagerService()
