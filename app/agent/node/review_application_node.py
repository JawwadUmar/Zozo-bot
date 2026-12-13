import logging

from app.agent.state import ApplicationState
from app.config.selectors import (
    APPLICATION_DIALOG,
    APPLICATION_VALIDATION_ERRORS,
    FOLLOW_COMPANY_CHECKBOX,
    REVIEW_EDIT_BUTTONS,
    REVIEW_SUBMIT_BUTTON,
)
from app.config.session_manager import browser_manager
from app.utils.locator import get_first_available_locator

logger = logging.getLogger(__name__)


async def review_application_node(state: ApplicationState) -> dict:
    """Inspect the review page and prepare it for a human submission decision."""
    page = browser_manager.get_page(state.get("session_id", ""))
    dialog = page.locator(APPLICATION_DIALOG).first
    root = dialog if await dialog.count() else page
    submit = await get_first_available_locator(root, REVIEW_SUBMIT_BUTTON)
    if submit is None:
        raise RuntimeError("The review footer's Submit application button was not found.")

    follow = await get_first_available_locator(root, FOLLOW_COMPANY_CHECKBOX)
    if follow is None:
        raise RuntimeError("The Follow Company checkbox was not found on the review page.")
    if await follow.is_checked():
        await follow.uncheck()
    if await follow.is_checked():
        raise RuntimeError("The Follow Company checkbox could not be unchecked.")

    sections = await root.locator(REVIEW_EDIT_BUTTONS).evaluate_all("""buttons =>
        buttons.map(button => ({
            name: (button.getAttribute('aria-label') || '').replace(/^Edit\\s+/i, ''),
            details: button.parentElement?.parentElement?.innerText?.trim() || ''
        }))
    """)
    if not await submit.is_enabled():
        raise RuntimeError("Submit application is disabled on the review page.")
    if await root.locator(APPLICATION_VALIDATION_ERRORS).count():
        raise RuntimeError("The review page contains visible validation errors.")
    logger.info("Review page prepared with %d editable sections", len(sections))
    return {"review_details": {"sections": sections, "follow_company": False,
                               "submit_enabled": True},
            "application_status": "ready_for_review", "action_status": "review_ready", "error": None}
