from __future__ import annotations

import asyncio
import json
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings
from app.db.base import utc_now
from app.db.enums import (
    AnswerSource,
    ApplicationSource,
    ApplicationStatus,
    CheckpointStatus,
    RunStatus,
)
from app.db.models import (
    ApplicationAnswer,
    ApplicationStatusHistory,
    BotRun,
    HumanCheckpoint,
    JobApplication,
    Resume,
    RunLog,
)
from app.services.application_service import ApplicationService
from app.services.filter_service import FilterService
from app.services.profile_service import ProfileService
from app.services.prompt_compiler_service import PromptCompilerService
from app.utils.redaction import SecretRedactingFilter, redact_text

EVENT_PREFIX = "@@ZOZO_EVENT@@"
logger = logging.getLogger(__name__)


def emit_ipc_event(event_type: str, payload: dict[str, Any]) -> None:
    line = EVENT_PREFIX + json.dumps(
        {"type": event_type, "payload": payload},
        ensure_ascii=False,
        default=str,
    )
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


class WorkerLogHandler(logging.Handler):
    """Persists redacted app logs to MySQL `run_logs` and emits IPC events."""

    def __init__(self, session_factory: sessionmaker[Session], bot_run_id: int) -> None:
        super().__init__(level=logging.INFO)
        self.session_factory = session_factory
        self.bot_run_id = bot_run_id
        self.current_node: str | None = None
        self.addFilter(SecretRedactingFilter())

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = redact_text(self.format(record))
            ts = utc_now()
            emit_ipc_event(
                "log",
                {
                    "bot_run_id": self.bot_run_id,
                    "timestamp": ts.isoformat(),
                    "level": record.levelname,
                    "logger_name": record.name[:120],
                    "node_name": self.current_node,
                    "message": msg,
                },
            )
            with self.session_factory() as session:
                session.add(
                    RunLog(
                        bot_run_id=self.bot_run_id,
                        timestamp=ts,
                        level=record.levelname[:16],
                        logger_name=record.name[:120],
                        node_name=self.current_node,
                        message=msg,
                    )
                )
                session.commit()
        except Exception:
            pass


def setup_worker_logging(
    session_factory: sessionmaker[Session], bot_run_id: int
) -> WorkerLogHandler:
    settings = get_settings()
    logs_dir = settings.logs_directory
    logs_dir.mkdir(parents=True, exist_ok=True)

    app_logger = logging.getLogger("app")
    app_logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    app_logger.propagate = False
    app_logger.addFilter(SecretRedactingFilter())

    file_handler = RotatingFileHandler(
        logs_dir / "zozo.log",
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    file_handler.addFilter(SecretRedactingFilter())
    app_logger.addHandler(file_handler)

    db_handler = WorkerLogHandler(session_factory, bot_run_id)
    db_handler.setFormatter(logging.Formatter("%(message)s"))
    app_logger.addHandler(db_handler)
    return db_handler


class DatabaseEventHooks:
    """AutomationHooks implementation backed by MySQL + stdout JSONL IPC."""

    is_interactive_cli: bool = False

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        bot_run_id: int,
        log_handler: WorkerLogHandler | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.bot_run_id = bot_run_id
        self.log_handler = log_handler

    async def on_node_enter(self, node_name: str, state: dict[str, Any]) -> None:
        if self.log_handler is not None:
            self.log_handler.current_node = node_name
        with self.session_factory() as session:
            run = session.get(BotRun, self.bot_run_id)
            if run is not None:
                run.heartbeat_at = utc_now()
                session.commit()
        emit_ipc_event(
            "node_changed",
            {
                "bot_run_id": self.bot_run_id,
                "node_name": node_name,
                "current_card_index": state.get("current_card_index", 0),
                "total_cards_on_page": state.get("total_cards_on_page", 0),
                "applied_count": state.get("applied_count", 0),
            },
        )

    async def on_page_loaded(self, page_number: int) -> None:
        with self.session_factory() as session:
            run = session.get(BotRun, self.bot_run_id)
            if run is not None:
                run.pages_scanned = max(run.pages_scanned, page_number)
                session.commit()

    async def is_job_already_applied(self, linkedin_job_id: str) -> bool:
        if not linkedin_job_id:
            return False
        with self.session_factory() as session:
            existing = ApplicationService.find_by_linkedin_job_id(session, linkedin_job_id)
            if existing is None:
                return False
            return existing.status in {
                ApplicationStatus.SUBMITTED.value,
                ApplicationStatus.INTERVIEW.value,
                ApplicationStatus.OFFER.value,
                ApplicationStatus.REJECTED.value,
                ApplicationStatus.WITHDRAWN.value,
            }

    async def evaluate_filters(
        self, title: str, company_name: str, description: str
    ) -> tuple[bool, str | None, str | None] | None:
        with self.session_factory() as session:
            res = FilterService.evaluate_job(
                session,
                title=title,
                company_name=company_name,
                description=description,
            )
            return res.allowed, res.skip_reason, res.matched_pattern

    async def record_job_evaluated(
        self,
        job: dict[str, Any],
        *,
        decision: bool,
        skip_reason: str | None = None,
        skip_detail: str | None = None,
        llm_is_suitable: bool | None = None,
        llm_reason: str | None = None,
    ) -> int | None:
        now = utc_now()
        status = ApplicationStatus.DISCOVERED.value if decision else ApplicationStatus.SKIPPED.value
        linkedin_job_id = (job.get("linkedin_job_id") or "").strip() or None
        company_name = (job.get("company_name") or "").strip()
        title = (job.get("title") or "Untitled Role").strip()

        with self.session_factory() as session:
            existing = (
                ApplicationService.find_by_linkedin_job_id(session, linkedin_job_id)
                if linkedin_job_id
                else None
            )
            company = ApplicationService.get_or_create_company(session, company_name)
            if existing is not None:
                app = existing
                app.bot_run_id = self.bot_run_id
                app.status = status
                app.skip_reason = skip_reason
                app.skip_detail = skip_detail
                app.llm_is_suitable = llm_is_suitable
                app.llm_reason = llm_reason
                if job.get("description"):
                    app.job_description = job["description"]
                if job.get("job_url"):
                    app.job_url = job["job_url"]
            else:
                app = JobApplication(
                    bot_run_id=self.bot_run_id,
                    company_id=company.id if company else None,
                    linkedin_job_id=linkedin_job_id,
                    job_title=title[:500],
                    company_name_raw=company_name[:255],
                    job_url=job.get("job_url"),
                    location=job.get("location"),
                    posting_time_raw=job.get("posting_time"),
                    job_description=job.get("description"),
                    source=ApplicationSource.BOT.value,
                    status=status,
                    skip_reason=skip_reason,
                    skip_detail=skip_detail,
                    llm_is_suitable=llm_is_suitable,
                    llm_reason=llm_reason,
                    discovered_at=now,
                )
                session.add(app)
                session.flush()
                session.add(
                    ApplicationStatusHistory(
                        application_id=app.id,
                        from_status=None,
                        to_status=status,
                        changed_by="bot",
                        note=skip_detail or llm_reason,
                        changed_at=now,
                    )
                )

            run = session.get(BotRun, self.bot_run_id)
            if run is not None:
                run.jobs_discovered += 1
                if not decision:
                    run.jobs_skipped += 1
                run.heartbeat_at = now
            session.commit()
            app_id = app.id

        emit_ipc_event(
            "application_updated",
            {
                "application_id": app_id,
                "bot_run_id": self.bot_run_id,
                "job_title": title,
                "company": company_name,
                "status": status,
                "skip_reason": skip_reason,
            },
        )
        emit_ipc_event("kpi_tick", {"bot_run_id": self.bot_run_id})
        return app_id

    async def record_job_status(
        self,
        application_id: int | None,
        status: str,
        *,
        skip_reason: str | None = None,
        follow_company: bool | None = None,
        note: str | None = None,
    ) -> None:
        if application_id is None:
            return
        now = utc_now()
        with self.session_factory() as session:
            app = session.get(JobApplication, application_id)
            if app is None:
                return
            prev = app.status
            app.status = status
            if skip_reason is not None:
                app.skip_reason = skip_reason
            if follow_company is not None:
                app.follow_company = follow_company
            if status == ApplicationStatus.SUBMITTED.value:
                app.applied_at = now
                app.applied_date = now.date()

            if prev != status:
                session.add(
                    ApplicationStatusHistory(
                        application_id=app.id,
                        from_status=prev,
                        to_status=status,
                        changed_by="bot",
                        note=note,
                        changed_at=now,
                    )
                )

            run = session.get(BotRun, self.bot_run_id)
            if run is not None:
                if status == ApplicationStatus.SUBMITTED.value:
                    run.jobs_submitted += 1
                elif status == ApplicationStatus.SKIPPED.value:
                    run.jobs_skipped += 1
                elif status == ApplicationStatus.FAILED.value:
                    run.jobs_failed += 1
                run.heartbeat_at = now
            session.commit()

        emit_ipc_event(
            "application_updated",
            {
                "application_id": application_id,
                "bot_run_id": self.bot_run_id,
                "status": status,
                "skip_reason": skip_reason,
            },
        )
        emit_ipc_event("kpi_tick", {"bot_run_id": self.bot_run_id})

    async def record_answers(
        self,
        application_id: int | None,
        questions: list[dict[str, Any]],
        answers: list[dict[str, Any] | None],
    ) -> None:
        if application_id is None or not questions:
            return
        with self.session_factory() as session:
            for q, ans in zip(questions, answers):
                if ans is None:
                    continue
                controls = q.get("controls") or []
                first_ctrl = controls[0] if controls else {}
                selected_ids = set(ans.get("selected_option_ids") or [])
                selected_labels: list[str] = []
                for c in controls:
                    if c.get("id") in selected_ids and c.get("label"):
                        selected_labels.append(c["label"])
                    for opt in c.get("options") or []:
                        if opt.get("id") in selected_ids and opt.get("label"):
                            selected_labels.append(opt["label"])
                session.add(
                    ApplicationAnswer(
                        application_id=application_id,
                        question_text=str(q.get("question", ""))[:2000],
                        field_type=str(first_ctrl.get("type", "text"))[:50],
                        expected_type=first_ctrl.get("expected_type"),
                        required=bool(q.get("required", False)),
                        answer_text=ans.get("text") or "",
                        selected_options_json=selected_labels or None,
                        source=(
                            AnswerSource.CONSENT_AUTO.value
                            if q.get("is_consent")
                            else AnswerSource.LLM.value
                        ),
                    )
                )
            session.commit()

    async def request_human_input(self, state: dict[str, Any]) -> str:
        reason = (
            state.get("error")
            or f"Paused at section: {state.get('current_form_step', 'other')}"
        )
        checkpoint_type = (
            "login_verification"
            if state.get("failed_node") == "handle_login"
            else "unsupported_section"
            if state.get("action_status") in ("unsupported_section", "section_detected")
            else "node_error"
        )
        with self.session_factory() as session:
            cp = HumanCheckpoint(
                bot_run_id=self.bot_run_id,
                application_id=state.get("active_application_id"),
                failed_node=state.get("failed_node"),
                checkpoint_type=checkpoint_type,
                reason=str(reason),
                status=CheckpointStatus.PENDING.value,
            )
            session.add(cp)
            run = session.get(BotRun, self.bot_run_id)
            if run is not None:
                run.status = RunStatus.PAUSED_HITL.value
            session.commit()
            session.refresh(cp)
            cp_id = cp.id

        emit_ipc_event(
            "checkpoint_created",
            {
                "checkpoint_id": cp_id,
                "bot_run_id": self.bot_run_id,
                "checkpoint_type": checkpoint_type,
                "failed_node": state.get("failed_node"),
                "reason": str(reason),
            },
        )
        emit_ipc_event(
            "run_status",
            {"bot_run_id": self.bot_run_id, "status": RunStatus.PAUSED_HITL.value},
        )

        action = "exit"
        while True:
            await asyncio.sleep(1.0)
            with self.session_factory() as session:
                cp = session.get(HumanCheckpoint, cp_id)
                run = session.get(BotRun, self.bot_run_id)
                if run is not None:
                    run.heartbeat_at = utc_now()
                    if run.status in (RunStatus.STOPPING.value, RunStatus.STOPPED.value):
                        if cp and cp.status == CheckpointStatus.PENDING.value:
                            cp.status = CheckpointStatus.EXPIRED.value
                            cp.resolved_at = utc_now()
                        session.commit()
                        action = "exit"
                        break
                if cp is not None and cp.status == CheckpointStatus.RESOLVED.value:
                    action = cp.resolution_action or "resume"
                    if run is not None and action != "exit":
                        run.status = RunStatus.RUNNING.value
                    session.commit()
                    break
                session.commit()

        emit_ipc_event(
            "checkpoint_resolved",
            {
                "checkpoint_id": cp_id,
                "bot_run_id": self.bot_run_id,
                "action": action,
            },
        )
        if action != "exit":
            emit_ipc_event(
                "run_status",
                {"bot_run_id": self.bot_run_id, "status": RunStatus.RUNNING.value},
            )
        return action

    async def is_stop_requested(self) -> bool:
        with self.session_factory() as session:
            run = session.get(BotRun, self.bot_run_id)
            if run is None:
                return True
            run.heartbeat_at = utc_now()
            session.commit()
            return run.status in (RunStatus.STOPPING.value, RunStatus.STOPPED.value)

    async def get_active_resume_and_prompt(
        self,
    ) -> tuple[str | None, str | None, str | None]:
        with self.session_factory() as session:
            profile = ProfileService.get_or_create_active_profile(session)
            resume = session.scalar(
                select(Resume)
                .where(Resume.profile_id == profile.id, Resume.is_active.is_(True))
                .order_by(Resume.id.desc())
            )
            prompt = PromptCompilerService.compile_system_prompt(profile)
            if resume is not None and (resume.extracted_text or "").strip():
                return resume.stored_path, resume.extracted_text, prompt
            # Fallback to data/resume.pdf if no DB resume uploaded yet
            default_pdf = get_settings().data_directory / "resume.pdf"
            return (str(default_pdf) if default_pdf.exists() else None), None, prompt

    async def get_candidate_profile_dict(self) -> dict[str, Any]:
        with self.session_factory() as session:
            profile = ProfileService.get_or_create_active_profile(session)
            return {
                "full_name": profile.full_name,
                "email": profile.email,
                "phone": profile.phone,
                "location": profile.location,
                "linkedin_url": profile.linkedin_url,
                "github_url": profile.github_url,
            }
