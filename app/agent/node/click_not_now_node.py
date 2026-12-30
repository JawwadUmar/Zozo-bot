import logging

from app.agent.state import ApplicationState
from app.config.selectors import POST_APPLICATION_NOT_NOW_BUTTON
from app.config.session_manager import browser_manager
from app.utils.locator import get_first_available_locator

logger = logging.getLogger(__name__)
NOT_NOW_WAIT_TIMEOUT = 20000


async def click_not_now_node(state: ApplicationState) -> dict[str, object]:
    """Wait for the post-application modal and dismiss it by clicking 'Not now'."""
    page = browser_manager.get_page(state.get("session_id", ""))
    button = await get_first_available_locator(
        page, POST_APPLICATION_NOT_NOW_BUTTON, timeout=NOT_NOW_WAIT_TIMEOUT
    )
    if button is None:
        logger.warning("Post-application 'Not now' button did not appear within timeout; continuing.")
        return {"action_status": "not_now_not_found", "current_form_step": None,
                "work_experience_attempted": False, "work_experience_questions_signature": None, "error": None}
    await button.click()
    logger.info("Clicked Not now")
    try:
        await button.wait_for(state="hidden", timeout=5000)
    except Exception:
        pass
    return {"action_status": "not_now_clicked", "current_form_step": None,
            "work_experience_attempted": False, "work_experience_questions_signature": None, "error": None}