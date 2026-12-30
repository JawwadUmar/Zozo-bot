import logging

from app.agent.hooks import get_hooks
from app.agent.state import ApplicationState

logger = logging.getLogger(__name__)


async def advance_job_node(state: ApplicationState) -> dict[str, object]:
    """Record the decision for the current card, check stop/cap limits, and advance index."""
    job = dict(state.get("current_job", {}))
    processed_jobs = list(state.get("processed_jobs", []))

    if job:
        job.setdefault("accepted", bool(state.get("should_apply", False)))
        job.setdefault("selected", False)
        processed_jobs.append(job)

    hooks = get_hooks()
    stop_requested = bool(state.get("stop_requested", False)) or await hooks.is_stop_requested()
    max_apps = state.get("max_applications")
    applied_count = int(state.get("applied_count", 0))
    if max_apps is not None and applied_count >= max_apps:
        logger.info("Reached max_applications cap (%d); stopping run.", max_apps)
        stop_requested = True

    next_index = state.get("current_card_index", 0) + 1
    logger.info("Advancing to card index %d (processed %d jobs)", next_index, len(processed_jobs))
    return {
        "processed_jobs": processed_jobs,
        "current_card_index": next_index,
        "current_job": {},
        "active_application_id": None,
        "should_apply": False,
        "stop_requested": stop_requested,
        "action_status": "run_stopping" if stop_requested else "job_advanced",
    }
