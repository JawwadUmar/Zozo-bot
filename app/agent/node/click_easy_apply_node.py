import logging
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from app.agent.hooks import get_hooks
from app.agent.state import ApplicationState
from app.config.selectors import APPLICATION_READY_INDICATORS, EASY_APPLY_BUTTON
from app.config.session_manager import browser_manager
from app.utils.locator import get_first_available_locator

logger = logging.getLogger(__name__)


async def click_easy_apply_node(state: ApplicationState) -> dict[str, object]:
    """Open Easy Apply and wait for an application section to appear."""
    try:
        page = browser_manager.get_page(state.get("session_id", ""))
        button = page.locator(", ".join(EASY_APPLY_BUTTON)).first
        try:
            await button.wait_for(state="visible", timeout=15000)
        except PlaywrightTimeoutError:
            job = dict(state.get("current_job", {}))
            job["application_status"] = "easy_apply_unavailable"
            await get_hooks().record_job_status(
                state.get("active_application_id"),
                "skipped",
                skip_reason="easy_apply_unavailable",
            )
            logger.info("Easy Apply is unavailable; moving to the next job")
            return {"current_job": job, "action_status": "easy_apply_unavailable",
                    "application_status": "skipped", "current_form_step": None, "error": None}
        await button.click()
        logger.info("Clicked Easy Apply")
        form = await get_first_available_locator(page, APPLICATION_READY_INDICATORS, timeout=15000)
        if form is None:
            raise RuntimeError("Easy Apply form did not load.")
        await get_hooks().record_job_status(
            state.get("active_application_id"),
            "in_progress",
        )
        logger.info("Easy Apply form loaded")
        return {"action_status": "easy_apply_opened", "application_status": "in_progress",
                "current_form_step": None, "contact_info_fields": [],
                "work_experience_attempted": False, "work_experience_questions_signature": None, "error": None}
    except Exception as exc:
        logger.warning("Could not open Easy Apply: %s", exc)
        return {"action_status": "easy_apply_failed", "application_status": "failed",
                "contact_info_fields": [], "error": str(exc)}
