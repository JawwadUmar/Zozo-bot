from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Protocol


class AutomationHooks(Protocol):
    """Pluggable lifecycle hooks connecting the LangGraph engine to DB/UI or CLI."""

    async def on_node_enter(self, node_name: str, state: dict[str, Any]) -> None: ...

    async def on_page_loaded(self, page_number: int) -> None: ...

    async def is_job_already_applied(self, linkedin_job_id: str) -> bool: ...

    async def evaluate_filters(
        self, title: str, company_name: str, description: str
    ) -> tuple[bool, str | None, str | None] | None: ...

    async def record_job_evaluated(
        self,
        job: dict[str, Any],
        *,
        decision: bool,
        skip_reason: str | None = None,
        skip_detail: str | None = None,
        llm_is_suitable: bool | None = None,
        llm_reason: str | None = None,
    ) -> int | None: ...

    async def record_job_status(
        self,
        application_id: int | None,
        status: str,
        *,
        skip_reason: str | None = None,
        follow_company: bool | None = None,
        note: str | None = None,
    ) -> None: ...

    async def record_answers(
        self,
        application_id: int | None,
        questions: list[dict[str, Any]],
        answers: list[dict[str, Any] | None],
    ) -> None: ...

    async def request_human_input(self, state: dict[str, Any]) -> str: ...

    async def is_stop_requested(self) -> bool: ...

    async def get_active_resume_and_prompt(
        self,
    ) -> tuple[str | None, str | None, str | None]: ...

    async def get_candidate_profile_dict(self) -> dict[str, Any]: ...


class NoOpHooks:
    """Default CLI/unit-test hooks with zero database side effects."""

    is_interactive_cli: bool = True

    async def on_node_enter(self, node_name: str, state: dict[str, Any]) -> None:
        return None

    async def on_page_loaded(self, page_number: int) -> None:
        return None

    async def is_job_already_applied(self, linkedin_job_id: str) -> bool:
        return False

    async def evaluate_filters(
        self, title: str, company_name: str, description: str
    ) -> tuple[bool, str | None, str | None] | None:
        return None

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
        return None

    async def record_job_status(
        self,
        application_id: int | None,
        status: str,
        *,
        skip_reason: str | None = None,
        follow_company: bool | None = None,
        note: str | None = None,
    ) -> None:
        return None

    async def record_answers(
        self,
        application_id: int | None,
        questions: list[dict[str, Any]],
        answers: list[dict[str, Any] | None],
    ) -> None:
        return None

    async def request_human_input(self, state: dict[str, Any]) -> str:
        return "resume"

    async def is_stop_requested(self) -> bool:
        return False

    async def get_active_resume_and_prompt(
        self,
    ) -> tuple[str | None, str | None, str | None]:
        return None, None, None

    async def get_candidate_profile_dict(self) -> dict[str, Any]:
        return {}


_NOOP = NoOpHooks()
_current_hooks: ContextVar[AutomationHooks] = ContextVar("zozo_hooks", default=_NOOP)


def get_hooks() -> AutomationHooks:
    return _current_hooks.get()


def set_hooks(hooks: AutomationHooks | None) -> Any:
    return _current_hooks.set(hooks or _NOOP)
