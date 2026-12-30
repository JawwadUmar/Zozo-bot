from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RunCreateRequest(BaseModel):
    search_url: str | None = None
    is_dry_run: bool | None = None
    max_applications: int | None = Field(default=None, ge=1, le=500)


class BotRunOut(BaseModel):
    id: int
    status: str
    search_url: str
    is_dry_run: bool
    max_applications: int | None = None
    pid: int | None = None
    pages_scanned: int
    jobs_discovered: int
    jobs_submitted: int
    jobs_skipped: int
    jobs_failed: int
    config_snapshot_json: dict[str, Any] | None = None
    exit_reason: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    heartbeat_at: datetime | None = None

    model_config = {"from_attributes": True}


class HumanCheckpointOut(BaseModel):
    id: int
    bot_run_id: int
    application_id: int | None = None
    failed_node: str | None = None
    checkpoint_type: str
    reason: str
    status: str
    resolution_action: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None

    model_config = {"from_attributes": True}


class CheckpointResolveRequest(BaseModel):
    action: str = Field(..., pattern="^(resume|skip_job|exit)$")


class ActiveRunStateOut(BaseModel):
    active_run: BotRunOut | None = None
    pending_checkpoint: HumanCheckpointOut | None = None
