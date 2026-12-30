from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.routers import applications, dashboard, filters, health, logs, profile, settings
from app.api.ws import router as ws_router
from app.config.settings import get_settings
from app.db.base import utc_now
from app.db.models import BotRun
from app.db.session import get_session_factory
from app.services.log_service import broadcaster
from app.utils.redaction import SecretRedactingFilter

logger = logging.getLogger(__name__)


def _reconcile_stale_runs() -> None:
    """Mark any active runs from a prior crashed server session as failed."""
    try:
        factory = get_session_factory()
        with factory() as session:
            stale = session.scalars(
                select(BotRun).where(
                    BotRun.status.in_(["queued", "running", "paused_hitl", "stopping"])
                )
            ).all()
            if not stale:
                return
            now = utc_now()
            for run in stale:
                run.status = "failed"
                run.ended_at = now
                run.exit_reason = "Backend restarted while run was active"
            session.commit()
            logger.warning("Reconciled %d stale bot run(s) on startup.", len(stale))
    except Exception as exc:
        logger.warning("Skipping stale run reconciliation (database unavailable): %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    broadcaster.bind_loop(asyncio.get_running_loop())
    logging.getLogger("app").addFilter(SecretRedactingFilter())
    _reconcile_stale_runs()
    yield


def create_app() -> FastAPI:
    app_settings = get_settings()
    app = FastAPI(
        title="Zozo-bot API",
        version="1.0.0",
        description="Local FastAPI backend for Zozo-bot LinkedIn Easy Apply automation.",
        lifespan=lifespan,
    )

    allowed_origins = [
        f"http://127.0.0.1:{app_settings.api_port}",
        f"http://localhost:{app_settings.api_port}",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(applications.router, prefix="/api")
    app.include_router(filters.router, prefix="/api")
    app.include_router(settings.router, prefix="/api")
    app.include_router(logs.router, prefix="/api")
    app.include_router(profile.router, prefix="/api")
    app.include_router(ws_router)

    return app


app = create_app()
