from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class ApplicationAnswerOut(BaseModel):
    id: int
    question_text: str
    field_type: str
    expected_type: str | None = None
    required: bool
    answer_text: str | None = None
    selected_options_json: list[str] | None = None
    source: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ApplicationStatusHistoryOut(BaseModel):
    id: int
    from_status: str | None = None
    to_status: str
    changed_by: str
    note: str | None = None
    changed_at: datetime

    model_config = {"from_attributes": True}


class ApplicationListItem(BaseModel):
    id: int
    bot_run_id: int | None = None
    company_id: int | None = None
    linkedin_job_id: str | None = None
    job_title: str
    company_name_raw: str
    job_url: str | None = None
    location: str | None = None
    posting_time_raw: str | None = None
    source: str
    status: str
    skip_reason: str | None = None
    llm_is_suitable: bool | None = None
    recruiter_name: str | None = None
    connection_status: str
    discovered_at: datetime
    applied_at: datetime | None = None
    applied_date: date | None = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApplicationDetailOut(ApplicationListItem):
    job_description: str | None = None
    skip_detail: str | None = None
    llm_reason: str | None = None
    follow_company: bool | None = None
    recruiter_profile_url: str | None = None
    connection_note: str | None = None
    notes: str | None = None
    raw_metadata_json: dict[str, Any] | None = None
    answers: list[ApplicationAnswerOut] = Field(default_factory=list)
    status_history: list[ApplicationStatusHistoryOut] = Field(default_factory=list)


class ApplicationCreateManual(BaseModel):
    job_title: str = Field(..., min_length=1, max_length=500)
    company_name: str = Field(..., min_length=1, max_length=255)
    job_url: str | None = Field(default=None, max_length=1024)
    linkedin_job_id: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=255)
    job_description: str | None = None
    status: str = Field(default="submitted", max_length=32)
    applied_at: datetime | None = None
    recruiter_name: str | None = Field(default=None, max_length=255)
    recruiter_profile_url: str | None = Field(default=None, max_length=512)
    connection_status: str = Field(default="none", max_length=24)
    connection_note: str | None = None
    notes: str | None = None


class ApplicationUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=32)
    status_note: str | None = None
    recruiter_name: str | None = Field(default=None, max_length=255)
    recruiter_profile_url: str | None = Field(default=None, max_length=512)
    connection_status: str | None = Field(default=None, max_length=24)
    connection_note: str | None = None
    notes: str | None = None
    job_url: str | None = Field(default=None, max_length=1024)
    location: str | None = Field(default=None, max_length=255)
