#!/usr/bin/env bash
# Stops only the processes recorded in .pids by start.sh.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$ROOT/.pids"
if [ ! -f "$PID_FILE" ]; then
  echo "Nothing to stop (no .pids)."
  exit 0
fi
while read -r pid; do
  [ -z "$pid" ] && continue
  # children first (npm/vite spawn their own), then the recorded process
  if command -v pkill >/dev/null 2>&1; then
    pkill -TERM -P "$pid" 2>/dev/null || true
  fi
  kill "$pid" 2>/dev/null || true
done <"$PID_FILE"
rm -f "$PID_FILE"
echo "Stopped."
