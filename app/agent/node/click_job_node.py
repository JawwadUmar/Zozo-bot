import logging

from playwright.async_api import Page

from app.agent.state import ApplicationState
from app.config.session_manager import browser_manager
from app.utils.human import human_delay

logger = logging.getLogger(__name__)


async def click_job_node(state: ApplicationState) -> dict[str, object]:
    """Select the accepted job card so LinkedIn opens its details pane."""
    session_id = state.get("session_id")
    job = dict(state.get("current_job", {}))
    selector = job.get("selector")
    if not session_id or not selector:
        job["selected"] = False
        return {
            "current_job": job,
            "action_status": "job_selection_failed",
            "error": "Cannot select job: session or card selector is missing.",
        }

    try:
        page: Page = browser_manager.get_page(session_id)
        card = page.locator(str(selector))
        if await card.count() == 0:
            raise RuntimeError("The job card is no longer present on the page.")

        await card.click()
        logger.info("Clicked job card: %s", job.get("title") or "unknown")
        await human_delay(1, 2)
        job["selected"] = True

        return {"current_job": job, "action_status": "job_selected"}
    except Exception as exc:
        logger.warning("Could not select job card: %s", exc)
        job["selected"] = False
        return {
            "current_job": job,
            "action_status": "job_selection_failed",
            "error": f"Could not select job card: {exc}",
        }
