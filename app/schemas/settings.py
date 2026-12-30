from typing import Any

from pydantic import BaseModel, Field


class SettingItemOut(BaseModel):
    key: str
    value: str | None = None
    is_set: bool
    masked_hint: str | None = None
    value_type: str
    category: str
    is_secret: bool
    sync_to_env: bool
    env_var_name: str | None = None
    description: str
    requires_restart: bool
    updated_at: str


class SettingsUpdateRequest(BaseModel):
    updates: dict[str, Any] = Field(default_factory=dict)
    sync_env: bool = True


class SettingsUpdateResponse(BaseModel):
    updated_keys: list[str]
    restart_required: bool
    env_changes: int


class EnvDiffEntryOut(BaseModel):
    key: str
    action: str
    old_display: str
    new_display: str
    is_secret: bool


class EnvSyncPreviewResponse(BaseModel):
    entries: list[EnvDiffEntryOut]
    unified_diff: str
    has_changes: bool


class EnvSyncApplyResponse(BaseModel):
    synced: bool
    changes: list[EnvDiffEntryOut]


class ConnectionTestResponse(BaseModel):
    ok: bool
    detail: str
