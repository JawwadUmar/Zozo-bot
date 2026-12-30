from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

PK_INT = BigInteger().with_variant(Integer, "sqlite")
DT3 = DateTime(timezone=False).with_variant(MYSQL_DATETIME(fsp=3), "mysql")
LONG_TEXT = Text().with_variant(LONGTEXT, "mysql")


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    linkedin_company_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now, onupdate=utc_now)

    applications: Mapped[list["JobApplication"]] = relationship(back_populates="company")


class JobApplication(Base):
    __tablename__ = "job_applications"
    __table_args__ = (
        Index("ix_job_applications_status_applied_date", "status", "applied_date"),
        Index("ix_job_applications_discovered_at", "discovered_at"),
        Index("ix_job_applications_company_status", "company_id", "status"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    bot_run_id: Mapped[int | None] = mapped_column(
        PK_INT, ForeignKey("bot_runs.id", ondelete="SET NULL"), nullable=True
    )
    company_id: Mapped[int | None] = mapped_column(
        PK_INT, ForeignKey("companies.id", ondelete="SET NULL"), nullable=True
    )
    linkedin_job_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    job_title: Mapped[str] = mapped_column(String(500), nullable=False)
    company_name_raw: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    job_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    posting_time_raw: Mapped[str | None] = mapped_column(String(120), nullable=True)
    job_description: Mapped[str | None] = mapped_column(LONG_TEXT, nullable=True)

    source: Mapped[str] = mapped_column(String(24), nullable=False, default="bot")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="discovered")
    skip_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    skip_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    llm_is_suitable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    llm_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_company: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    recruiter_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recruiter_profile_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(24), nullable=False, default="none")
    connection_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    discovered_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    applied_at: Mapped[datetime | None] = mapped_column(DT3, nullable=True)
    applied_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now, onupdate=utc_now)

    bot_run: Mapped["BotRun | None"] = relationship(back_populates="applications")
    company: Mapped[Company | None] = relationship(back_populates="applications")
    answers: Mapped[list["ApplicationAnswer"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["ApplicationStatusHistory"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationStatusHistory.changed_at",
    )


class ApplicationAnswer(Base):
    __tablename__ = "application_answers"
    __table_args__ = (
        Index("ix_application_answers_application_id", "application_id"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    field_type: Mapped[str] = mapped_column(String(50), nullable=False, default="text")
    expected_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    selected_options_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="llm")
    created_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)

    application: Mapped[JobApplication] = relationship(back_populates="answers")


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"
    __table_args__ = (
        Index("ix_app_status_history_app_id_changed_at", "application_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(16), nullable=False, default="bot")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)

    application: Mapped[JobApplication] = relationship(back_populates="status_history")
