import logging

from app.agent.state import ApplicationState
from app.config.selectors import NEXT_OR_REVIEW_BUTTON
from app.config.selectors import SECTION_HEADINGS, APPLICATION_DIALOG
from app.config.session_manager import browser_manager
from app.utils.locator import get_first_available_locator, get_locator_label

logger = logging.getLogger(__name__)


async def click_next_node(state: ApplicationState) -> dict[str, object]:
    """Advance from the current section and wait for it to change."""
    try:
        page = browser_manager.get_page(state.get("session_id", ""))
        button = await get_first_available_locator(page, NEXT_OR_REVIEW_BUTTON)
        if button is None:
            raise RuntimeError("Next or Review button was not found.")
        button_label = await get_locator_label(button, default="Next")
        dialog = page.locator(APPLICATION_DIALOG).first
        has_dialog = await dialog.count() > 0
        await button.click()
        logger.info("Clicked %s", button_label)
        if has_dialog:
            await dialog.wait_for(state="visible", timeout=15000)
        return {"action_status": "next_section_loaded", "current_form_step": "next_section", "error": None}
    except Exception as exc:
        logger.warning("Could not advance application section: %s", exc)
        return {"action_status": "next_section_failed", "error": str(exc)}
