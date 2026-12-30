from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys

from app.agent.graph import runAgent
from app.db.base import utc_now
from app.db.enums import RunStatus
from app.db.models import BotRun
from app.db.session import get_session_factory
from app.worker.db_hooks import DatabaseEventHooks, emit_ipc_event, setup_worker_logging

logger = logging.getLogger(__name__)


async def _run_worker(run_id: int) -> int:
    factory = get_session_factory()
    log_handler = setup_worker_logging(factory, run_id)

    with factory() as session:
        run = session.get(BotRun, run_id)
        if run is None:
            logger.error("BotRun %d not found.", run_id)
            return 1
        run.status = RunStatus.RUNNING.value
        run.pid = os.getpid()
        run.heartbeat_at = utc_now()
        search_url = run.search_url
        is_dry_run = run.is_dry_run
        max_applications = run.max_applications
        session.commit()

    emit_ipc_event("run_status", {"bot_run_id": run_id, "status": RunStatus.RUNNING.value})
    hooks = DatabaseEventHooks(factory, run_id, log_handler=log_handler)

    final_status = RunStatus.COMPLETED.value
    exit_reason = "Completed"
    exit_code = 0

    try:
        await runAgent(
            hooks=hooks,
            job_link=search_url or None,
            bot_run_id=run_id,
            is_dry_run=is_dry_run,
            max_applications=max_applications,
        )
        with factory() as session:
            run = session.get(BotRun, run_id)
            if run and run.status == RunStatus.STOPPING.value:
                final_status = RunStatus.STOPPED.value
                exit_reason = "Stopped by user"
    except Exception as exc:
        logger.exception("Worker run %d failed", run_id)
        final_status = RunStatus.FAILED.value
        exit_reason = f"{type(exc).__name__}: {exc}"
        exit_code = 1
    finally:
        with factory() as session:
            run = session.get(BotRun, run_id)
            if run is not None:
                run.status = final_status
                run.ended_at = utc_now()
                run.exit_reason = exit_reason
                session.commit()
        emit_ipc_event(
            "run_status",
            {
                "bot_run_id": run_id,
                "status": final_status,
                "exit_reason": exit_reason,
            },
        )
    return exit_code


def main() -> None:
    parser = argparse.ArgumentParser(description="Zozo-bot automation worker")
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    code = asyncio.run(_run_worker(args.run_id))
    raise SystemExit(code)


if __name__ == "__main__":
    main()
