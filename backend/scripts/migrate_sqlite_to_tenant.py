#!/usr/bin/env python3
"""SQLite leadforge.db → Supabase Postgres (Mandant demo)."""
from __future__ import annotations

import json
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text

from app.core.config import settings

DEFAULT_TENANT_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
TENANT_SLUG = "demo"
SQLITE_PATH = Path(__file__).resolve().parents[1] / "leadforge.db"

# SQLite speicherte Enum-Namen (GOOGLE_PLACES), Postgres erwartet Werte (google_places).
_SOURCE_MAP = {
    "IMPRESSUM": "impressum",
    "GOOGLE_PLACES": "google_places",
    "CSV_IMPORT": "csv_import",
    "MANUAL": "manual",
    "LINKEDIN_EXPORT": "linkedin_export",
}
_STATUS_MAP = {
    "NEW": "new",
    "QUALIFIED": "qualified",
    "CONTACTED": "contacted",
    "CONVERTED": "converted",
    "REJECTED": "rejected",
    "DO_NOT_CONTACT": "do_not_contact",
}
_JOB_STATUS_MAP = {
    "PENDING": "pending",
    "RUNNING": "running",
    "COMPLETED": "completed",
    "FAILED": "failed",
    "CANCELLED": "cancelled",
}
_JOB_TYPE_MAP = {
    "IMPRESSUM_SCAN": "impressum_scan",
    "GOOGLE_PLACES": "google_places",
    "CSV_IMPORT": "csv_import",
    "BULK_ENRICH": "bulk_enrich",
}
_TASK_PRIORITY_MAP = {"LOW": "low", "MEDIUM": "medium", "HIGH": "high"}
_TASK_STATUS_MAP = {
    "TODO": "todo",
    "IN_PROGRESS": "in_progress",
    "DONE": "done",
    "CANCELLED": "cancelled",
}


def _enum_val(raw: str | None, mapping: dict[str, str]) -> str | None:
    if raw is None:
        return None
    return mapping.get(raw, raw.lower() if raw.isupper() else raw)


def _parse_dt(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    return datetime.fromisoformat(str(val).replace("Z", "+00:00").split("+")[0])


def main() -> int:
    if not SQLITE_PATH.exists():
        print(f"❌ SQLite nicht gefunden: {SQLITE_PATH}")
        return 1
    if settings.is_sqlite:
        print("❌ DATABASE_URL muss Postgres/Supabase sein (nicht SQLite).")
        return 1

    engine = create_engine(settings.sync_database_url)
    conn_sqlite = sqlite3.connect(SQLITE_PATH)
    conn_sqlite.row_factory = sqlite3.Row

    with engine.begin() as pg:
        tenant = pg.execute(
            text("SELECT id FROM tenants WHERE slug = :slug"),
            {"slug": TENANT_SLUG},
        ).fetchone()
        if not tenant:
            pg.execute(
                text(
                    "INSERT INTO tenants (id, slug, name, created_at) "
                    "VALUES (:id, :slug, :name, NOW())"
                ),
                {"id": str(DEFAULT_TENANT_ID), "slug": TENANT_SLUG, "name": "Malenbeck Handel"},
            )
            tenant_id = DEFAULT_TENANT_ID
            print(f"✅ Mandant angelegt: {TENANT_SLUG}")
        else:
            tenant_id = uuid.UUID(str(tenant[0]))
            print(f"✅ Mandant existiert: {TENANT_SLUG}")

        existing = pg.execute(
            text("SELECT COUNT(*) FROM leads WHERE tenant_id = :tid"),
            {"tid": str(tenant_id)},
        ).scalar()
        if existing and existing > 0:
            print(f"⚠️  Bereits {existing} Leads für diesen Mandanten – Abbruch (kein Duplikat-Import).")
            print("   Zum Neuimport: Leads in Supabase für diesen tenant_id löschen.")
            return 0

        lead_map: dict[int, int] = {}
        leads = conn_sqlite.execute("SELECT * FROM leads ORDER BY id").fetchall()
        for row in leads:
            tags = row["tags"]
            if tags and isinstance(tags, str):
                tags = json.loads(tags)
            custom = row["custom_fields"]
            if custom and isinstance(custom, str):
                custom = json.loads(custom)

            result = pg.execute(
                text(
                    """
                    INSERT INTO leads (
                        tenant_id, company_name, legal_form, industry, nace_code, description,
                        email, phone, website, linkedin_url, contact_name, contact_role,
                        street, postal_code, city, bundesland, country, employee_count,
                        employee_range, revenue_estimate, founding_year, handelsregister_number,
                        ust_id, geschaeftsfuehrer, source, source_url, lead_score, status,
                        tags, custom_fields, gdpr_legal_basis, notes,
                        created_at, updated_at, last_enriched_at
                    ) VALUES (
                        :tenant_id, :company_name, :legal_form, :industry, :nace_code, :description,
                        :email, :phone, :website, :linkedin_url, :contact_name, :contact_role,
                        :street, :postal_code, :city, :bundesland, :country, :employee_count,
                        :employee_range, :revenue_estimate, :founding_year, :handelsregister_number,
                        :ust_id, :geschaeftsfuehrer, :source, :source_url, :lead_score, :status,
                        CAST(:tags AS jsonb), CAST(:custom_fields AS jsonb), :gdpr_legal_basis, :notes,
                        :created_at, :updated_at, :last_enriched_at
                    ) RETURNING id
                    """
                ),
                {
                    "tenant_id": str(tenant_id),
                    "company_name": row["company_name"],
                    "legal_form": row["legal_form"],
                    "industry": row["industry"],
                    "nace_code": row["nace_code"],
                    "description": row["description"],
                    "email": row["email"],
                    "phone": row["phone"],
                    "website": row["website"],
                    "linkedin_url": row["linkedin_url"],
                    "contact_name": row["contact_name"],
                    "contact_role": row["contact_role"],
                    "street": row["street"],
                    "postal_code": row["postal_code"],
                    "city": row["city"],
                    "bundesland": row["bundesland"],
                    "country": row["country"] or "Deutschland",
                    "employee_count": row["employee_count"],
                    "employee_range": row["employee_range"],
                    "revenue_estimate": row["revenue_estimate"],
                    "founding_year": row["founding_year"],
                    "handelsregister_number": row["handelsregister_number"],
                    "ust_id": row["ust_id"],
                    "geschaeftsfuehrer": row["geschaeftsfuehrer"],
                    "source": _enum_val(row["source"], _SOURCE_MAP),
                    "source_url": row["source_url"],
                    "lead_score": row["lead_score"],
                    "status": _enum_val(row["status"], _STATUS_MAP),
                    "tags": json.dumps(tags or []),
                    "custom_fields": json.dumps(custom or {}),
                    "gdpr_legal_basis": row["gdpr_legal_basis"],
                    "notes": row["notes"],
                    "created_at": _parse_dt(row["created_at"]),
                    "updated_at": _parse_dt(row["updated_at"]),
                    "last_enriched_at": _parse_dt(row["last_enriched_at"]),
                },
            )
            lead_map[row["id"]] = result.scalar()

        jobs = conn_sqlite.execute("SELECT * FROM scrape_jobs ORDER BY id").fetchall()
        for row in jobs:
            cfg = row["config"]
            if cfg and isinstance(cfg, str):
                cfg = json.loads(cfg)
            pg.execute(
                text(
                    """
                    INSERT INTO scrape_jobs (
                        tenant_id, job_type, status, config, progress, total,
                        results_count, error_message, created_at, started_at, completed_at
                    ) VALUES (
                        :tenant_id, :job_type, :status, CAST(:config AS jsonb),
                        :progress, :total, :results_count, :error_message,
                        :created_at, :started_at, :completed_at
                    )
                    """
                ),
                {
                    "tenant_id": str(tenant_id),
                    "job_type": _enum_val(row["job_type"], _JOB_TYPE_MAP),
                    "status": _enum_val(row["status"], _JOB_STATUS_MAP),
                    "config": json.dumps(cfg or {}),
                    "progress": row["progress"],
                    "total": row["total"],
                    "results_count": row["results_count"],
                    "error_message": row["error_message"],
                    "created_at": _parse_dt(row["created_at"]),
                    "started_at": _parse_dt(row["started_at"]),
                    "completed_at": _parse_dt(row["completed_at"]),
                },
            )

        tasks = conn_sqlite.execute("SELECT * FROM sales_tasks ORDER BY id").fetchall()
        task_map: dict[int, int] = {}
        for row in tasks:
            if row["parent_id"] is not None:
                continue
            new_lead = lead_map.get(row["lead_id"])
            if not new_lead:
                continue
            r = pg.execute(
                text(
                    """
                    INSERT INTO sales_tasks (
                        lead_id, parent_id, title, description, due_at,
                        priority, status, created_at, updated_at
                    ) VALUES (
                        :lead_id, NULL, :title, :description, :due_at,
                        :priority, :status, :created_at, :updated_at
                    ) RETURNING id
                    """
                ),
                {
                    "lead_id": new_lead,
                    "title": row["title"],
                    "description": row["description"],
                    "due_at": _parse_dt(row["due_at"]),
                    "priority": _enum_val(row["priority"], _TASK_PRIORITY_MAP),
                    "status": _enum_val(row["status"], _TASK_STATUS_MAP),
                    "created_at": _parse_dt(row["created_at"]),
                    "updated_at": _parse_dt(row["updated_at"]),
                },
            )
            task_map[row["id"]] = r.scalar()

        for row in tasks:
            if row["parent_id"] is None:
                continue
            parent_new = task_map.get(row["parent_id"])
            new_lead = lead_map.get(row["lead_id"])
            if not parent_new or not new_lead:
                continue
            pg.execute(
                text(
                    """
                    INSERT INTO sales_tasks (
                        lead_id, parent_id, title, description, due_at,
                        priority, status, created_at, updated_at
                    ) VALUES (
                        :lead_id, :parent_id, :title, :description, :due_at,
                        :priority, :status, :created_at, :updated_at
                    )
                    """
                ),
                {
                    "lead_id": new_lead,
                    "parent_id": parent_new,
                    "title": row["title"],
                    "description": row["description"],
                    "due_at": _parse_dt(row["due_at"]),
                    "priority": _enum_val(row["priority"], _TASK_PRIORITY_MAP),
                    "status": _enum_val(row["status"], _TASK_STATUS_MAP),
                    "created_at": _parse_dt(row["created_at"]),
                    "updated_at": _parse_dt(row["updated_at"]),
                },
            )

    conn_sqlite.close()
    print(f"✅ Import fertig: {len(leads)} Leads, {len(jobs)} Jobs, {len(tasks)} Tasks → {TENANT_SLUG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
