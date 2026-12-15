"""Lead-Import: Excel/CSV-Parsing und Feld-Extraktion."""

import asyncio
import base64
import tempfile
import unittest
import uuid
from io import BytesIO

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.models.job import JobStatus, JobType, ScrapeJob
from app.models.lead import DataSource, Lead, LeadStatus
from app.models.tenant import Tenant
from app.schemas.lead import LeadFilter
from app.services.job_runner import run_job
from app.services.lead_import_service import (
    MAX_IMPORT_ROWS,
    build_preview,
    execute_import,
    suggest_column_mapping,
)
from app.services.lead_import_review_service import analyze_import_batch, apply_review_action
from app.services.lead_service import get_filtered_leads


def _xlsx_bytes(rows: dict) -> bytes:
    buf = BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


class TestLeadImportMapping(unittest.TestCase):
    def test_suggest_german_columns(self):
        cols = [
            "Unternehmensname",
            "Ansprechpartner",
            "Telefon",
            "E-Mail",
            "Straße",
            "Stadt",
            "PLZ",
        ]
        m = suggest_column_mapping(cols)
        self.assertEqual(m["company_name"], "Unternehmensname")
        self.assertEqual(m["contact_name"], "Ansprechpartner")
        self.assertEqual(m["phone"], "Telefon")
        self.assertEqual(m["email"], "E-Mail")
        self.assertEqual(m["street"], "Straße")
        self.assertEqual(m["city"], "Stadt")
        self.assertEqual(m["postal_code"], "PLZ")

    def test_excel_preview_and_values(self):
        raw = _xlsx_bytes({
            "Firma": ["Muster GmbH", "Beispiel AG"],
            "Kontakt": ["Anna Schmidt", "Bob Lee"],
            "Tel": ["+49 30 12345", "089/999"],
            "Mail": ["info@muster.de", "invalid"],
            "Adresse": ["Hauptstr. 1", "Weg 2"],
            "Ort": ["Berlin", "München"],
            "PLZ": ["10115", "80331"],
        })
        _, preview = build_preview(raw, "kunden.xlsx")
        self.assertEqual(preview["row_count"], 2)
        self.assertIn("Firma", preview["columns"])
        self.assertEqual(preview["suggested_mapping"]["company_name"], "Firma")
        self.assertEqual(preview["suggested_mapping"]["email"], "Mail")


class TestLeadImportExecute(unittest.TestCase):
    def test_execute_extracts_all_fields(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-import", name="Test"))
                await db.commit()

            raw = _xlsx_bytes({
                "Firma": ["Alpha GmbH"],
                "Kontakt": ["Max Tester"],
                "Tel": ["030 111"],
                "Mail": ["max@alpha.de"],
                "Adresse": ["Testweg 9"],
                "Ort": ["Hamburg"],
                "PLZ": ["20095"],
            })
            _, preview = build_preview(raw, "import.xlsx")
            mapping = {k: v for k, v in preview["suggested_mapping"].items() if v}

            async with Session() as db:
                df = pd.read_excel(BytesIO(raw), engine="openpyxl", dtype=str)
                imported, skipped, dup, inv, _, _, ids = await execute_import(
                    db,
                    tid,
                    df,
                    column_mapping=mapping,
                    status=LeadStatus.NEW,
                    industry="IT-Dienstleistung",
                    destination="all",
                    group_id=None,
                    group_name=None,
                    gdpr_legal_basis="Test",
                )
                self.assertEqual(imported, 1)
                self.assertEqual(skipped, 0)
                self.assertEqual(dup, 0)
                self.assertEqual(inv, 0)
                self.assertEqual(len(ids), 1)

                lead = (
                    await db.execute(select(Lead).where(Lead.tenant_id == tid))
                ).scalar_one()
                self.assertEqual(lead.company_name, "Alpha GmbH")
                self.assertEqual(lead.contact_name, "Max Tester")
                self.assertEqual(lead.phone, "030 111")
                self.assertEqual(lead.email, "max@alpha.de")
                self.assertEqual(lead.street, "Testweg 9")
                self.assertEqual(lead.city, "Hamburg")
                self.assertEqual(lead.postal_code, "20095")
                self.assertEqual(lead.industry, "IT-Dienstleistung")
                self.assertEqual(lead.source, DataSource.CSV_IMPORT)
                self.assertEqual(lead.status, LeadStatus.NEW)

            await engine.dispose()

        asyncio.run(run())

    def test_defer_group_and_review_duplicates(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-review", name="Test"))
                await db.commit()

            raw = _xlsx_bytes({
                "Firma": ["No Mail GmbH", "Has Mail AG"],
                "Mail": ["", "ok@test.de"],
            })
            _, preview = build_preview(raw, "no-mail.xlsx")
            mapping = {k: v for k, v in preview["suggested_mapping"].items() if v}

            async with Session() as db:
                df = pd.read_excel(BytesIO(raw), engine="openpyxl", dtype=str)
                imported, skipped, dup_skip, _, gid, gname, ids = await execute_import(
                    db,
                    tid,
                    df,
                    column_mapping=mapping,
                    status=LeadStatus.NEW,
                    industry=None,
                    destination="new_group",
                    group_id=None,
                    group_name="Import-Ordner",
                    gdpr_legal_basis="Test",
                    defer_group_assignment=True,
                )
                self.assertEqual(imported, 2)
                self.assertEqual(skipped, 0)
                self.assertEqual(dup_skip, 0)
                self.assertIsNone(gid)
                self.assertIsNone(gname)
                self.assertEqual(len(ids), 2)

                analysis = await analyze_import_batch(db, tid, ids)
                self.assertEqual(analysis["duplicate_count"], 0)
                self.assertEqual(len(analysis["without_email_ids"]), 1)

                result = await apply_review_action(
                    db, tid, ids, "delete_without_email"
                )
                self.assertEqual(result["affected"], 1)
                self.assertEqual(len(result["remaining_lead_ids"]), 1)

            await engine.dispose()

        asyncio.run(run())

    def test_large_import_12k_rows(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-large", name="Test"))
                await db.commit()

            rows = {
                "Firma": [f"Firma {i} GmbH" for i in range(12_000)],
                "Mail": [f"kontakt{i}@example.com" for i in range(12_000)],
            }
            raw = _xlsx_bytes(rows)
            _, preview = build_preview(raw, "large.xlsx")
            self.assertEqual(preview["row_count"], 12_000)

            async with Session() as db:
                df = pd.read_excel(BytesIO(raw), engine="openpyxl", dtype=str)
                mapping = {k: v for k, v in preview["suggested_mapping"].items() if v}
                imported, skipped, dup, inv, _, _, ids = await execute_import(
                    db,
                    tid,
                    df,
                    column_mapping=mapping,
                    status=LeadStatus.NEW,
                    industry="Test",
                    destination="all",
                    group_id=None,
                    group_name=None,
                    gdpr_legal_basis="Test",
                )
                self.assertEqual(imported, 12_000)
                self.assertEqual(skipped, 0)
                self.assertEqual(dup, 0)
                self.assertEqual(inv, 0)
                self.assertEqual(len(ids), 12_000)

            await engine.dispose()

        asyncio.run(run())

    def test_lead_import_background_job(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            raw = _xlsx_bytes({
                "Firma": [f"Job Import {i} GmbH" for i in range(120)],
                "Mail": [f"job{i}@example.com" for i in range(120)],
            })
            _, preview = build_preview(raw, "job-import.xlsx")
            mapping = {k: v for k, v in preview["suggested_mapping"].items() if v}

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-job-import", name="Test"))
                job = ScrapeJob(
                    tenant_id=tid,
                    job_type=JobType.LEAD_IMPORT,
                    status=JobStatus.PENDING,
                    config={
                        "file_content_b64": base64.b64encode(raw).decode("ascii"),
                        "filename": "job-import.xlsx",
                        "column_mapping": mapping,
                        "status": "new",
                        "industry": "Test",
                        "destination": "all",
                        "gdpr_legal_basis": "Test",
                    },
                )
                db.add(job)
                await db.commit()
                await db.refresh(job)
                job_id = job.id

            import app.core.database as db_mod
            import app.services.job_runner as job_runner_mod

            original_db = db_mod.AsyncSessionLocal
            original_jr = job_runner_mod.AsyncSessionLocal
            db_mod.AsyncSessionLocal = Session
            job_runner_mod.AsyncSessionLocal = Session
            try:
                await run_job(job_id)
            finally:
                db_mod.AsyncSessionLocal = original_db
                job_runner_mod.AsyncSessionLocal = original_jr

            async with Session() as db:
                finished = await db.get(ScrapeJob, job_id)
                self.assertEqual(finished.status, JobStatus.COMPLETED)
                self.assertEqual(finished.results_count, 120)
                self.assertEqual(finished.progress, 120)
                self.assertEqual(finished.total, 120)
                result = (finished.config or {}).get("import_result") or {}
                self.assertEqual(result.get("imported"), 120)
                count = (
                    await db.execute(select(Lead).where(Lead.tenant_id == tid))
                ).scalars().all()
                self.assertEqual(len(count), 120)

            await engine.dispose()

        asyncio.run(run())

    def test_rejects_over_max_rows(self):
        rows = {
            "Firma": [f"X{i}" for i in range(MAX_IMPORT_ROWS + 1)],
            "Mail": [f"x{i}@t.de" for i in range(MAX_IMPORT_ROWS + 1)],
        }
        raw = _xlsx_bytes(rows)
        with self.assertRaises(ValueError) as ctx:
            build_preview(raw, "too-big.xlsx")
        self.assertIn("Zeilen pro Import", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
