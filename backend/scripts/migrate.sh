#!/bin/bash
# Datenbank-Migrationen auf Supabase/Postgres anwenden
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f ".env" ]; then
  echo "❌ backend/.env fehlt. Kopiere .env.example und trage DATABASE_URL ein."
  exit 1
fi

echo "▶ Alembic upgrade head (Direct Connection, nicht Pooler 6543) …"
python -c "from app.core.config import settings; u=settings.migration_sync_database_url; print('   →', u.split('@')[-1] if '@' in u else u[:60])"
alembic upgrade head
echo "✅ Migrationen angewendet."
