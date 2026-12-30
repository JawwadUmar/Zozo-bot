from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.config.settings import get_settings
from app.db.models import CandidateProfile

PROFILE_SECTION_HEADER = "Candidate Profile & Preferences:"

_BASE_INSTRUCTIONS = (
    "You answer LinkedIn application questions on behalf of the candidate. "
    "Use the supplied resume and candidate profile details below as the primary source "
    "for experience, employment, education, projects, skills, compensation, and notice period "
    "(prioritizing explicitly saved profile details if they differ from the uploaded resume text), "
    "and use previous answers for consistency. "
    "When asked for years of experience or durations, output a numeric value only "
    "(whole integer digits such as \"4\", with no words or units like \"years\" or \"yrs\"). "
    "Give concise, professional, and relevant answers that present the candidate favorably. "
    "Answer every question: if the resume or profile does not state a value, generate a realistic, "
    "favorable, market-appropriate answer consistent with the candidate's profile and the question's units. "
    "Never output placeholders such as \"unknown\", \"N/A\", \"not applicable\", \"none\", \"nil\", "
    "\"prefer not to say\", or \"decline\" in text or numeric fields. "
    "Strictly follow the control's expected_type, type, and constraints—even when the HTML input type is \"text\": "
    "for \"integer\" fields, return only a whole integer using digits (e.g. \"2\", \"0\", \"30\") with no decimals, "
    "plus signs, units, or words; for \"number\" fields (such as CTC, ECTC, LPA, compensation, or \"Enter numbers only\"), "
    "return only digits with an optional decimal point (e.g. \"6.5\", \"8\", \"15\") with no currency symbols, commas, units, or words. "
    "For choice questions return the exact option IDs supplied, selecting multiple only when appropriate. "
    "For free-text questions return the answer in text and respect character limits and field constraints."
)


def _clean_list(values: list[str] | None) -> list[str]:
    return [v.strip() for v in (values or []) if isinstance(v, str) and v.strip()]


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


class PromptCompilerService:
    """Compiles candidate profile details and preferences into `data/system_prompt.md`."""

    PROFILE_SECTION_HEADER = PROFILE_SECTION_HEADER

    @staticmethod
    def serialize_profile(profile: CandidateProfile) -> dict[str, Any]:
        """Return a JSON-serializable dict of all saved candidate profile details."""
        skills = [
            {
                "name": s.name.strip(),
                "category": s.category,
                "years_exp": _to_float(s.years_exp),
                "proficiency": s.proficiency,
            }
            for s in (profile.skills or [])
            if (s.name or "").strip()
        ]
        experiences = [
            {
                "company": e.company.strip(),
                "title": e.title.strip(),
                "location": e.location,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "is_current": bool(e.is_current),
                "description": e.description,
                "highlights": _clean_list(e.highlights_json),
            }
            for e in (profile.experiences or [])
            if (e.company or "").strip() or (e.title or "").strip()
        ]
        projects = [
            {
                "name": p.name.strip(),
                "description": p.description,
                "tech_stack": _clean_list(p.tech_stack_json),
                "project_url": p.project_url,
                "repo_url": p.repo_url,
            }
            for p in (profile.projects or [])
            if (p.name or "").strip()
        ]
        educations = [
            {
                "institution": ed.institution.strip(),
                "degree": ed.degree,
                "field_of_study": ed.field_of_study,
                "start_year": ed.start_year,
                "end_year": ed.end_year,
                "grade": ed.grade,
            }
            for ed in (profile.educations or [])
            if (ed.institution or "").strip()
            or (ed.degree or "").strip()
            or (ed.field_of_study or "").strip()
        ]

        return {
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "location": profile.location,
            "headline": profile.headline,
            "summary": profile.summary,
            "linkedin_url": profile.linkedin_url,
            "github_url": profile.github_url,
            "portfolio_url": profile.portfolio_url,
            "total_years_exp": _to_float(profile.total_years_exp),
            "current_ctc": _to_float(profile.current_ctc),
            "expected_ctc": _to_float(profile.expected_ctc),
            "ctc_currency": profile.ctc_currency,
            "ctc_period": profile.ctc_period,
            "notice_period_days": profile.notice_period_days,
            "notice_period_label": profile.notice_period_label,
            "serving_notice": bool(profile.serving_notice),
            "willing_to_relocate": bool(profile.willing_to_relocate),
            "open_to_shifts": bool(profile.open_to_shifts),
            "work_authorization": profile.work_authorization,
            "preferred_work_modes_json": _clean_list(profile.preferred_work_modes_json),
            "preferred_locations_json": _clean_list(profile.preferred_locations_json),
            "preferred_tech_stack_json": _clean_list(profile.preferred_tech_stack_json),
            "preferred_roles_json": _clean_list(profile.preferred_roles_json),
            "skill_self_rating_default": profile.skill_self_rating_default,
            "custom_qa_rules": profile.custom_qa_rules,
            "skills": skills,
            "experiences": experiences,
            "projects": projects,
            "educations": educations,
        }

    @staticmethod
    def compile_profile_sections(profile: CandidateProfile) -> str:
        """Format all saved candidate profile fields into prompt sections."""
        details: list[str] = []
        if (profile.full_name or "").strip():
            details.append(f"- Candidate Name: {profile.full_name.strip()}")
        if (profile.email or "").strip():
            details.append(f"- Email: {profile.email.strip()}")
        if (profile.phone or "").strip():
            details.append(f"- Phone: {profile.phone.strip()}")
        if (profile.location or "").strip():
            details.append(f"- Current Location: {profile.location.strip()}")
        if (profile.headline or "").strip():
            details.append(f"- Headline: {profile.headline.strip()}")
        if (profile.linkedin_url or "").strip():
            details.append(f"- LinkedIn URL: {profile.linkedin_url.strip()}")
        if (profile.github_url or "").strip():
            details.append(f"- GitHub URL: {profile.github_url.strip()}")
        if (profile.portfolio_url or "").strip():
            details.append(f"- Portfolio URL: {profile.portfolio_url.strip()}")
        if profile.total_years_exp is not None:
            details.append(f"- Total Years of Experience: {profile.total_years_exp}")

        notice_parts: list[str] = []
        notice_label = (profile.notice_period_label or "").strip()
        if notice_label:
            notice_parts.append(notice_label)
        if (
            profile.notice_period_days is not None
            and str(profile.notice_period_days) not in notice_label
        ):
            notice_parts.append(f"{profile.notice_period_days} days")
        if profile.serving_notice and "serving notice" not in notice_label.lower():
            notice_parts.append("currently serving notice period")
        if notice_parts:
            details.append(f"- Notice Period: {', '.join(notice_parts)}")

        if profile.current_ctc is not None:
            details.append(
                f"- Current Compensation: {profile.current_ctc} {profile.ctc_currency} ({profile.ctc_period})"
            )
        if profile.expected_ctc is not None:
            details.append(
                f"- Expected Compensation: {profile.expected_ctc} {profile.ctc_currency} ({profile.ctc_period})"
            )
        if (profile.work_authorization or "").strip():
            details.append(f"- Work Authorization: {profile.work_authorization.strip()}")
        details.append(f"- Willing to Relocate: {'Yes' if profile.willing_to_relocate else 'No'}")
        details.append(f"- Open to Shifts: {'Yes' if profile.open_to_shifts else 'No'}")

        preferred_locations = _clean_list(profile.preferred_locations_json)
        if preferred_locations:
            details.append(f"- Preferred Locations: {', '.join(preferred_locations)}")
        preferred_tech = _clean_list(profile.preferred_tech_stack_json)
        if preferred_tech:
            details.append(f"- Preferred Tech Stack: {', '.join(preferred_tech)}")
        preferred_roles = _clean_list(profile.preferred_roles_json)
        if preferred_roles:
            details.append(f"- Target Roles: {', '.join(preferred_roles)}")
        preferred_modes = _clean_list(profile.preferred_work_modes_json)
        if preferred_modes:
            details.append(f"- Preferred Work Modes: {', '.join(preferred_modes)}")
        if profile.skill_self_rating_default is not None:
            details.append(f"- Default Skill Self-Rating (1-10): {profile.skill_self_rating_default}")

        sections: list[str] = []
        if details:
            sections.append(f"{PROFILE_SECTION_HEADER}\n" + "\n".join(details))

        if (profile.summary or "").strip():
            sections.append("Summary:\n" + profile.summary.strip())

        skill_lines: list[str] = []
        for skill in profile.skills or []:
            name = (skill.name or "").strip()
            if not name:
                continue
            meta: list[str] = []
            if skill.years_exp is not None:
                meta.append(f"{skill.years_exp} yrs")
            if (skill.proficiency or "").strip():
                meta.append(skill.proficiency.strip())
            if (skill.category or "").strip():
                meta.append(skill.category.strip())
            skill_lines.append(f"- {name} ({', '.join(meta)})" if meta else f"- {name}")
        if skill_lines:
            sections.append("Skills:\n" + "\n".join(skill_lines))

        exp_lines: list[str] = []
        for exp in profile.experiences or []:
            title = (exp.title or "").strip()
            company = (exp.company or "").strip()
            if not title and not company:
                continue
            header = f"{title} at {company}" if (title and company) else (title or company)
            if (exp.location or "").strip():
                header += f" | {exp.location.strip()}"
            start = (exp.start_date or "").strip()
            end = "Present" if exp.is_current else (exp.end_date or "").strip()
            if start and end:
                header += f" ({start} - {end})"
            elif start or end:
                header += f" ({start or end})"
            entry_lines = [f"- {header}"]
            if (exp.description or "").strip():
                entry_lines.append(f"  {exp.description.strip()}")
            for highlight in _clean_list(exp.highlights_json):
                entry_lines.append(f"  - {highlight}")
            exp_lines.append("\n".join(entry_lines))
        if exp_lines:
            sections.append("Work Experience:\n" + "\n".join(exp_lines))

        project_lines: list[str] = []
        for proj in profile.projects or []:
            name = (proj.name or "").strip()
            if not name:
                continue
            header = name
            tech_stack = _clean_list(proj.tech_stack_json)
            if tech_stack:
                header += f" | Tech: {', '.join(tech_stack)}"
            entry_lines = [f"- {header}"]
            if (proj.description or "").strip():
                entry_lines.append(f"  {proj.description.strip()}")
            if (proj.project_url or "").strip():
                entry_lines.append(f"  Project URL: {proj.project_url.strip()}")
            if (proj.repo_url or "").strip():
                entry_lines.append(f"  Repo URL: {proj.repo_url.strip()}")
            project_lines.append("\n".join(entry_lines))
        if project_lines:
            sections.append("Projects:\n" + "\n".join(project_lines))

        edu_lines: list[str] = []
        for ed in profile.educations or []:
            institution = (ed.institution or "").strip()
            degree = (ed.degree or "").strip()
            field = (ed.field_of_study or "").strip()
            if not institution and not degree and not field:
                continue
            degree_part = f"{degree} in {field}" if (degree and field) else (degree or field)
            if degree_part and institution:
                header = f"{degree_part} - {institution}"
            else:
                header = degree_part or institution
            if ed.start_year is not None and ed.end_year is not None:
                header += f" ({ed.start_year}-{ed.end_year})"
            elif ed.end_year is not None or ed.start_year is not None:
                header += f" ({ed.end_year if ed.end_year is not None else ed.start_year})"
            if (ed.grade or "").strip():
                header += f" | Grade: {ed.grade.strip()}"
            edu_lines.append(f"- {header}")
        if edu_lines:
            sections.append("Education:\n" + "\n".join(edu_lines))

        return "\n\n".join(sections)

    @classmethod
    def compile_system_prompt(cls, profile: CandidateProfile) -> str:
        profile_sections = cls.compile_profile_sections(profile)
        if profile.use_custom_prompt_override and (profile.custom_prompt_override or "").strip():
            sections = [profile.custom_prompt_override.strip()]
            if profile_sections:
                sections.append(profile_sections)
            return "\n\n".join(sections).strip() + "\n"

        sections = [_BASE_INSTRUCTIONS]
        if profile_sections:
            sections.append(profile_sections)
        if (profile.custom_qa_rules or "").strip():
            sections.append("Additional Candidate Rules:\n" + profile.custom_qa_rules.strip())
        return "\n\n".join(sections).strip() + "\n"

    @classmethod
    def sync_system_prompt_file(
        cls, profile: CandidateProfile, *, target_path: Path | None = None
    ) -> Path:
        path = target_path or (get_settings().data_directory / "system_prompt.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        content = cls.compile_system_prompt(profile)
        tmp_path = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(tmp_path, path)
        return path
