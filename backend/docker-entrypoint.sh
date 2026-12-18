#!/bin/sh
# Container provisioning: migrate, optionally seed (idempotent), then run the server (CMD).
set -e
alembic upgrade head
case "$(printf '%s' "${SEED_ON_START:-false}" | tr '[:upper:]' '[:lower:]')" in
  1|true|yes|on) python -m app.seed ;;
esac
exec "$@"
