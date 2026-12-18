#!/usr/bin/env bash
# Local launcher (Linux, macOS, Git Bash): backend API + worker loop + frontend dev server.
set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/.pids"
LOG_DIR="$ROOT/.logs"
cd "$ROOT"

# --- 1. stop whatever a previous run left behind ---------------------------------
if [ -f "$PID_FILE" ]; then
  "$ROOT/stop.sh" >/dev/null 2>&1 || true
fi
mkdir -p "$LOG_DIR"
: >"$PID_FILE"

# --- 2. prerequisites (probe by running: python3 is often a Windows Store stub) ----
PYTHON=""
for c in python3 python; do
  if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
    PYTHON="$c"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "ERROR: Python 3.11+ is required (python3/python not found or too old)." >&2
  exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: Node.js and npm are required (see engines.node in frontend/package.json: ^20.19.0 || >=22.12.0)." >&2
  exit 1
fi
if ! node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit((a===20&&b>=19)||a>=22&&(a>22||b>=12)?0:1)' >/dev/null 2>&1; then
  echo "ERROR: Node $(node -v) does not satisfy engines.node ^20.19.0 || >=22.12.0." >&2
  exit 1
fi

# --- 3. ports (backend from 9000, frontend from 5173) -----------------------------
port_free() {
  "$PYTHON" - "$1" <<'PY' >/dev/null 2>&1
import socket, sys
s = socket.socket()
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(1)
finally:
    s.close()
PY
}
pick_port() {
  p="$1"
  while [ "$p" -lt $(($1 + 100)) ]; do
    if port_free "$p"; then
      echo "$p"
      return 0
    fi
    p=$((p + 1))
  done
  echo "ERROR: no free port found from $1" >&2
  return 1
}
BACKEND_PORT="$(pick_port 9000)"
FRONTEND_PORT="$(pick_port 5173)"
export BACKEND_PORT FRONTEND_PORT

# --- 4. backend environment ---------------------------------------------------------
cd "$ROOT/backend"
FIRST_RUN=0
if [ ! -f .env ]; then
  cp dev.env .env
  FIRST_RUN=1
fi
if [ "$FIRST_RUN" = 1 ]; then
  SECRET="$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(48))')"
  SECRET="$SECRET" "$PYTHON" - <<'PY'
import os, re
text = open(".env", encoding="utf-8").read()
line = "JWT_SECRET_KEY=" + os.environ["SECRET"]
if re.search(r"^JWT_SECRET_KEY=.*$", text, re.M):
    text = re.sub(r"^JWT_SECRET_KEY=.*$", lambda _m: line, text, flags=re.M)
else:
    text += "\n" + line + "\n"
open(".env", "w", encoding="utf-8").write(text)
PY
  echo "Generated JWT_SECRET_KEY in backend/.env"
fi
# Exported variables win over .env; set BEFORE the backend starts.
export CORS_ORIGINS="http://localhost:$FRONTEND_PORT,http://127.0.0.1:$FRONTEND_PORT"

if [ ! -d .venv ]; then
  "$PYTHON" -m venv .venv
fi
if [ -f .venv/Scripts/activate ]; then
  # shellcheck disable=SC1091
  . .venv/Scripts/activate
else
  # shellcheck disable=SC1091
  . .venv/bin/activate
fi

python -m pip install --quiet --upgrade pip
python -m pip install --quiet .
python -m alembic upgrade head
python -m app.seed

# --- 5. start processes -------------------------------------------------------------
cleanup() {
  trap - INT TERM EXIT
  echo "Shutting down..."
  if [ -f "$PID_FILE" ]; then
    while read -r pid; do
      [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
    done <"$PID_FILE"
    rm -f "$PID_FILE"
  fi
  exit 0
}
trap cleanup INT TERM EXIT

python -m uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" >"$LOG_DIR/backend.log" 2>&1 &
echo "$!" >>"$PID_FILE"
python -m app.workers.runner >"$LOG_DIR/worker.log" 2>&1 &
echo "$!" >>"$PID_FILE"

cd "$ROOT/frontend"
if [ ! -d node_modules ]; then
  npm ci
fi
BACKEND_PORT=$BACKEND_PORT npm run dev -- --port "$FRONTEND_PORT" --strictPort >"$LOG_DIR/frontend.log" 2>&1 &
echo "$!" >>"$PID_FILE"

# --- 6. wait for readiness -----------------------------------------------------------
READY=0
for _ in $(seq 1 60); do
  if curl -sf "http://localhost:$BACKEND_PORT/health" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 1
done
if [ "$READY" != 1 ]; then
  echo "ERROR: backend did not become healthy; see .logs/backend.log" >&2
  exit 1
fi

cat <<EOF

Electrolux Home Direct is running
  App:        http://localhost:$FRONTEND_PORT
  API docs:   http://localhost:$BACKEND_PORT/api/v1/docs
  Health:     http://localhost:$BACKEND_PORT/health
  Logs:       .logs/   (stop with ./stop.sh or Ctrl+C)

Seed users (password: HomeDirect!2026)
  daniel@homedirect.test      customer (P1)
  lena@homedirect.test        customer (P2)
  sara.care@homedirect.test   care agent (P3)
  crew.lead@homedirect.test   crew lead (P7)
  admin@homedirect.test       admin
EOF

wait
