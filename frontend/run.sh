#!/usr/bin/env bash
# Start the frontend dev server on its own. Usage: ./run.sh
# Env: BACKEND_PORT (default 9000) = backend the /api proxy targets; PORT (default 5173).
# See .env.example. The app calls the relative /api/v1; do not point it at an absolute URL.
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"

command -v node >/dev/null 2>&1 || { echo "ERROR: Node.js ^20.19.0 || >=22.12.0 is required." >&2; exit 1; }
[ -d node_modules ] || npm ci

BACKEND_PORT="${BACKEND_PORT:-9000}" exec npm run dev -- --port "${PORT:-5173}"
