from datetime import datetime
from typing import Any

from pydantic import BaseModel


class RunLogOut(BaseModel):
    id: int
    bot_run_id: int | None = None
    application_id: int | None = None
    timestamp: datetime
    level: str
    logger_name: str
    node_name: str | None = None
    message: str
    extra_json: dict[str, Any] | None = None

    model_config = {"from_attributes": True}


class LogPruneRequest(BaseModel):
    retention_days: int | None = None


class LogPruneResponse(BaseModel):
    deleted_count: int
    retention_days: int
