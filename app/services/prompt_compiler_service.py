from __future__ import annotations

import os
from pathlib import Path

from app.config.settings import get_settings
from app.db.models import CandidateProfile

_BASE_INSTRUCTIONS = (
    "You answer LinkedIn application questions on behalf of the candidate. "
    "Use the supplied resume and candidate profile preferences below as the primary source "
    "for experience, employment, education, projects, skills, compensation, and notice period, "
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


class PromptCompilerService:
    """Compiles candidate profile preferences into `data/system_prompt.md`."""

    @staticmethod
    def compile_system_prompt(profile: CandidateProfile) -> str:
        if profile.use_custom_prompt_override and (profile.custom_prompt_override or "").strip():
            return profile.custom_prompt_override.strip()

        details: list[str] = []
        if profile.full_name:
            details.append(f"- Candidate Name: {profile.full_name}")
        if profile.location:
            details.append(f"- Current Location: {profile.location}")
        if profile.total_years_exp is not None:
            details.append(f"- Total Years of Experience: {profile.total_years_exp}")
        if profile.notice_period_days is not None or profile.notice_period_label:
            notice_parts = []
            if profile.notice_period_label:
                notice_parts.append(profile.notice_period_label)
            if (
                profile.notice_period_days is not None
                and str(profile.notice_period_days) not in (profile.notice_period_label or "")
            ):
                notice_parts.append(f"{profile.notice_period_days} days")
            if profile.serving_notice:
                notice_parts.append("currently serving notice period")
            details.append(f"- Notice Period: {', '.join(notice_parts)}")
        if profile.current_ctc is not None:
            details.append(
                f"- Current Compensation: {profile.current_ctc} {profile.ctc_currency} ({profile.ctc_period})"
            )
        if profile.expected_ctc is not None:
            details.append(
                f"- Expected Compensation: {profile.expected_ctc} {profile.ctc_currency} ({profile.ctc_period})"
            )
        if profile.work_authorization:
            details.append(f"- Work Authorization: {profile.work_authorization}")
        details.append(f"- Willing to Relocate: {'Yes' if profile.willing_to_relocate else 'No'}")
        details.append(f"- Open to Shifts: {'Yes' if profile.open_to_shifts else 'No'}")
        if profile.preferred_tech_stack_json:
            details.append(f"- Preferred Tech Stack: {', '.join(profile.preferred_tech_stack_json)}")
        if profile.preferred_roles_json:
            details.append(f"- Target Roles: {', '.join(profile.preferred_roles_json)}")
        if profile.preferred_work_modes_json:
            details.append(f"- Preferred Work Modes: {', '.join(profile.preferred_work_modes_json)}")
        if profile.skill_self_rating_default is not None:
            details.append(f"- Default Skill Self-Rating (1-10): {profile.skill_self_rating_default}")

        sections = [_BASE_INSTRUCTIONS]
        if details:
            sections.append("Candidate Preferences & Defaults:\n" + "\n".join(details))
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
