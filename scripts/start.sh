#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON="${ROOT_DIR}/venv/bin/python"
if [ ! -x "$PYTHON" ]; then
  PYTHON="python3"
fi

"$PYTHON" -m alembic upgrade head
"$PYTHON" -m app.db.seed

if [ ! -f "${ROOT_DIR}/frontend/dist/index.html" ]; then
  (cd "${ROOT_DIR}/frontend" && npm run build)
fi

echo "Starting Zozo-bot at http://127.0.0.1:8000"
exec "$PYTHON" -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
