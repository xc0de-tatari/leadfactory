#!/usr/bin/env python3
"""Prüft, ob alle Pflicht-Env-Vars für Supabase + Production gesetzt sind."""
from __future__ import annotations

import sys
from pathlib import Path

# backend/ als CWD
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402


def main() -> int:
    ok = True
    print("LeadFactory – Setup-Check\n")

    if settings.is_sqlite:
        print("⚠️  DATABASE_URL zeigt noch auf SQLite (lokal).")
        print("   Für Supabase: postgresql://postgres.your-project-ref:...@....pooler.supabase.com:6543/postgres")
        ok = False
    else:
        print("✅ DATABASE_URL = Postgres/Supabase")

    if not settings.supabase_anon_key:
        print("❌ SUPABASE_ANON_KEY fehlt")
        ok = False
    else:
        print("✅ SUPABASE_ANON_KEY gesetzt")

    if not settings.supabase_service_role_key:
        print("❌ SUPABASE_SERVICE_ROLE_KEY fehlt")
        ok = False
    else:
        print("✅ SUPABASE_SERVICE_ROLE_KEY gesetzt")

    print(f"✅ SUPABASE_URL = {settings.supabase_url}")

    if not settings.google_places_api_key:
        print("❌ GOOGLE_PLACES_API_KEY fehlt")
        ok = False
    else:
        print("✅ GOOGLE_PLACES_API_KEY gesetzt")

    print()
    if ok:
        print("Alles bereit → ./scripts/migrate.sh ausführen")
        return 0
    print("Ergänze backend/.env (siehe docs/SETUP-DE.md) und erneut prüfen.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
