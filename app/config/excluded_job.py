import logging

logger = logging.getLogger(__name__)

DEFAULT_EXCLUDED_JOB_TITLE_KEYWORDS = [
    "Wordpress",
    "Internship",
    "Intern",
    "Web Developer",
    "Mobile App Developer",
    "Security Engineer",
    "Guidewire Digital Developer",
    "Guidewire",
    "Test Automation Engineer",
    "Shopify Developer",
    "Web Engineer",
    "ServiceNow Developer",
    "Mainframe Developer",
    "Frontend",
    "Front-end",
    "Salesforce Developer",
    "MDM Developer",
    ".Net",
    "Unity Developer",
    "Junior",
    "ORMB Developer",
    "Shopify",
    "Expert Windows Driver Engineer",
    "PHP",
    "Linux",
    "Embedded Software Engineer",
    "Embedded",
    "Automation",
]

DEFAULT_EXCLUDED_COMPANY_KEYWORDS = [
    "Tata Consultancy Services",
    "People Prime Worldwide",
    "Lala Company",
]

# Backwards-compatible aliases
excluded_job_title_keywords = DEFAULT_EXCLUDED_JOB_TITLE_KEYWORDS
excluded_company_keywords = DEFAULT_EXCLUDED_COMPANY_KEYWORDS


def _load_db_exclusions() -> tuple[list[str], list[str]] | None:
    """Attempt to read active exclusion rules from MySQL; return None if unavailable."""
    try:
        from sqlalchemy import select
        from app.db.enums import FilterRuleType
        from app.db.models import FilterRule
        from app.db.session import get_session_factory

        factory = get_session_factory()
        with factory() as session:
            rows = session.scalars(
                select(FilterRule).where(
                    FilterRule.is_active.is_(True),
                    FilterRule.rule_type.in_(
                        [
                            FilterRuleType.EXCLUDED_COMPANY.value,
                            FilterRuleType.EXCLUDED_TITLE_KEYWORD.value,
                        ]
                    ),
                )
            ).all()
            if not rows:
                return None
            companies = [
                r.pattern for r in rows if r.rule_type == FilterRuleType.EXCLUDED_COMPANY.value
            ]
            titles = [
                r.pattern for r in rows if r.rule_type == FilterRuleType.EXCLUDED_TITLE_KEYWORD.value
            ]
            return companies, titles
    except Exception:
        return None


def isExcludedJob(job_title: str, company_name: str) -> bool:
    """Check whether a job is excluded by company or title keywords.

    Reads active rules from the database when available and falls back to the
    built-in default lists for standalone/offline unit tests.
    """
    db_rules = _load_db_exclusions()
    companies, titles = (
        db_rules if db_rules is not None else (excluded_company_keywords, excluded_job_title_keywords)
    )

    for company in companies:
        if company.lower() in company_name.lower():
            logger.info(
                "Skipping job because company is in the exclusion list: %s",
                company_name,
            )
            return True

    for keyword in titles:
        if keyword.lower() in job_title.lower():
            logger.info(
                "Skipping job because job title contains an excluded keyword: %s",
                job_title,
            )
            return True

    return False
