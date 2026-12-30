from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

PK_INT = BigInteger().with_variant(Integer, "sqlite")
DT3 = DateTime(timezone=False).with_variant(MYSQL_DATETIME(fsp=3), "mysql")


class BotRun(Base):
    __tablename__ = "bot_runs"
    __table_args__ = (
        Index("ix_bot_runs_status_started_at", "status", "started_at"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    search_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_applications: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)

    pages_scanned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_discovered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_submitted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    config_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DT3, nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DT3, nullable=True)

    applications: Mapped[list["JobApplication"]] = relationship(back_populates="bot_run")
    logs: Mapped[list["RunLog"]] = relationship(back_populates="bot_run", cascade="all, delete-orphan")
    checkpoints: Mapped[list["HumanCheckpoint"]] = relationship(back_populates="bot_run", cascade="all, delete-orphan")


class RunLog(Base):
    __tablename__ = "run_logs"
    __table_args__ = (
        Index("ix_run_logs_run_id_id", "bot_run_id", "id"),
        Index("ix_run_logs_level_timestamp", "level", "timestamp"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    bot_run_id: Mapped[int | None] = mapped_column(
        PK_INT, ForeignKey("bot_runs.id", ondelete="SET NULL"), nullable=True
    )
    application_id: Mapped[int | None] = mapped_column(
        PK_INT, ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True
    )
    timestamp: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="INFO")
    logger_name: Mapped[str] = mapped_column(String(120), nullable=False, default="app")
    node_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    extra_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    bot_run: Mapped[BotRun | None] = relationship(back_populates="logs")


class HumanCheckpoint(Base):
    __tablename__ = "human_checkpoints"
    __table_args__ = (
        Index("ix_human_checkpoints_status_created_at", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    bot_run_id: Mapped[int] = mapped_column(
        PK_INT, ForeignKey("bot_runs.id", ondelete="CASCADE"), nullable=False
    )
    application_id: Mapped[int | None] = mapped_column(
        PK_INT, ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True
    )
    failed_node: Mapped[str | None] = mapped_column(String(80), nullable=True)
    checkpoint_type: Mapped[str] = mapped_column(String(40), nullable=False, default="node_error")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    resolution_action: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(DT3, nullable=True)

    bot_run: Mapped[BotRun] = relationship(back_populates="checkpoints")
