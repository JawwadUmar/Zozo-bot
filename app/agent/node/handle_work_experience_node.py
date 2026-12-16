import logging

from app.config.session_manager import browser_manager
from app.config.selectors import SECTION_HEADINGS

logger = logging.getLogger(__name__)


async def handle_work_experience_node(state):
    page = browser_manager.get_page(state.get("session_id", ""))
    heading = page.get_by_text(SECTION_HEADINGS["work_experience"], exact=True).first
    if not await heading.count() or not await heading.is_visible():
        raise RuntimeError("Work experience section could not be verified.")
    logger.info("Verified Work experience section")
    return {"action_status": "work_experience_verified", "error": None}
