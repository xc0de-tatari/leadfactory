#!/usr/bin/env python3
"""Hilft beim Befüllen von backend/.env für Supabase (interaktiv)."""
from __future__ import annotations

from pathlib import Path

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"

PROMPTS = [
    ("SUPABASE_URL", "Project URL (Enter = Standard)", "https://your-project-ref.supabase.co"),
    ("SUPABASE_ANON_KEY", "anon public Key (Supabase → Settings → API)", None),
    ("SUPABASE_SERVICE_ROLE_KEY", "service_role Key (geheim)", None),
    ("DATABASE_URL", "Database URI (Transaction pooler, Port 6543)", None),
    ("GOOGLE_PLACES_API_KEY", "Google Places API Key (Enter = unverändert)", "__SKIP_IF_EMPTY__"),
]


def load_env() -> dict[str, str]:
    data: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            data[k.strip()] = v.strip()
    return data


def save_env(data: dict[str, str]) -> None:
    lines = [
        "# LeadFactory – generiert/aktualisiert von scripts/setup_env_interactive.py",
        "",
    ]
    order = [
        "SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY", "DATABASE_URL",
        "GOOGLE_PLACES_API_KEY", "REQUEST_DELAY_MS", "MAX_CONCURRENT_REQUESTS",
        "PLAYWRIGHT_ENABLED", "RUN_MIGRATIONS_ON_STARTUP",
    ]
    for key in order:
        if key in data and data[key]:
            lines.append(f"{key}={data[key]}")
    for key, val in sorted(data.items()):
        if key not in order and val:
            lines.append(f"{key}={val}")
    ENV_PATH.write_text("\n".join(lines) + "\n")
    print(f"\n✅ Gespeichert: {ENV_PATH}")


def main() -> None:
    print("LeadFactory – .env Setup\n")
    print("Keys findest du hier:")
    print("  API:      https://supabase.com/dashboard/project/your-project-ref/settings/api")
    print("  Database: https://supabase.com/dashboard/project/your-project-ref/settings/database\n")

    data = load_env()
    if not data and EXAMPLE.exists():
        for line in EXAMPLE.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                data[k.strip()] = v.strip()

    for key, hint, default in PROMPTS:
        current = data.get(key, "")
        print(f"--- {key} ---")
        print(f"    {hint}")
        if current and key != "GOOGLE_PLACES_API_KEY":
            print(f"    (aktuell gesetzt, Länge {len(current)})")
        val = input("    Wert (Enter = überspringen/Standard): ").strip()
        if not val:
            if default and default != "__SKIP_IF_EMPTY__":
                data[key] = default
            continue
        if default == "__SKIP_IF_EMPTY__" and not val:
            continue
        data[key] = val

    if not data.get("RUN_MIGRATIONS_ON_STARTUP"):
        data["RUN_MIGRATIONS_ON_STARTUP"] = "false"
    if not data.get("REQUEST_DELAY_MS"):
        data["REQUEST_DELAY_MS"] = "500"
    if not data.get("MAX_CONCURRENT_REQUESTS"):
        data["MAX_CONCURRENT_REQUESTS"] = "5"

    save_env(data)
    print("\nNächster Schritt:")
    print("  ./scripts/check_setup.py && ./scripts/migrate.sh")


if __name__ == "__main__":
    main()
