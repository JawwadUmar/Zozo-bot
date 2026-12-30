from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config.settings import get_settings
from app.db.models import (
    CandidateEducation,
    CandidateExperience,
    CandidateProfile,
    CandidateProject,
    CandidateSkill,
)
from app.services.prompt_compiler_service import PromptCompilerService

_SCALAR_FIELDS = {
    "full_name",
    "email",
    "phone",
    "location",
    "headline",
    "summary",
    "linkedin_url",
    "github_url",
    "portfolio_url",
    "total_years_exp",
    "current_ctc",
    "expected_ctc",
    "ctc_currency",
    "ctc_period",
    "notice_period_days",
    "notice_period_label",
    "serving_notice",
    "willing_to_relocate",
    "open_to_shifts",
    "work_authorization",
    "preferred_work_modes_json",
    "preferred_locations_json",
    "preferred_tech_stack_json",
    "preferred_roles_json",
    "skill_self_rating_default",
    "custom_qa_rules",
    "use_custom_prompt_override",
    "custom_prompt_override",
}


class ProfileService:
    """Manages candidate profiles, manual preferences, and prompt compilation."""

    @staticmethod
    def get_or_create_active_profile(session: Session) -> CandidateProfile:
        stmt = (
            select(CandidateProfile)
            .where(CandidateProfile.is_active.is_(True))
            .options(
                selectinload(CandidateProfile.skills),
                selectinload(CandidateProfile.experiences),
                selectinload(CandidateProfile.projects),
                selectinload(CandidateProfile.educations),
            )
        )
        profile = session.scalar(stmt)
        if profile is not None:
            return profile

        settings = get_settings()
        profile = CandidateProfile(
            label="Default Profile",
            is_active=True,
            email=settings.linkedin_email or "",
            phone=settings.phone_number or "",
            summary="",
            field_sources_json={},
        )
        session.add(profile)
        session.commit()
        return ProfileService.get_or_create_active_profile(session)

    @classmethod
    def update_profile(
        cls,
        session: Session,
        payload: dict[str, Any],
        *,
        sync_prompt: bool = True,
    ) -> CandidateProfile:
        profile = cls.get_or_create_active_profile(session)
        sources = dict(profile.field_sources_json or {})

        for key in _SCALAR_FIELDS:
            if key in payload:
                new_val = payload[key]
                old_val = getattr(profile, key)
                if new_val != old_val:
                    setattr(profile, key, new_val)
                    sources[key] = "manual"

        profile.field_sources_json = sources

        if "skills" in payload and payload["skills"] is not None:
            profile.skills.clear()
            session.flush()
            seen: set[str] = set()
            for item in payload["skills"]:
                name = item["name"].strip()
                if not name or name.lower() in seen:
                    continue
                seen.add(name.lower())
                profile.skills.append(
                    CandidateSkill(
                        name=name,
                        category=item.get("category"),
                        years_exp=item.get("years_exp"),
                        proficiency=item.get("proficiency"),
                        source=item.get("source") or "manual",
                    )
                )

        if "experiences" in payload and payload["experiences"] is not None:
            profile.experiences.clear()
            session.flush()
            for idx, item in enumerate(payload["experiences"]):
                profile.experiences.append(
                    CandidateExperience(
                        company=item["company"].strip(),
                        title=item["title"].strip(),
                        location=item.get("location"),
                        start_date=item.get("start_date", ""),
                        end_date=item.get("end_date"),
                        is_current=bool(item.get("is_current", False)),
                        description=item.get("description", ""),
                        highlights_json=item.get("highlights_json"),
                        sort_order=item.get("sort_order", idx),
                        source=item.get("source") or "manual",
                    )
                )

        if "projects" in payload and payload["projects"] is not None:
            profile.projects.clear()
            session.flush()
            for idx, item in enumerate(payload["projects"]):
                profile.projects.append(
                    CandidateProject(
                        name=item["name"].strip(),
                        description=item.get("description", ""),
                        tech_stack_json=item.get("tech_stack_json"),
                        project_url=item.get("project_url"),
                        repo_url=item.get("repo_url"),
                        sort_order=item.get("sort_order", idx),
                        source=item.get("source") or "manual",
                    )
                )

        if "educations" in payload and payload["educations"] is not None:
            profile.educations.clear()
            session.flush()
            for item in payload["educations"]:
                profile.educations.append(
                    CandidateEducation(
                        institution=item["institution"].strip(),
                        degree=item.get("degree", ""),
                        field_of_study=item.get("field_of_study"),
                        start_year=item.get("start_year"),
                        end_year=item.get("end_year"),
                        grade=item.get("grade"),
                        source=item.get("source") or "manual",
                    )
                )

        session.commit()
        if sync_prompt:
            try:
                PromptCompilerService.sync_system_prompt_file(profile)
            except Exception:
                pass
        return cls.get_or_create_active_profile(session)
