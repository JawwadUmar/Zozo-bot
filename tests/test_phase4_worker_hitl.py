import asyncio
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.hooks import set_hooks
from app.agent.node.wait_for_human_input_node import wait_for_human_input_node
from app.api.main import create_app
from app.config.settings import AppSettings
from app.db.base import Base, utc_now
from app.db.enums import ApplicationStatus, CheckpointStatus, RunStatus
from app.db.models import ApplicationAnswer, BotRun, HumanCheckpoint, JobApplication
from app.db.seed import seed_database
from app.db.session import get_db
from app.services.run_manager_service import RunManagerService
from app.worker.db_hooks import DatabaseEventHooks


@pytest.fixture()
def worker_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with factory() as s:
        seed_database(s)
    yield factory
    engine.dispose()


def test_database_event_hooks_lifecycle_and_dedupe(worker_db):
    async def _scenario():
        with worker_db() as s:
            run = BotRun(
                status=RunStatus.RUNNING.value,
                search_url="https://www.linkedin.com/jobs/search/",
                is_dry_run=False,
                started_at=utc_now(),
            )
            s.add(run)
            s.commit()
            run_id = run.id

        hooks = DatabaseEventHooks(worker_db, run_id)
        app_id = await hooks.record_job_evaluated(
            {
                "title": "Backend Engineer",
                "company_name": "Acme",
                "linkedin_job_id": "999001",
                "job_url": "https://www.linkedin.com/jobs/view/999001/",
                "location": "Remote",
                "description": "Python FastAPI",
            },
            decision=True,
            llm_is_suitable=True,
            llm_reason="Strong match",
        )
        assert app_id is not None
        assert await hooks.is_job_already_applied("999001") is False

        await hooks.record_answers(
            app_id,
            [
                {
                    "question": "Years of Python experience?",
                    "required": True,
                    "is_consent": False,
                    "controls": [{"id": "q1", "type": "text", "expected_type": "integer", "options": []}],
                }
            ],
            [{"text": "4", "selected_option_ids": []}],
        )

        await hooks.record_job_status(app_id, ApplicationStatus.SUBMITTED.value, follow_company=False)
        assert await hooks.is_job_already_applied("999001") is True

        with worker_db() as s:
            job = s.get(JobApplication, app_id)
            assert job is not None
            assert job.status == ApplicationStatus.SUBMITTED.value
            assert job.applied_at is not None
            assert job.applied_date is not None
            answers = s.scalars(select(ApplicationAnswer).where(ApplicationAnswer.application_id == app_id)).all()
            assert len(answers) == 1
            assert answers[0].answer_text == "4"
            run = s.get(BotRun, run_id)
            assert run is not None
            assert run.jobs_discovered == 1
            assert run.jobs_submitted == 1

    asyncio.run(_scenario())


def test_hitl_checkpoint_pause_and_resolve(worker_db):
    async def _scenario():
        with worker_db() as s:
            run = BotRun(
                status=RunStatus.RUNNING.value,
                search_url="https://www.linkedin.com/jobs/search/",
                started_at=utc_now(),
            )
            s.add(run)
            s.commit()
            run_id = run.id

        hooks = DatabaseEventHooks(worker_db, run_id)
        set_hooks(hooks)

        async def _resolve_soon():
            for _ in range(30):
                await asyncio.sleep(0.1)
                with worker_db() as s:
                    cp = s.scalar(
                        select(HumanCheckpoint).where(
                            HumanCheckpoint.bot_run_id == run_id,
                            HumanCheckpoint.status == CheckpointStatus.PENDING.value,
                        )
                    )
                    if cp is not None:
                        RunManagerService.resolve_checkpoint(s, cp.id, "skip_job")
                        return
            raise AssertionError("Checkpoint was never created")

        resolver_task = asyncio.create_task(_resolve_soon())
        result = await wait_for_human_input_node(
            {
                "failed_node": "handle_work_experience_node",
                "error": "Ambiguous section",
                "action_status": "node_failed",
            }
        )
        await resolver_task
        set_hooks(None)

        assert result["human_action"] == "skip_job"
        with worker_db() as s:
            run = s.get(BotRun, run_id)
            assert run is not None and run.status == RunStatus.RUNNING.value

    asyncio.run(_scenario())


def test_runs_api_conflict_and_checkpoint_endpoints(worker_db):
    def _override_db():
        db: Session = worker_db()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = _override_db

    with (
        patch("app.api.main._reconcile_stale_runs"),
        patch(
            "app.services.run_manager_service.get_settings",
            return_value=AppSettings(_env_file=None),
        ),
    ):
        with TestClient(app) as client:
            # Missing credentials returns 400
            bad = client.post("/api/runs", json={})
            assert bad.status_code == 400

            # Seed an active run and verify 409 Conflict
            with worker_db() as s:
                run = BotRun(
                    status=RunStatus.PAUSED_HITL.value,
                    search_url="https://www.linkedin.com/jobs/search/",
                    started_at=utc_now(),
                )
                s.add(run)
                s.flush()
                cp = HumanCheckpoint(
                    bot_run_id=run.id,
                    checkpoint_type="login_verification",
                    reason="2FA required",
                    status=CheckpointStatus.PENDING.value,
                )
                s.add(cp)
                s.commit()
                run_id = run.id
                cp_id = cp.id

            conflict = client.post("/api/runs", json={})
            assert conflict.status_code == 409

            active = client.get("/api/runs/active").json()
            assert active["active_run"]["id"] == run_id
            assert active["pending_checkpoint"]["id"] == cp_id

            resolved = client.post(
                f"/api/checkpoints/{cp_id}/resolve",
                json={"action": "resume"},
            )
            assert resolved.status_code == 200
            assert resolved.json()["status"] == "resolved"
            assert resolved.json()["resolution_action"] == "resume"
