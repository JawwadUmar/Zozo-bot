"""Initial schema for Zozo-bot full-stack application.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PK_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
DT3 = sa.DateTime(timezone=False).with_variant(mysql.DATETIME(fsp=3), "mysql")
LONG_TEXT = sa.Text().with_variant(mysql.LONGTEXT(), "mysql")


def _mysql_table_kwargs() -> dict:
    return {
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
        "mysql_collate": "utf8mb4_unicode_ci",
    }


def upgrade() -> None:
    kw = _mysql_table_kwargs()

    op.create_table(
        "bot_runs",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("search_url", sa.Text(), nullable=False),
        sa.Column("is_dry_run", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("max_applications", sa.Integer(), nullable=True),
        sa.Column("pid", sa.Integer(), nullable=True),
        sa.Column("pages_scanned", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("jobs_discovered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("jobs_submitted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("jobs_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("jobs_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("config_snapshot_json", sa.JSON(), nullable=True),
        sa.Column("exit_reason", sa.Text(), nullable=True),
        sa.Column("started_at", DT3, nullable=False),
        sa.Column("ended_at", DT3, nullable=True),
        sa.Column("heartbeat_at", DT3, nullable=True),
        **kw,
    )
    op.create_index("ix_bot_runs_status_started_at", "bot_runs", ["status", "started_at"])

    op.create_table(
        "companies",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("normalized_name", sa.String(255), nullable=False),
        sa.Column("linkedin_company_url", sa.String(512), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", DT3, nullable=False),
        sa.Column("updated_at", DT3, nullable=False),
        sa.UniqueConstraint("normalized_name", name="uq_companies_normalized_name"),
        **kw,
    )

    op.create_table(
        "job_applications",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("bot_run_id", PK_INT, sa.ForeignKey("bot_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("company_id", PK_INT, sa.ForeignKey("companies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("linkedin_job_id", sa.String(64), nullable=True),
        sa.Column("job_title", sa.String(500), nullable=False),
        sa.Column("company_name_raw", sa.String(255), nullable=False, server_default=""),
        sa.Column("job_url", sa.String(1024), nullable=True),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("posting_time_raw", sa.String(120), nullable=True),
        sa.Column("job_description", LONG_TEXT, nullable=True),
        sa.Column("source", sa.String(24), nullable=False, server_default="bot"),
        sa.Column("status", sa.String(32), nullable=False, server_default="discovered"),
        sa.Column("skip_reason", sa.String(100), nullable=True),
        sa.Column("skip_detail", sa.Text(), nullable=True),
        sa.Column("llm_is_suitable", sa.Boolean(), nullable=True),
        sa.Column("llm_reason", sa.Text(), nullable=True),
        sa.Column("follow_company", sa.Boolean(), nullable=True),
        sa.Column("recruiter_name", sa.String(255), nullable=True),
        sa.Column("recruiter_profile_url", sa.String(512), nullable=True),
        sa.Column("connection_status", sa.String(24), nullable=False, server_default="none"),
        sa.Column("connection_note", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("raw_metadata_json", sa.JSON(), nullable=True),
        sa.Column("discovered_at", DT3, nullable=False),
        sa.Column("applied_at", DT3, nullable=True),
        sa.Column("applied_date", sa.Date(), nullable=True),
        sa.Column("created_at", DT3, nullable=False),
        sa.Column("updated_at", DT3, nullable=False),
        sa.UniqueConstraint("linkedin_job_id", name="uq_job_applications_linkedin_job_id"),
        **kw,
    )
    op.create_index("ix_job_applications_status_applied_date", "job_applications", ["status", "applied_date"])
    op.create_index("ix_job_applications_discovered_at", "job_applications", ["discovered_at"])
    op.create_index("ix_job_applications_company_status", "job_applications", ["company_id", "status"])

    if op.get_bind().dialect.name == "mysql":
        op.execute(
            "CREATE FULLTEXT INDEX ft_job_applications_search "
            "ON job_applications (job_title, company_name_raw, job_description)"
        )

    op.create_table(
        "application_answers",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("application_id", PK_INT, sa.ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("field_type", sa.String(50), nullable=False, server_default="text"),
        sa.Column("expected_type", sa.String(50), nullable=True),
        sa.Column("required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("selected_options_json", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default="llm"),
        sa.Column("created_at", DT3, nullable=False),
        **kw,
    )
    op.create_index("ix_application_answers_application_id", "application_answers", ["application_id"])

    op.create_table(
        "application_status_history",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("application_id", PK_INT, sa.ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(40), nullable=True),
        sa.Column("to_status", sa.String(40), nullable=False),
        sa.Column("changed_by", sa.String(16), nullable=False, server_default="bot"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("changed_at", DT3, nullable=False),
        **kw,
    )
    op.create_index("ix_app_status_history_app_id_changed_at", "application_status_history", ["application_id", "changed_at"])

    op.create_table(
        "candidate_profiles",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("label", sa.String(100), nullable=False, server_default="Default Profile"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("full_name", sa.String(200), nullable=False, server_default=""),
        sa.Column("email", sa.String(255), nullable=False, server_default=""),
        sa.Column("phone", sa.String(64), nullable=False, server_default=""),
        sa.Column("location", sa.String(255), nullable=False, server_default=""),
        sa.Column("headline", sa.String(500), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("linkedin_url", sa.String(512), nullable=False, server_default=""),
        sa.Column("github_url", sa.String(512), nullable=False, server_default=""),
        sa.Column("portfolio_url", sa.String(512), nullable=False, server_default=""),
        sa.Column("total_years_exp", sa.Numeric(4, 1), nullable=True),
        sa.Column("current_ctc", sa.Numeric(12, 2), nullable=True),
        sa.Column("expected_ctc", sa.Numeric(12, 2), nullable=True),
        sa.Column("ctc_currency", sa.String(10), nullable=False, server_default="INR"),
        sa.Column("ctc_period", sa.String(16), nullable=False, server_default="annual"),
        sa.Column("notice_period_days", sa.Integer(), nullable=True),
        sa.Column("notice_period_label", sa.String(120), nullable=True),
        sa.Column("serving_notice", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("willing_to_relocate", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("open_to_shifts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("work_authorization", sa.String(255), nullable=True),
        sa.Column("preferred_work_modes_json", sa.JSON(), nullable=True),
        sa.Column("preferred_locations_json", sa.JSON(), nullable=True),
        sa.Column("preferred_tech_stack_json", sa.JSON(), nullable=True),
        sa.Column("preferred_roles_json", sa.JSON(), nullable=True),
        sa.Column("skill_self_rating_default", sa.SmallInteger(), nullable=True, server_default="9"),
        sa.Column("custom_qa_rules", sa.Text(), nullable=True),
        sa.Column("use_custom_prompt_override", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("custom_prompt_override", LONG_TEXT, nullable=True),
        sa.Column("field_sources_json", sa.JSON(), nullable=True),
        sa.Column("parsed_raw_json", sa.JSON(), nullable=True),
        sa.Column("updated_at", DT3, nullable=False),
        **kw,
    )
    op.create_index("ix_candidate_profiles_is_active", "candidate_profiles", ["is_active"])

    op.create_table(
        "candidate_skills",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("profile_id", PK_INT, sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(80), nullable=True),
        sa.Column("years_exp", sa.Numeric(4, 1), nullable=True),
        sa.Column("proficiency", sa.String(40), nullable=True),
        sa.Column("source", sa.String(16), nullable=False, server_default="manual"),
        sa.UniqueConstraint("profile_id", "name", name="uq_candidate_skills_profile_name"),
        **kw,
    )

    op.create_table(
        "candidate_experiences",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("profile_id", PK_INT, sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("start_date", sa.String(32), nullable=False, server_default=""),
        sa.Column("end_date", sa.String(32), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("highlights_json", sa.JSON(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source", sa.String(16), nullable=False, server_default="manual"),
        **kw,
    )
    op.create_index("ix_candidate_experiences_profile_order", "candidate_experiences", ["profile_id", "sort_order"])

    op.create_table(
        "candidate_projects",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("profile_id", PK_INT, sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tech_stack_json", sa.JSON(), nullable=True),
        sa.Column("project_url", sa.String(512), nullable=True),
        sa.Column("repo_url", sa.String(512), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source", sa.String(16), nullable=False, server_default="manual"),
        **kw,
    )
    op.create_index("ix_candidate_projects_profile_order", "candidate_projects", ["profile_id", "sort_order"])

    op.create_table(
        "candidate_educations",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("profile_id", PK_INT, sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("institution", sa.String(255), nullable=False),
        sa.Column("degree", sa.String(255), nullable=False, server_default=""),
        sa.Column("field_of_study", sa.String(255), nullable=True),
        sa.Column("start_year", sa.Integer(), nullable=True),
        sa.Column("end_year", sa.Integer(), nullable=True),
        sa.Column("grade", sa.String(40), nullable=True),
        sa.Column("source", sa.String(16), nullable=False, server_default="manual"),
        **kw,
    )
    op.create_index("ix_candidate_educations_profile_id", "candidate_educations", ["profile_id"])

    op.create_table(
        "resumes",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("profile_id", PK_INT, sa.ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_path", sa.String(512), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False),
        sa.Column("mime_type", sa.String(120), nullable=False, server_default="application/pdf"),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("extracted_text", LONG_TEXT, nullable=True),
        sa.Column("parse_status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.Column("parsed_json", sa.JSON(), nullable=True),
        sa.Column("llm_model_used", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("uploaded_at", DT3, nullable=False),
        sa.UniqueConstraint("profile_id", "sha256_hash", name="uq_resumes_profile_sha256"),
        **kw,
    )

    op.create_table(
        "filter_rules",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("rule_type", sa.String(40), nullable=False),
        sa.Column("pattern", sa.String(255), nullable=False),
        sa.Column("match_mode", sa.String(16), nullable=False, server_default="contains"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.String(255), nullable=True),
        sa.Column("created_at", DT3, nullable=False),
        sa.Column("updated_at", DT3, nullable=False),
        sa.UniqueConstraint("rule_type", "pattern", name="uq_filter_rules_type_pattern"),
        **kw,
    )
    op.create_index("ix_filter_rules_type_active", "filter_rules", ["rule_type", "is_active"])

    op.create_table(
        "app_settings",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("value_type", sa.String(24), nullable=False, server_default="string"),
        sa.Column("category", sa.String(32), nullable=False, server_default="automation"),
        sa.Column("is_secret", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sync_to_env", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("env_var_name", sa.String(120), nullable=True),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("requires_restart", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", DT3, nullable=False),
        sa.UniqueConstraint("key", name="uq_app_settings_key"),
        **kw,
    )

    op.create_table(
        "run_logs",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("bot_run_id", PK_INT, sa.ForeignKey("bot_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("application_id", PK_INT, sa.ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True),
        sa.Column("timestamp", DT3, nullable=False),
        sa.Column("level", sa.String(16), nullable=False, server_default="INFO"),
        sa.Column("logger_name", sa.String(120), nullable=False, server_default="app"),
        sa.Column("node_name", sa.String(80), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("extra_json", sa.JSON(), nullable=True),
        **kw,
    )
    op.create_index("ix_run_logs_run_id_id", "run_logs", ["bot_run_id", "id"])
    op.create_index("ix_run_logs_level_timestamp", "run_logs", ["level", "timestamp"])

    op.create_table(
        "human_checkpoints",
        sa.Column("id", PK_INT, primary_key=True, autoincrement=True),
        sa.Column("bot_run_id", PK_INT, sa.ForeignKey("bot_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("application_id", PK_INT, sa.ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True),
        sa.Column("failed_node", sa.String(80), nullable=True),
        sa.Column("checkpoint_type", sa.String(40), nullable=False, server_default="node_error"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("resolution_action", sa.String(24), nullable=True),
        sa.Column("created_at", DT3, nullable=False),
        sa.Column("resolved_at", DT3, nullable=True),
        **kw,
    )
    op.create_index("ix_human_checkpoints_status_created_at", "human_checkpoints", ["status", "created_at"])

    op.execute(
        """
        CREATE VIEW v_daily_application_metrics AS
        SELECT
            COALESCE(applied_date, DATE(discovered_at)) AS stat_date,
            COUNT(*) AS total_count,
            SUM(CASE WHEN status = 'submitted' AND source = 'bot' THEN 1 ELSE 0 END) AS submitted_count,
            SUM(CASE WHEN source = 'manual' AND status IN ('submitted', 'interview', 'offer', 'rejected', 'withdrawn') THEN 1 ELSE 0 END) AS manual_added_count,
            SUM(CASE WHEN status = 'skipped' AND skip_reason = 'excluded_company' THEN 1 ELSE 0 END) AS skipped_excluded_company_count,
            SUM(CASE WHEN status = 'skipped' AND skip_reason = 'excluded_title' THEN 1 ELSE 0 END) AS skipped_excluded_title_count,
            SUM(CASE WHEN status = 'skipped' AND skip_reason = 'llm_rejected' THEN 1 ELSE 0 END) AS skipped_llm_count,
            SUM(CASE WHEN status = 'skipped' AND skip_reason = 'easy_apply_unavailable' THEN 1 ELSE 0 END) AS skipped_no_easy_apply_count,
            SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_count,
            SUM(CASE WHEN status = 'interview' THEN 1 ELSE 0 END) AS interview_count,
            SUM(CASE WHEN status = 'offer' THEN 1 ELSE 0 END) AS offer_count
        FROM job_applications
        GROUP BY COALESCE(applied_date, DATE(discovered_at))
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_daily_application_metrics")
    op.drop_table("human_checkpoints")
    op.drop_table("run_logs")
    op.drop_table("app_settings")
    op.drop_table("filter_rules")
    op.drop_table("resumes")
    op.drop_table("candidate_educations")
    op.drop_table("candidate_projects")
    op.drop_table("candidate_experiences")
    op.drop_table("candidate_skills")
    op.drop_table("candidate_profiles")
    op.drop_table("application_status_history")
    op.drop_table("application_answers")
    op.drop_table("job_applications")
    op.drop_table("companies")
    op.drop_table("bot_runs")
