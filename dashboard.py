"""Cross-platform launcher for the Zozo-bot dashboard (Windows, macOS, Linux).

Run from any terminal (CMD, PowerShell, bash, zsh):
    python dashboard.py
or (on macOS/Linux if `python` is not aliased):
    python3 dashboard.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent


def resolve_python(root_dir: Path = ROOT_DIR) -> str:
    """Use the active virtualenv, a project venv/.venv, or the current interpreter."""
    if sys.prefix != sys.base_prefix or os.environ.get("VIRTUAL_ENV"):
        return sys.executable

    if os.name == "nt":
        candidates = (
            root_dir / "venv" / "Scripts" / "python.exe",
            root_dir / ".venv" / "Scripts" / "python.exe",
        )
    else:
        candidates = (
            root_dir / "venv" / "bin" / "python",
            root_dir / "venv" / "bin" / "python3",
            root_dir / ".venv" / "bin" / "python",
            root_dir / ".venv" / "bin" / "python3",
        )

    for candidate in candidates:
        if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
            return str(candidate)

    return sys.executable


def run_step(cmd: list[str], cwd: Path, label: str) -> None:
    print(f"==> {label}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def ensure_frontend_build(root_dir: Path = ROOT_DIR) -> None:
    frontend_dir = root_dir / "frontend"
    dist_index = frontend_dir / "dist" / "index.html"
    if dist_index.is_file():
        return

    npm_exe = shutil.which("npm")
    if npm_exe is None:
        raise RuntimeError(
            "npm was not found on PATH. Install Node.js 20+ and run "
            "'npm install && npm run build' inside frontend/."
        )

    if not (frontend_dir / "node_modules").is_dir():
        raise RuntimeError(
            "frontend/node_modules is missing. Run 'npm install' inside frontend/ first."
        )

    run_step([npm_exe, "run", "build"], frontend_dir, "Building frontend production bundle...")


def resolve_server_bind(python_exe: str, root_dir: Path = ROOT_DIR) -> tuple[str, int]:
    """Read API_HOST and API_PORT using the project's Pydantic settings."""
    code = (
        "import json; "
        "from app.config.settings import get_settings; "
        "s = get_settings(); "
        "print(json.dumps({'host': s.api_host, 'port': s.api_port}))"
    )
    result = subprocess.run(
        [python_exe, "-c", code],
        cwd=root_dir,
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    host = str(payload.get("host") or "127.0.0.1").strip() or "127.0.0.1"
    port = int(payload.get("port") or 8000)
    return host, port


def start_server(python_exe: str, root_dir: Path, host: str, port: int) -> int:
    server_cmd = [
        python_exe,
        "-m",
        "uvicorn",
        "app.api.main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    print(f"==> Starting FastAPI server at http://{host}:{port}", flush=True)
    sys.stderr.flush()

    if os.name != "nt":
        os.execv(python_exe, server_cmd)

    proc = subprocess.Popen(server_cmd, cwd=root_dir)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        try:
            return proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            return proc.wait()


def main() -> int:
    try:
        os.chdir(ROOT_DIR)
        python_exe = resolve_python(ROOT_DIR)

        print("==> Starting Zozo-bot local stack (SQLite)...", flush=True)
        run_step(
            [python_exe, "-m", "alembic", "upgrade", "head"],
            ROOT_DIR,
            "Running Alembic database migrations...",
        )
        run_step(
            [python_exe, "-m", "app.db.seed"],
            ROOT_DIR,
            "Seeding default filters, settings metadata, and profile...",
        )
        ensure_frontend_build(ROOT_DIR)
        host, port = resolve_server_bind(python_exe, ROOT_DIR)
        return start_server(python_exe, ROOT_DIR, host, port)
    except KeyboardInterrupt:
        return 130
    except subprocess.CalledProcessError as exc:
        cmd_str = " ".join(str(part) for part in exc.cmd)
        print(f"ERROR: Command failed (exit {exc.returncode}): {cmd_str}", file=sys.stderr)
        return exc.returncode or 1
    except (RuntimeError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
