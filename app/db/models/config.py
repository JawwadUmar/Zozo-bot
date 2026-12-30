from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME as MYSQL_DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now

PK_INT = BigInteger().with_variant(Integer, "sqlite")
DT3 = DateTime(timezone=False).with_variant(MYSQL_DATETIME(fsp=3), "mysql")


class FilterRule(Base):
    __tablename__ = "filter_rules"
    __table_args__ = (
        UniqueConstraint("rule_type", "pattern", name="uq_filter_rules_type_pattern"),
        Index("ix_filter_rules_type_active", "rule_type", "is_active"),
    )

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    rule_type: Mapped[str] = mapped_column(String(40), nullable=False)
    pattern: Mapped[str] = mapped_column(String(255), nullable=False)
    match_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="contains")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now, onupdate=utc_now)


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(PK_INT, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_type: Mapped[str] = mapped_column(String(24), nullable=False, default="string")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="automation")
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sync_to_env: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    env_var_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    requires_restart: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DT3, nullable=False, default=utc_now, onupdate=utc_now)
