from __future__ import annotations

import difflib
import os
import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from app.config.settings import ENV_FILE_PATH

_ENV_LINE_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_WRITE_LOCK = threading.Lock()


@dataclass(frozen=True)
class EnvDiffEntry:
    key: str
    action: str  # "add" | "update" | "unchanged"
    old_display: str
    new_display: str
    is_secret: bool


def _format_env_value(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise ValueError("Environment variable values cannot contain newline characters.")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def mask_secret(value: str | None) -> str:
    if not value:
        return "(unset)"
    if len(value) <= 4:
        return "••••"
    return f"••••••••{value[-4:]}"


class EnvSyncService:
    """Safely reads, diffs, backs up, and atomically writes `.env`."""

    def __init__(self, env_path: Path | None = None) -> None:
        self.env_path = env_path or ENV_FILE_PATH

    def read_current_values(self) -> dict[str, str]:
        if not self.env_path.exists():
            return {}
        raw = dotenv_values(self.env_path)
        return {k: (v or "") for k, v in raw.items() if k}

    def render_updated_content(
        self,
        updates: dict[str, str],
        *,
        secret_keys: set[str] | None = None,
    ) -> tuple[str, list[EnvDiffEntry]]:
        secret_keys = secret_keys or set()
        existing_lines = (
            self.env_path.read_text(encoding="utf-8").splitlines()
            if self.env_path.exists()
            else []
        )
        current_values = self.read_current_values()

        validated_updates: dict[str, str] = {}
        for k, v in updates.items():
            if "\n" in v or "\r" in v:
                raise ValueError(f"Invalid value for {k}: newlines are not permitted in .env.")
            validated_updates[k] = v

        diffs: list[EnvDiffEntry] = []
        seen_keys: set[str] = set()
        output_lines: list[str] = []

        for line in existing_lines:
            match = _ENV_LINE_RE.match(line)
            if not match:
                output_lines.append(line)
                continue
            key = match.group(1)
            if key in validated_updates:
                new_val = validated_updates[key]
                old_val = current_values.get(key, "")
                is_sec = key in secret_keys
                action = "unchanged" if new_val == old_val else "update"
                diffs.append(
                    EnvDiffEntry(
                        key=key,
                        action=action,
                        old_display=mask_secret(old_val) if is_sec else old_val,
                        new_display=mask_secret(new_val) if is_sec else new_val,
                        is_secret=is_sec,
                    )
                )
                output_lines.append(f"{key}={_format_env_value(new_val)}")
                seen_keys.add(key)
            else:
                output_lines.append(line)

        for key, new_val in validated_updates.items():
            if key in seen_keys:
                continue
            is_sec = key in secret_keys
            diffs.append(
                EnvDiffEntry(
                    key=key,
                    action="add",
                    old_display="(unset)",
                    new_display=mask_secret(new_val) if is_sec else new_val,
                    is_secret=is_sec,
                )
            )
            output_lines.append(f"{key}={_format_env_value(new_val)}")

        rendered = "\n".join(output_lines).rstrip("\n") + "\n"
        return rendered, diffs

    def preview_masked_diff(
        self,
        updates: dict[str, str],
        *,
        secret_keys: set[str] | None = None,
    ) -> dict[str, object]:
        secret_keys = secret_keys or set()
        current_values = self.read_current_values()
        _, entries = self.render_updated_content(updates, secret_keys=secret_keys)

        def _masked_lines(values: dict[str, str]) -> list[str]:
            return [
                f"{k}={mask_secret(v) if k in secret_keys else v}"
                for k, v in sorted(values.items())
            ]

        merged = dict(current_values)
        merged.update(updates)
        unified = "\n".join(
            difflib.unified_diff(
                _masked_lines(current_values),
                _masked_lines(merged),
                fromfile=".env (current)",
                tofile=".env (proposed)",
                lineterm="",
            )
        )
        return {
            "entries": [
                {
                    "key": e.key,
                    "action": e.action,
                    "old_display": e.old_display,
                    "new_display": e.new_display,
                    "is_secret": e.is_secret,
                }
                for e in entries
                if e.action != "unchanged"
            ],
            "unified_diff": unified,
            "has_changes": any(e.action != "unchanged" for e in entries),
        }

    def write_updates(
        self,
        updates: dict[str, str],
        *,
        secret_keys: set[str] | None = None,
    ) -> list[EnvDiffEntry]:
        with _WRITE_LOCK:
            rendered, diffs = self.render_updated_content(updates, secret_keys=secret_keys)
            self.env_path.parent.mkdir(parents=True, exist_ok=True)
            if self.env_path.exists():
                backup_path = self.env_path.with_name(f"{self.env_path.name}.bak")
                shutil.copy2(self.env_path, backup_path)

            tmp_path = self.env_path.with_name(f"{self.env_path.name}.{os.getpid()}.tmp")
            tmp_path.write_text(rendered, encoding="utf-8")
            os.replace(tmp_path, self.env_path)
            return diffs
