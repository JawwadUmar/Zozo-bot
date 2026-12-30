from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

PK_INT = BigInteger().with_variant(Integer, "sqlite")
DT3 = DateTime(timezone=False).with_variant(MYSQL_DATETIME(fsp=3), "mysql")
LONG_TEXT = Text().with_variant(LONGTEXT, "mysql")


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    __table_args__ = (
        Index("ix_candidate_profiles_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False, default="Default Profile")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    full_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    phone: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    headline: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    linkedin_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    github_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    portfolio_url: Mapped[str] = mapped_column(String(512), nullable=False, default="")

    total_years_exp: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    current_ctc: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    expected_ctc: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    ctc_currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    ctc_period: Mapped[str] = mapped_column(String(16), nullable=False, default="annual")

    notice_period_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notice_period_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    serving_notice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    willing_to_relocate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    open_to_shifts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    work_authorization: Mapped[str | None] = mapped_column(String(255), nullable=True)

    preferred_work_modes_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    preferred_locations_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    preferred_tech_stack_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    preferred_roles_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    skill_self_rating_default: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=9)
    custom_qa_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    use_custom_prompt_override: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_prompt_override: Mapped[str | None] = mapped_column(LONG_TEXT, nullable=True)

    field_sources_json: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    parsed_raw_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now, onupdate=utc_now)

    skills: Mapped[list["CandidateSkill"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    experiences: Mapped[list["CandidateExperience"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="CandidateExperience.sort_order",
    )
    projects: Mapped[list["CandidateProject"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        order_by="CandidateProject.sort_order",
    )
    educations: Mapped[list["CandidateEducation"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"
    __table_args__ = (
        UniqueConstraint("profile_id", "name", name="uq_candidate_skills_profile_name"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    years_exp: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    proficiency: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")

    profile: Mapped[CandidateProfile] = relationship(back_populates="skills")


class CandidateExperience(Base):
    __tablename__ = "candidate_experiences"
    __table_args__ = (
        Index("ix_candidate_experiences_profile_order", "profile_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False
    )
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_date: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    end_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    highlights_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")

    profile: Mapped[CandidateProfile] = relationship(back_populates="experiences")


class CandidateProject(Base):
    __tablename__ = "candidate_projects"
    __table_args__ = (
        Index("ix_candidate_projects_profile_order", "profile_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tech_stack_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    project_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    repo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")

    profile: Mapped[CandidateProfile] = relationship(back_populates="projects")


class CandidateEducation(Base):
    __tablename__ = "candidate_educations"
    __table_args__ = (
        Index("ix_candidate_educations_profile_id", "profile_id"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False
    )
    institution: Mapped[str] = mapped_column(String(255), nullable=False)
    degree: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    field_of_study: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grade: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")

    profile: Mapped[CandidateProfile] = relationship(back_populates="educations")


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        UniqueConstraint("profile_id", "sha256_hash", name="uq_resumes_profile_sha256"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False, default="application/pdf")
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    extracted_text: Mapped[str | None] = mapped_column(LONG_TEXT, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    llm_model_used: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)

    profile: Mapped[CandidateProfile] = relationship(back_populates="resumes")
