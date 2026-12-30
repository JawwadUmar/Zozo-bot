import logging

from app.agent.state import ApplicationState
from app.config.session_manager import browser_manager
from app.config.selectors import SECTION_HEADINGS, RESUME_SELECTION_CONTAINER, SELECTED_RESUME

logger = logging.getLogger(__name__)


async def handle_resume_section_node(state: ApplicationState) -> dict:
    """Verify the existing selection without changing it."""
    page = browser_manager.get_page(state.get("session_id", ""))
    header = page.get_by_text(SECTION_HEADINGS["resume"], exact=True).first
    section = header.locator(RESUME_SELECTION_CONTAINER)
    selected = section.locator(SELECTED_RESUME)
    if await selected.count() != 1:
        raise RuntimeError("A selected resume could not be verified.")
    logger.info("Verified selected resume")
    return {"action_status": "resume_verified", "error": None}
