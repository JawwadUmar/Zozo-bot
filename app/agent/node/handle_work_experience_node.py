import logging

from app.agent.state import ApplicationState
from app.config.selectors import (
    DELETE_EXPERIENCE_BUTTON,
    REMOVE_EXPERIENCE_CONFIRM_BUTTON,
    SECTION_HEADINGS,
)
from app.config.session_manager import browser_manager
from app.utils.locator import get_first_available_locator

logger = logging.getLogger(__name__)
DELETE_EXPERIENCE_INITIAL_TIMEOUT = 250
DELETE_EXPERIENCE_RETRY_TIMEOUT = 2000
REMOVE_CONFIRM_TIMEOUT = 5000


async def handle_work_experience_node(state: ApplicationState) -> dict[str, object]:
    """Verify Work experience and delete an incomplete entry if stuck after Next."""
    page = browser_manager.get_page(state.get("session_id", ""))
    heading = page.get_by_text(SECTION_HEADINGS["work_experience"], exact=True).first
    if not await heading.count() or not await heading.is_visible():
        raise RuntimeError("Work experience section could not be verified.")

    attempted = bool(state.get("work_experience_attempted", False))
    timeout = DELETE_EXPERIENCE_RETRY_TIMEOUT if attempted else DELETE_EXPERIENCE_INITIAL_TIMEOUT
    delete_button = await get_first_available_locator(
        page, DELETE_EXPERIENCE_BUTTON, timeout=timeout
    )
    if delete_button is not None:
        await delete_button.click()
        logger.info("Clicked Delete experience")
        remove_button = await get_first_available_locator(
            page, REMOVE_EXPERIENCE_CONFIRM_BUTTON, timeout=REMOVE_CONFIRM_TIMEOUT
        )
        if remove_button is None:
            raise RuntimeError(
                "Confirmation 'Remove' button did not appear after clicking Delete experience."
            )
        await remove_button.click()
        logger.info("Clicked Remove")
        try:
            await remove_button.wait_for(state="hidden", timeout=REMOVE_CONFIRM_TIMEOUT)
        except Exception:
            pass
        return {
            "action_status": "work_experience_deleted",
            "work_experience_attempted": True,
            "error": None,
        }

    if attempted:
        raise RuntimeError(
            "Work experience section did not advance and no 'Delete experience' button was found."
        )

    logger.info("Verified Work experience section")
    return {
        "action_status": "work_experience_verified",
        "work_experience_attempted": True,
        "error": None,
    }
