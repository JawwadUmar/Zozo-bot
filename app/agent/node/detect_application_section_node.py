import asyncio
import logging
import time

from app.config.session_manager import browser_manager
from app.agent.state import ApplicationState

logger = logging.getLogger(__name__)

from app.config.selectors import SECTION_HEADINGS, APPLICATION_DIALOG, REVIEW_SUBMIT_BUTTON
from app.utils.locator import get_first_available_locator

async def detect_application_section_node(state: ApplicationState) -> dict:
    page = browser_manager.get_page(state.get("session_id", ""))
    deadline = time.monotonic() + 5
    while True:
        dialog = page.locator(APPLICATION_DIALOG).first
        root = dialog if await dialog.count() else page
        if await get_first_available_locator(root, REVIEW_SUBMIT_BUTTON, timeout=250):
            logger.info("Detected application section: review_application")
            return {
                "current_form_step": "review_application",
                "action_status": "section_detected",
                "work_experience_attempted": False,
                "work_experience_questions_signature": None,
                "error": None,
            }
        for section, heading in SECTION_HEADINGS.items():
            locator = root.get_by_text(heading, exact=True).first
            if await locator.count() and await locator.is_visible():
                logger.info("Detected application section: %s", section)
                result = {"current_form_step": section, "action_status": "section_detected", "error": None}
                if section != "work_experience":
                    result["work_experience_attempted"] = False
                    result["work_experience_questions_signature"] = None
                return result
        if time.monotonic() >= deadline:
            break
        await asyncio.sleep(0.2)
    logger.info("Application section is not yet supported")
    return {
        "current_form_step": "other",
        "action_status": "unsupported_section",
        "work_experience_attempted": False,
        "work_experience_questions_signature": None,
        "error": None,
    }
