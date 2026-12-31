from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import SUPPORTED_LLM_PROVIDERS, reload_settings
from app.db.models import AppSetting
from app.services.env_sync_service import EnvSyncService, mask_secret


class SettingsService:
    """Manages non-secret DB settings and secure `.env` synchronization."""

    def __init__(self, env_sync: EnvSyncService | None = None) -> None:
        self.env_sync = env_sync or EnvSyncService()

    def list_settings(self, session: Session) -> list[dict[str, Any]]:
        rows = session.scalars(
            select(AppSetting).order_by(AppSetting.category, AppSetting.key)
        ).all()
        env_values = self.env_sync.read_current_values()

        result: list[dict[str, Any]] = []
        for row in rows:
            env_name = row.env_var_name or row.key.upper()
            env_val = env_values.get(env_name, "")
            if row.is_secret:
                result.append(
                    {
                        "key": row.key,
                        "value": None,
                        "is_set": bool(env_val),
                        "masked_hint": mask_secret(env_val),
                        "value_type": row.value_type,
                        "category": row.category,
                        "is_secret": True,
                        "sync_to_env": row.sync_to_env,
                        "env_var_name": env_name,
                        "description": row.description,
                        "requires_restart": row.requires_restart,
                        "updated_at": row.updated_at.isoformat(),
                    }
                )
            else:
                result.append(
                    {
                        "key": row.key,
                        "value": row.value if row.value is not None else env_val,
                        "is_set": bool((row.value or env_val)),
                        "masked_hint": None,
                        "value_type": row.value_type,
                        "category": row.category,
                        "is_secret": False,
                        "sync_to_env": row.sync_to_env,
                        "env_var_name": env_name,
                        "description": row.description,
                        "requires_restart": row.requires_restart,
                        "updated_at": row.updated_at.isoformat(),
                    }
                )
        return result

    def _collect_env_payload(
        self,
        session: Session,
        *,
        pending_secret_updates: dict[str, str] | None = None,
    ) -> tuple[dict[str, str], set[str]]:
        pending_secret_updates = pending_secret_updates or {}
        rows = session.scalars(select(AppSetting).where(AppSetting.sync_to_env.is_(True))).all()
        updates: dict[str, str] = {}
        secret_keys: set[str] = set()
        for row in rows:
            env_name = row.env_var_name or row.key.upper()
            if row.is_secret:
                secret_keys.add(env_name)
                if row.key in pending_secret_updates:
                    updates[env_name] = pending_secret_updates[row.key]
            else:
                updates[env_name] = row.value or ""
        return updates, secret_keys

    def update_settings(
        self,
        session: Session,
        updates: dict[str, Any],
        *,
        sync_env: bool = True,
    ) -> dict[str, Any]:
        rows = {
            row.key: row
            for row in session.scalars(select(AppSetting)).all()
        }
        secret_updates: dict[str, str] = {}
        restart_required = False

        for key, raw_val in updates.items():
            row = rows.get(key)
            if row is None:
                continue
            if row.requires_restart:
                restart_required = True

            if row.is_secret:
                # Ignore empty or masked placeholder inputs so existing secrets are never wiped.
                if raw_val is None:
                    continue
                text_val = str(raw_val)
                if not text_val or text_val.startswith("••••"):
                    continue
                secret_updates[key] = text_val
                row.value = None
            else:
                text_val = "" if raw_val is None else str(raw_val)
                if key == "llm_provider":
                    normalized = text_val.strip().lower()
                    if normalized not in SUPPORTED_LLM_PROVIDERS:
                        raise ValueError(
                            f"Invalid llm_provider {text_val!r}. Expected one of: {', '.join(SUPPORTED_LLM_PROVIDERS)}."
                        )
                    text_val = normalized
                row.value = text_val

        session.commit()

        diffs = []
        if sync_env or secret_updates:
            env_payload, secret_keys = self._collect_env_payload(
                session, pending_secret_updates=secret_updates
            )
            if not sync_env:
                # Write only explicitly changed secrets when auto-sync is off.
                env_payload = {
                    (rows[k].env_var_name or k.upper()): v
                    for k, v in secret_updates.items()
                }
            if env_payload:
                diffs = self.env_sync.write_updates(env_payload, secret_keys=secret_keys)
                reload_settings()

        return {
            "updated_keys": list(updates.keys()),
            "restart_required": restart_required,
            "env_changes": len([d for d in diffs if d.action != "unchanged"]),
        }

    def preview_env_sync(self, session: Session) -> dict[str, object]:
        env_payload, secret_keys = self._collect_env_payload(session)
        return self.env_sync.preview_masked_diff(env_payload, secret_keys=secret_keys)

    def apply_env_sync(self, session: Session) -> dict[str, object]:
        env_payload, secret_keys = self._collect_env_payload(session)
        diffs = self.env_sync.write_updates(env_payload, secret_keys=secret_keys)
        reload_settings()
        return {
            "synced": True,
            "changes": [
                {
                    "key": d.key,
                    "action": d.action,
                    "old_display": d.old_display,
                    "new_display": d.new_display,
                    "is_secret": d.is_secret,
                }
                for d in diffs
                if d.action != "unchanged"
            ],
        }

    def import_from_env(self, session: Session) -> int:
        env_values = self.env_sync.read_current_values()
        rows = session.scalars(select(AppSetting)).all()
        imported = 0
        for row in rows:
            if row.is_secret:
                row.value = None
                continue
            env_name = row.env_var_name or row.key.upper()
            if env_name in env_values and env_values[env_name] != "":
                row.value = env_values[env_name]
                imported += 1
        session.commit()
        return imported
