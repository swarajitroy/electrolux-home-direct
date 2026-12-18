#!/usr/bin/env bash
# Start the backend on its own. Usage: ./run.sh [--worker]
#   (no flag)  venv, install, migrate, seed, uvicorn on $PORT (default 9000)
#   --worker   same preparation, then the background worker loop instead of the API
# Configuration: backend/.env (copied from dev.env if absent); see .env.example.
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"

PYTHON=""
for c in python3 python; do
  if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
    PYTHON="$c"
    break
  fi
done
[ -n "$PYTHON" ] || { echo "ERROR: Python 3.11+ is required." >&2; exit 1; }

[ -f .env ] || cp dev.env .env
[ -d .venv ] || "$PYTHON" -m venv .venv
if [ -f .venv/Scripts/activate ]; then
  # shellcheck disable=SC1091
  . .venv/Scripts/activate
else
  # shellcheck disable=SC1091
  . .venv/bin/activate
fi

python -m pip install --quiet .
python -m alembic upgrade head
python -m app.seed

if [ "${1:-}" = "--worker" ]; then
  exec python -m app.workers.runner
fi
exec python -m uvicorn app.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-9000}"
