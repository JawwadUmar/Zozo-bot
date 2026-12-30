import asyncio
import logging
import re

from playwright.async_api import Page

from app.agent.state import ApplicationState
from app.config.excluded_job import excluded_company_keywords
from app.config.selectors import (
    JOB_DETAILS_COMPANY,
    JOB_DETAILS_CONTAINER,
    JOB_DETAILS_DESCRIPTION,
    JOB_DETAILS_TITLE,
)
from app.config.session_manager import browser_manager
from app.utils.locator import _make_locator

logger = logging.getLogger(__name__)

_JOB_ID_PATTERN = re.compile(r"/jobs/view/(\d+)")
_EXTRACT_DESCRIPTION_JS = """
(el) => {
    const clone = el.cloneNode(true);
    clone.querySelectorAll('[data-testid="expandable-text-button"], button').forEach((b) => b.remove());
    clone.querySelectorAll('br').forEach((br) => br.replaceWith('\\n'));
    const hasBlockChildren = Boolean(clone.querySelector(':scope > p, :scope > li, :scope > div'));
    const normalize = (value) => (value || '').replace(/[\\u2028\\u2029]/g, '\\n').trim();
    if (hasBlockChildren) {
        return Array.from(clone.children)
            .map((child) => normalize(child.textContent))
            .filter(Boolean)
            .join('\\n');
    }
    return normalize(clone.textContent);
}
"""


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _extract_job_id(href: str) -> str:
    match = _JOB_ID_PATTERN.search(href)
    return match.group(1) if match else href


def _clean_company_aria_label(label: str) -> str:
    cleaned = label.strip()
    if cleaned.lower().startswith("company,"):
        cleaned = cleaned[len("company,"):].strip()
    return cleaned.rstrip(".").strip()


def _is_excluded_company(company_name: str) -> bool:
    if not company_name:
        return False
    normalized = company_name.lower()
    return any(
        company.strip() and company.lower() in normalized
        for company in excluded_company_keywords
    )


async def _first_text(page: Page, selectors: list[str]) -> str:
    for selector in selectors:
        locator = _make_locator(page, selector)
        try:
            if await locator.count() == 0:
                continue
            text = _normalize_text(await locator.first.inner_text(timeout=2000))
            if text:
                return text
        except Exception:
            continue
    return ""


async def _first_attr(page: Page, selectors: list[str], attr: str) -> str:
    for selector in selectors:
        locator = _make_locator(page, selector)
        try:
            if await locator.count() == 0:
                continue
            value = (await locator.first.get_attribute(attr, timeout=2000)) or ""
            if value:
                return value
        except Exception:
            continue
    return ""


async def _extract_description(page: Page) -> str:
    for selector in JOB_DETAILS_DESCRIPTION:
        locator = _make_locator(page, selector)
        try:
            if await locator.count() == 0:
                continue
            text = await locator.first.evaluate(_EXTRACT_DESCRIPTION_JS, timeout=2000)
            if isinstance(text, str) and text.strip():
                return text.strip()
        except Exception:
            continue
    return ""


async def extract_job_details(page: Page) -> dict[str, str]:
    """Extract job title, company name, and job description from the details pane."""
    if await page.locator(JOB_DETAILS_CONTAINER).count() == 0:
        return {"title": "", "company_name": "", "description": ""}

    title = await _first_text(page, JOB_DETAILS_TITLE)
    company_name = await _first_text(page, JOB_DETAILS_COMPANY)
    if not company_name:
        aria_label = await _first_attr(
            page,
            ['div[data-testid="lazy-column"] a[aria-label^="Company, "]'],
            "aria-label",
        )
        company_name = _clean_company_aria_label(aria_label)

    description = await _extract_description(page)
    return {
        "title": title,
        "company_name": company_name,
        "description": description,
    }


async def _ensure_job_details_loaded(
    page: Page,
    job: dict[str, object],
    *,
    timeout: float = 5.0,
) -> None:
    """Click the card if present and wait briefly for its details pane to update."""
    selector = job.get("selector")
    if not selector:
        return

    card = page.locator(str(selector))
    if await card.count() == 0:
        return

    prev_href = await _first_attr(page, JOB_DETAILS_TITLE, "href")
    prev_job_id = _extract_job_id(prev_href)
    prev_title = _normalize_text(await _first_text(page, JOB_DETAILS_TITLE))
    target_title = _normalize_text(str(job.get("title", "")))

    await card.first.scroll_into_view_if_needed()
    await card.first.click()

    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await page.locator(JOB_DETAILS_CONTAINER).count() > 0:
            curr_href = await _first_attr(page, JOB_DETAILS_TITLE, "href")
            curr_job_id = _extract_job_id(curr_href)
            curr_title = _normalize_text(await _first_text(page, JOB_DETAILS_TITLE))
            if curr_job_id and curr_job_id != prev_job_id:
                return
            if not prev_job_id and curr_title and (not target_title or curr_title == target_title):
                return
            if target_title and target_title != prev_title and curr_title == target_title:
                return
        await asyncio.sleep(0.15)


def evaluate_job(
    *,
    title: str,
    location: str,
    posting_time: str,
    company_name: str = "",
    description: str = "",
) -> bool:
    """Return whether a job should be selected.

    Skips jobs whose company name matches an entry in excluded_company_keywords.
    """
    _ = (location, posting_time, description)
    if _is_excluded_company(company_name):
        logger.info(
            "Skipping job '%s' because company is in the exclusion list: %s",
            title,
            company_name,
        )
        return False
    return True


async def should_apply_node(state: ApplicationState) -> dict[str, object]:
    jobs = state.get("current_page_jobs", [])
    index = state.get("current_card_index", 0)

    if index < 0 or index >= len(jobs):
        return {
            "current_job": {},
            "should_apply": False,
            "action_status": "job_list_exhausted",
        }

    job = dict(jobs[index])
    company_name = str(job.get("company_name", ""))
    description = str(job.get("description", ""))

    session_id = state.get("session_id")
    if session_id:
        page: Page = browser_manager.get_page(session_id)
        await _ensure_job_details_loaded(page, job)
        details = await extract_job_details(page)
        if details["company_name"]:
            company_name = details["company_name"]
        if details["description"]:
            description = details["description"]
        if not job.get("title") and details["title"]:
            job["title"] = details["title"]

    job["company_name"] = company_name
    job["description"] = description

    decision = evaluate_job(
        title=str(job.get("title", "")),
        location=str(job.get("location", "")),
        posting_time=str(job.get("posting_time", "")),
        company_name=company_name,
        description=description,
    )
    job["accepted"] = decision
    logger.info(
        "Evaluated job '%s' at '%s': %s",
        job.get("title", ""),
        company_name,
        "apply" if decision else "skip",
    )

    return {
        "current_job": job,
        "current_company": company_name or None,
        "should_apply": decision,
        "action_status": "job_accepted" if decision else "job_skipped",
    }
