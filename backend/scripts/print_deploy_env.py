#!/usr/bin/env python3
"""
Liest backend/.env + optional frontend/.env und schreibt Copy-Paste-Blöcke für Render & Netlify.
Ausgabe: backend/DEPLOY-ENV-COPYPASTE.txt (gitignored)

  cd backend && source venv/bin/activate && python scripts/print_deploy_env.py
"""
from __future__ import annotations

import os
import re
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
OUT = BACKEND_ROOT / "DEPLOY-ENV-COPYPASTE.txt"
DEFAULT_RENDER_URL = os.environ.get(
    "RENDER_SERVICE_URL", "https://lead-factory.onrender.com"
).rstrip("/")


def load_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip()
    return out


def block(title: str, rows: list[tuple[str, str]]) -> str:
    lines = [f"## {title}", ""]
    for key, val in rows:
        if val:
            lines.append(f"{key}={val}")
        else:
            lines.append(f"# {key}=  ← FEHLT — ergänzen")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    be = load_env(BACKEND_ROOT / ".env")
    fe = load_env(REPO_ROOT / "frontend" / ".env")

    render_url = DEFAULT_RENDER_URL
    webhook_url = f"{render_url}/api/webhooks/resend/inbound"

    render_rows: list[tuple[str, str]] = [
        ("DATABASE_URL", be.get("DATABASE_URL", "")),
        ("SUPABASE_URL", be.get("SUPABASE_URL", "https://your-project-ref.supabase.co")),
        ("SUPABASE_ANON_KEY", be.get("SUPABASE_ANON_KEY", "")),
        ("SUPABASE_SERVICE_ROLE_KEY", be.get("SUPABASE_SERVICE_ROLE_KEY", "")),
        ("GOOGLE_PLACES_API_KEY", be.get("GOOGLE_PLACES_API_KEY", "")),
        ("TENANT_AUTH_MODE", be.get("TENANT_AUTH_MODE", "jwt")),
        ("DEFAULT_TENANT_SLUG", be.get("DEFAULT_TENANT_SLUG", "demo")),
        ("RUN_MIGRATIONS_ON_STARTUP", "true"),
        ("REQUEST_DELAY_MS", be.get("REQUEST_DELAY_MS", "500")),
        ("MAX_CONCURRENT_REQUESTS", be.get("MAX_CONCURRENT_REQUESTS", "5")),
        ("PLAYWRIGHT_ENABLED", be.get("PLAYWRIGHT_ENABLED", "true")),
        ("EMAIL_DISPATCH_MODE", be.get("EMAIL_DISPATCH_MODE", "resend")),
        ("RESEND_API_KEY", be.get("RESEND_API_KEY", "")),
        ("RESEND_WEBHOOK_SECRET", be.get("RESEND_WEBHOOK_SECRET", "")),
        ("EMAIL_DISPATCHER_ENABLED", be.get("EMAIL_DISPATCHER_ENABLED", "true")),
        ("EMAIL_DISPATCHER_INTERVAL_SEC", be.get("EMAIL_DISPATCHER_INTERVAL_SEC", "30")),
        ("OPENAI_API_KEY", be.get("OPENAI_API_KEY", "")),
        ("OPENAI_MODEL", be.get("OPENAI_MODEL", "gpt-5-mini")),
        ("OPENAI_MODEL_FALLBACK", be.get("OPENAI_MODEL_FALLBACK", "gpt-4o-mini")),
    ]

    netlify_rows: list[tuple[str, str]] = [
        ("VITE_API_BASE_URL", render_url),
        ("VITE_AUTH_MODE", fe.get("VITE_AUTH_MODE", "jwt")),
        ("VITE_TENANT_SLUG", fe.get("VITE_TENANT_SLUG", be.get("DEFAULT_TENANT_SLUG", "demo"))),
        ("VITE_SUPABASE_URL", fe.get("VITE_SUPABASE_URL", be.get("SUPABASE_URL", ""))),
        ("VITE_SUPABASE_ANON_KEY", fe.get("VITE_SUPABASE_ANON_KEY", be.get("SUPABASE_ANON_KEY", ""))),
    ]

    ids = """
## Feste IDs (nicht geheim)

| Was | Wert |
|-----|------|
| Supabase Project Ref | your-project-ref |
| Supabase URL | https://your-project-ref.supabase.co |
| Mandant Slug | demo |
| Render Service Name (Blueprint) | lead-factory-api |
| Render API URL (nach Deploy prüfen) | {render_url} |
| Resend Webhook URL | {webhook_url} |
| GitHub Repo | github.com/xc0de-tatari/lead-factory |
""".format(
        render_url=render_url, webhook_url=webhook_url
    ).strip()

    missing = []
    if not be.get("RESEND_WEBHOOK_SECRET"):
        missing.append("RESEND_WEBHOOK_SECRET — Resend Dashboard → Webhooks → Signing secret")
    if not be.get("DATABASE_URL"):
        missing.append("DATABASE_URL in backend/.env")

    body = "\n".join(
        [
            "# LeadFactory — Deploy Copy-Paste (lokal generiert, NICHT committen)",
            "",
            ids,
            "",
            block("Render → Environment (alle Keys)", render_rows),
            "# Nach erfolgreichem Deploy: RUN_MIGRATIONS_ON_STARTUP wieder auf false setzen",
            "",
            block("Netlify → Environment variables (Production)", netlify_rows),
            "",
            "## Resend Webhook (manuell im Resend Dashboard)",
            f"URL: {webhook_url}",
            "Events: email.received, domain.updated, domain.created",
            "",
        ]
    )
    if missing:
        body += "## Noch fehlend lokal\n" + "\n".join(f"- {m}" for m in missing) + "\n"

    OUT.write_text(body, encoding="utf-8")
    print(f"✅ Geschrieben: {OUT}")
    if missing:
        print("⚠️  Einige Werte fehlen in backend/.env — siehe Datei.")
    print(f"   Render-URL Annahme: {render_url}")
    print("   Überschreiben: RENDER_SERVICE_URL=https://deine-url.onrender.com python scripts/print_deploy_env.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
