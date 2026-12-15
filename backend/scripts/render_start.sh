#!/usr/bin/env bash
# Render Production — ein Prozess; Migrationen hier (nicht im Build).
set -euo pipefail
cd "$(dirname "$0")/.."

: "${PORT:?PORT must be set by Render}"

echo "▶ Alembic upgrade head …"
alembic upgrade head

echo "▶ LeadFactory start: host=0.0.0.0 port=${PORT} (single process, no --workers)"
if [ -n "${RENDER_GIT_COMMIT:-}" ]; then
  echo "▶ Git commit: ${RENDER_GIT_COMMIT}"
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --no-access-log
