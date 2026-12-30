import json
import logging

from app.agent.hooks import get_hooks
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


async def _uncheck_follow_company(root) -> bool:
    """Best-effort uncheck of the Follow Company checkbox; returns final checked state."""
    follow = await get_first_available_locator(root, FOLLOW_COMPANY_CHECKBOX, timeout=1500, state="attached")
    if follow is None:
        logger.info("Follow Company checkbox was not found on the review page; continuing.")
        return False
    try:
        if not await follow.is_checked():
            return False
        dom_id = await follow.get_attribute("id")
        if dom_id:
            label = root.locator(f"label[for={json.dumps(dom_id, ensure_ascii=False)}]").locator("visible=true")
            if await label.count() == 1:
                try:
                    await label.click(timeout=2000)
                    logger.info("Clicked Follow Company checkbox to uncheck")
                except Exception:
                    pass
        if await follow.is_checked():
            for force in (False, True):
                try:
                    await follow.uncheck(force=force, timeout=2000)
                    if not await follow.is_checked():
                        logger.info("Unchecked Follow Company checkbox")
                        break
                except Exception:
                    pass
        checked = await follow.is_checked()
        if checked:
            logger.warning("Follow Company checkbox could not be unchecked; continuing.")
        return checked
    except Exception as exc:
        logger.warning("Unable to uncheck Follow Company checkbox (%s); continuing.", exc)
        try:
            return await follow.is_checked()
        except Exception:
            return True


async def review_application_node(state: ApplicationState) -> dict:
    """Inspect the review page and submit (or stop cleanly in dry-run mode)."""
    page = browser_manager.get_page(state.get("session_id", ""))
    dialog = page.locator(APPLICATION_DIALOG).first
    root = dialog if await dialog.count() else page
    submit = await get_first_available_locator(root, REVIEW_SUBMIT_BUTTON)
    if submit is None:
        raise RuntimeError("The review footer's Submit application button was not found.")

    follow_company = await _uncheck_follow_company(root)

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

    job = dict(state.get("current_job", {}))
    if state.get("is_dry_run", False):
        if job:
            job["application_status"] = "manual_review"
        await get_hooks().record_job_status(
            state.get("active_application_id"),
            "manual_review",
            follow_company=follow_company,
            note="Dry-run mode: stopped before Submit application",
        )
        logger.info("Dry-run mode active: skipped clicking Submit application (%d sections)", len(sections))
        return {
            "review_details": {
                "sections": sections,
                "follow_company": follow_company,
                "submit_enabled": True,
                "submitted": False,
            },
            "current_job": job,
            "application_status": "manual_review",
            "action_status": "review_ready",
            "error": None,
        }

    await submit.click()
    logger.info("Clicked Submit application")
    if job:
        job["application_status"] = "submitted"
    await get_hooks().record_job_status(
        state.get("active_application_id"),
        "submitted",
        follow_company=follow_company,
    )
    logger.info("Submitted application with %d editable sections", len(sections))
    return {
        "review_details": {
            "sections": sections,
            "follow_company": follow_company,
            "submit_enabled": True,
            "submitted": True,
        },
        "current_job": job,
        "applied_count": state.get("applied_count", 0) + 1,
        "application_status": "submitted",
        "action_status": "application_submitted",
        "error": None,
    }
