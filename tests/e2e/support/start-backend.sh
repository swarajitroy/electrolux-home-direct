#!/usr/bin/env bash
# Starts the backend for Playwright: migrate a throwaway DB to head, seed, then serve on $E2E_BACKEND_PORT.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$(cd "$HERE/../../../backend" && pwd)"
cd "$BACKEND"

PY="${E2E_PYTHON:-}"
if [ -z "$PY" ]; then
  if [ -x .venv/bin/python ]; then PY=.venv/bin/python
  elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
  else PY=python; fi
fi

# Settings defaults are local-development values; only the throwaway database and test switches are set here.
export ENVIRONMENT=development
export CORS_ORIGINS="http://127.0.0.1:${E2E_FRONTEND_PORT:-5173},http://localhost:${E2E_FRONTEND_PORT:-5173}"
DB="${E2E_DATABASE_URL:-sqlite:///./e2e.db}"
export DATABASE_URL="$DB"
export LOGIN_RATE_LIMIT_ENABLED=false
export SEED_ON_START=false
PORT="${E2E_BACKEND_PORT:-9000}"

# Throwaway e2e database: always start from an empty file so earlier runs cannot leak state.
if [ -z "${E2E_DATABASE_URL:-}" ]; then rm -f ./e2e.db; fi
"$PY" -m alembic upgrade head
"$PY" -m app.seed
exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
