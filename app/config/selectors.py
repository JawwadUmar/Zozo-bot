"""
Centralized Playwright Selectors for Zozo-bot
==============================================
Selectors used by the LangGraph workflow, grouped by UI element/action.

Usage:
    from app.config.selectors import EASY_APPLY_BUTTON
    from app.utils.locator import get_first_available_locator

    locator = await get_first_available_locator(page, EASY_APPLY_BUTTON)
"""

# ==============================================================================
# LOGIN PAGE
# ==============================================================================

LOGIN_EMAIL_INPUT = ["get_by_label:Email or phone"]
LOGIN_PASSWORD_INPUT = ["get_by_label:Password"]
LOGIN_SUBMIT_BUTTON = ["get_by_role:button:Sign in"]
LOGIN_SUCCESS_URL_PATTERN = ["**/feed/**"]

# ==============================================================================
# JOB SEARCH RESULTS PAGE
# ==============================================================================

JOB_CARD_SELECTOR = 'div[role="button"][componentkey^="job-card-component-ref-"]'
JOB_CARD_CONTAINER = [".job-card-container", JOB_CARD_SELECTOR]

JOB_NEXT_PAGE_BUTTON = 'button[data-testid="pagination-controls-next-button-visible"]'
JOB_CURRENT_PAGE_BUTTON = 'ul[data-testid="pagination-controls-list"] button[aria-current="true"]'

# ==============================================================================
# EASY APPLY BUTTON
# ==============================================================================

EASY_APPLY_BUTTON = [
    "button[aria-label*='Easy Apply']:visible",
    ".jobs-apply-button:visible",
]

# ==============================================================================
# FORM NAVIGATION BUTTONS
# ==============================================================================

NEXT_STEP_BUTTON = ["footer button:has-text('Next'):visible", "button[aria-label='Continue to next step']:visible"]
REVIEW_APPLICATION_BUTTON = ["footer button:has-text('Review'):visible", "button[aria-label='Review your application']:visible"]
NEXT_OR_REVIEW_BUTTON = NEXT_STEP_BUTTON + REVIEW_APPLICATION_BUTTON

FOLLOW_COMPANY_CHECKBOX = [
    "input#follow-company-checkbox",
    "input[type='checkbox'][aria-label^='Follow ' i]",
    "xpath=.//input[@type='checkbox' and ancestor::div[3]//p[starts-with(normalize-space(.), 'Follow ')]]",
]

# ==============================================================================
# FORM SECTION HEADERS
# ==============================================================================

CONTACT_INFO_HEADER = ["p:text-is('Contact info'):visible","h3:has-text('Contact info'):visible", "h3:has-text('Contact info')"]

RESUME_SECTION_TEXT = [
    "p:text-is('Resume*'):visible",
    "span:has-text('Be sure to include an updated resume'):visible",
    "span:has-text('Be sure to include an updated resume')",
]

ADDITIONAL_QUESTIONS_HEADER = ["p:text-is('Additional Questions'):visible","h3:has-text('Additional Questions'):visible", "h3:has-text('Additional Questions')"]

WORK_EXPERIENCE_HEADER = ["p:text-is('Work experience'):visible","h3:has-text('Work experience'):visible", "h3:has-text('Work experience')"]

# ==============================================================================
# JOB DETAILS PANE
# ==============================================================================

JOB_DETAILS_CONTAINER = 'div[data-testid="lazy-column"]'
JOB_DETAILS_TITLE = [
    'div[data-testid="lazy-column"] a[href*="/jobs/view/"]',
]
JOB_DETAILS_COMPANY = [
    'div[data-testid="lazy-column"] a[aria-label^="Company, "] p span',
    'div[data-testid="lazy-column"] a[aria-label^="Company, "]',
    'div[data-testid="lazy-column"] a[href*="/company/"] p span',
]
JOB_DETAILS_DESCRIPTION = [
    "xpath=//div[@data-testid='lazy-column']//h2[normalize-space(.)='About the job']/ancestor::div[.//*[@data-testid='expandable-text-box']][1]//*[@data-testid='expandable-text-box']",
]

# ==============================================================================
# EASY APPLY SECTION SELECTORS
# ==============================================================================

APPLICATION_DIALOG = "[role='dialog']:visible"
APPLICATION_SECTION_CONTAINER = "xpath=ancestor::div[.//input or .//select or .//textarea or .//*[@role='checkbox']][1]"
RESUME_SELECTION_CONTAINER = "xpath=ancestor::div[.//input[@type='radio']][1]"
SELECTED_RESUME = "input[type='radio']:checked"
ADDITIONAL_QUESTION_CONTROLS = (
    "input:not([type=hidden]):not([type=button]):not([type=submit]):not([type=reset]):not([type=image]), "
    "select, textarea"
)
REVIEW_SUBMIT_BUTTON = ["footer button:has-text('Submit application'):visible", "footer button[aria-label='Submit application']:visible"]
POST_APPLICATION_NOT_NOW_BUTTON = [
    "div.artdeco-modal button:has-text('Not now'):visible",
    "[role='dialog'] button:has-text('Not now'):visible",
    "button:has-text('Not now'):visible",
]
DELETE_EXPERIENCE_BUTTON = ["get_by_role:button:Delete experience"]
REMOVE_EXPERIENCE_CONFIRM_BUTTON = ["get_by_role:button:Remove"]
ADD_WORK_EXPERIENCE_BUTTON = ["get_by_role:button:Add work experience"]
REVIEW_EDIT_BUTTONS = "button[aria-label^='Edit ' i]"
APPLICATION_VALIDATION_ERRORS = "[aria-invalid='true']:visible, [role='alert']:visible"
APPLICATION_READY_INDICATORS = ["[role='dialog']:visible footer button:visible", "footer button:has-text('Submit application'):visible"] + CONTACT_INFO_HEADER + RESUME_SECTION_TEXT + ADDITIONAL_QUESTIONS_HEADER + WORK_EXPERIENCE_HEADER
SECTION_HEADINGS = {"contact_info": "Contact info", "resume": "Resume",
                    "additional_questions": "Additional Questions", "work_experience": "Work experience"}
