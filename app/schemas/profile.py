from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CandidateSkillIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    years_exp: float | None = None
    proficiency: str | None = Field(default=None, max_length=40)
    source: str = "manual"


class CandidateSkillOut(CandidateSkillIn):
    id: int

    model_config = {"from_attributes": True}


class CandidateExperienceIn(BaseModel):
    company: str = Field(..., min_length=1, max_length=255)
    title: str = Field(..., min_length=1, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    start_date: str = Field(default="", max_length=32)
    end_date: str | None = Field(default=None, max_length=32)
    is_current: bool = False
    description: str = ""
    highlights_json: list[str] | None = None
    sort_order: int = 0
    source: str = "manual"


class CandidateExperienceOut(CandidateExperienceIn):
    id: int

    model_config = {"from_attributes": True}


class CandidateProjectIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    tech_stack_json: list[str] | None = None
    project_url: str | None = Field(default=None, max_length=512)
    repo_url: str | None = Field(default=None, max_length=512)
    sort_order: int = 0
    source: str = "manual"


class CandidateProjectOut(CandidateProjectIn):
    id: int

    model_config = {"from_attributes": True}


class CandidateEducationIn(BaseModel):
    institution: str = Field(..., min_length=1, max_length=255)
    degree: str = Field(default="", max_length=255)
    field_of_study: str | None = Field(default=None, max_length=255)
    start_year: int | None = None
    end_year: int | None = None
    grade: str | None = Field(default=None, max_length=40)
    source: str = "manual"


class CandidateEducationOut(CandidateEducationIn):
    id: int

    model_config = {"from_attributes": True}


class CandidateProfileOut(BaseModel):
    id: int
    label: str
    is_active: bool
    full_name: str
    email: str
    phone: str
    location: str
    headline: str
    summary: str
    linkedin_url: str
    github_url: str
    portfolio_url: str
    total_years_exp: float | None = None
    current_ctc: float | None = None
    expected_ctc: float | None = None
    ctc_currency: str
    ctc_period: str
    notice_period_days: int | None = None
    notice_period_label: str | None = None
    serving_notice: bool
    willing_to_relocate: bool
    open_to_shifts: bool
    work_authorization: str | None = None
    preferred_work_modes_json: list[str] | None = None
    preferred_locations_json: list[str] | None = None
    preferred_tech_stack_json: list[str] | None = None
    preferred_roles_json: list[str] | None = None
    skill_self_rating_default: int | None = None
    custom_qa_rules: str | None = None
    use_custom_prompt_override: bool
    custom_prompt_override: str | None = None
    field_sources_json: dict[str, str] | None = None
    updated_at: datetime
    skills: list[CandidateSkillOut] = Field(default_factory=list)
    experiences: list[CandidateExperienceOut] = Field(default_factory=list)
    projects: list[CandidateProjectOut] = Field(default_factory=list)
    educations: list[CandidateEducationOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class CandidateProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=255)
    headline: str | None = Field(default=None, max_length=500)
    summary: str | None = None
    linkedin_url: str | None = Field(default=None, max_length=512)
    github_url: str | None = Field(default=None, max_length=512)
    portfolio_url: str | None = Field(default=None, max_length=512)
    total_years_exp: float | None = None
    current_ctc: float | None = None
    expected_ctc: float | None = None
    ctc_currency: str | None = Field(default=None, max_length=10)
    ctc_period: str | None = Field(default=None, max_length=16)
    notice_period_days: int | None = None
    notice_period_label: str | None = Field(default=None, max_length=120)
    serving_notice: bool | None = None
    willing_to_relocate: bool | None = None
    open_to_shifts: bool | None = None
    work_authorization: str | None = Field(default=None, max_length=255)
    preferred_work_modes_json: list[str] | None = None
    preferred_locations_json: list[str] | None = None
    preferred_tech_stack_json: list[str] | None = None
    preferred_roles_json: list[str] | None = None
    skill_self_rating_default: int | None = Field(default=None, ge=1, le=10)
    custom_qa_rules: str | None = None
    use_custom_prompt_override: bool | None = None
    custom_prompt_override: str | None = None
    skills: list[CandidateSkillIn] | None = None
    experiences: list[CandidateExperienceIn] | None = None
    projects: list[CandidateProjectIn] | None = None
    educations: list[CandidateEducationIn] | None = None


class ResumeOut(BaseModel):
    id: int
    profile_id: int
    original_filename: str
    sha256_hash: str
    mime_type: str
    file_size_bytes: int
    parse_status: str
    parse_error: str | None = None
    llm_model_used: str | None = None
    is_active: bool
    uploaded_at: datetime
    has_extracted_text: bool = False

    model_config = {"from_attributes": True}


class ResumeParseDiffField(BaseModel):
    field: str
    label: str
    current_value: Any
    extracted_value: Any
    current_source: str | None = None
    recommended_apply: bool


class ResumeParsePreviewOut(BaseModel):
    resume_id: int
    parse_status: str
    llm_model_used: str | None = None
    warning: str | None = None
    scalar_diffs: list[ResumeParseDiffField] = Field(default_factory=list)
    extracted_skills_count: int = 0
    extracted_experiences_count: int = 0
    extracted_projects_count: int = 0
    extracted_educations_count: int = 0
    parsed_data: dict[str, Any] = Field(default_factory=dict)


class ResumeApplyParseRequest(BaseModel):
    selected_fields: list[str] = Field(default_factory=list)
    apply_skills: bool = True
    apply_experiences: bool = True
    apply_projects: bool = True
    apply_educations: bool = True


class PromptPreviewOut(BaseModel):
    prompt: str
    is_override: bool
