#!/usr/bin/env python3
"""Owner in Supabase + tenant_members anlegen (einmalig)."""

from __future__ import annotations

import argparse
import os
import uuid
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def ensure_supabase_user(email: str, password: str) -> str:
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    found_id = None
    with httpx.Client(timeout=30) as client:
        for page in range(1, 6):
            r = client.get(
                f"{url}/auth/v1/admin/users",
                params={"page": page, "per_page": 200},
                headers=headers,
            )
            r.raise_for_status()
            users = r.json().get("users", [])
            for u in users:
                if (u.get("email") or "").lower() == email.lower():
                    found_id = u["id"]
                    break
            if found_id or len(users) < 200:
                break

        if found_id:
            r = client.put(
                f"{url}/auth/v1/admin/users/{found_id}",
                headers=headers,
                json={"password": password, "email_confirm": True},
            )
            r.raise_for_status()
            print(f"User aktualisiert: {email} ({found_id})")
        else:
            r = client.post(
                f"{url}/auth/v1/admin/users",
                headers=headers,
                json={"email": email, "password": password, "email_confirm": True},
            )
            r.raise_for_status()
            found_id = r.json()["id"]
            print(f"User angelegt: {email} ({found_id})")
    return found_id


def ensure_tenant_member(
    user_id: str,
    email: str,
    *,
    tenant_slug: str,
    display_name: str,
    role: str = "owner",
) -> None:
    db_url = os.environ["DATABASE_URL"]
    engine = create_engine(db_url)
    with engine.begin() as conn:
        tenant_id = conn.execute(
            text("SELECT id FROM tenants WHERE slug = :slug"),
            {"slug": tenant_slug},
        ).scalar()
        if not tenant_id:
            raise SystemExit(f"Mandant '{tenant_slug}' nicht gefunden")

        row = conn.execute(
            text(
                "SELECT id FROM tenant_members WHERE tenant_id = :t AND user_id = :u"
            ),
            {"t": str(tenant_id), "u": user_id},
        ).fetchone()

        if row:
            conn.execute(
                text(
                    "UPDATE tenant_members SET role = :role, email = :e, display_name = :dn "
                    "WHERE tenant_id = :t AND user_id = :u"
                ),
                {
                    "role": role,
                    "e": email,
                    "dn": display_name,
                    "t": str(tenant_id),
                    "u": user_id,
                },
            )
            print(f"Mitgliedschaft aktualisiert ({role})")
        else:
            conn.execute(
                text(
                    "INSERT INTO tenant_members "
                    "(id, tenant_id, user_id, role, email, display_name, created_at) "
                    "VALUES (:id, :t, :u, :role, :e, :dn, NOW())"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "t": str(tenant_id),
                    "u": user_id,
                    "role": role,
                    "e": email,
                    "dn": display_name,
                },
            )
            print(f"Mitgliedschaft angelegt ({role})")


def main() -> int:
    load_env()
    p = argparse.ArgumentParser()
    p.add_argument("--email", default="owner@example.com")
    p.add_argument("--password", default="password123")
    p.add_argument("--tenant-slug", default="demo")
    p.add_argument("--display-name", default="Workspace Owner")
    p.add_argument("--role", default="owner")
    args = p.parse_args()

    user_id = ensure_supabase_user(args.email, args.password)
    ensure_tenant_member(
        user_id,
        args.email,
        tenant_slug=args.tenant_slug,
        display_name=args.display_name,
        role=args.role,
    )
    print("Fertig. user_id:", user_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
