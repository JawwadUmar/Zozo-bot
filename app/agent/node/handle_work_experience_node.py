import logging

from app.agent.state import ApplicationState
from app.config.selectors import (
    ADD_WORK_EXPERIENCE_BUTTON,
    ADDITIONAL_QUESTION_CONTROLS,
    APPLICATION_DIALOG,
    APPLICATION_SECTION_CONTAINER,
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


async def _has_work_experience_questions(root, heading) -> bool:
    """Return True when Work experience renders form questions instead of experience cards."""
    if await get_first_available_locator(root, ADD_WORK_EXPERIENCE_BUTTON, timeout=150) is not None:
        return False
    section = heading.locator(APPLICATION_SECTION_CONTAINER)
    if await section.count() != 1:
        return False
    return bool(await section.evaluate(r"""(container, selector) => {
        const visible = el => el && el.getClientRects().length &&
            getComputedStyle(el).visibility !== 'hidden' &&
            !el.closest('[hidden], [aria-hidden="true"]');
        if ([...container.querySelectorAll(selector)].some(el => visible(el) ||
            (['radio', 'checkbox'].includes(el.type) && visible(el.parentElement)))) {
            return true;
        }
        return [...container.querySelectorAll('[role="checkbox"]:not(input)')].some(visible);
    }""", ADDITIONAL_QUESTION_CONTROLS))


async def handle_work_experience_node(state: ApplicationState) -> dict[str, object]:
    """Handle Work experience cards, delete stuck entries, or delegate question forms."""
    page = browser_manager.get_page(state.get("session_id", ""))
    dialogs = page.locator(APPLICATION_DIALOG)
    root = dialogs.first if await dialogs.count() == 1 else page
    heading = root.get_by_text(SECTION_HEADINGS["work_experience"], exact=True).locator("visible=true").first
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

    if await _has_work_experience_questions(root, heading):
        logger.info("Detected Work experience questions; delegating to question answer flow")
        return {
            "action_status": "work_experience_questions_detected",
            "error": None,
        }

    logger.info("Verified Work experience section")
    return {
        "action_status": "work_experience_verified",
        "work_experience_attempted": True,
        "error": None,
    }
