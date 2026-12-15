"""Duplikat-Erkennung & Versand-Limits."""

import asyncio
import unittest
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.models.lead import Lead, LeadStatus
from app.models.tenant import Tenant
from app.services.lead_dedup_service import (
    find_existing_lead_id,
    normalize_email,
    purge_duplicate_leads,
)
from app.services.outreach_limits import clamp_sender_daily_limit


class TestLeadDedup(unittest.TestCase):
    def test_normalize_email(self):
        self.assertEqual(normalize_email("  Max@Test.DE "), "max@test.de")
        self.assertIsNone(normalize_email("keine-mail"))
        self.assertIsNone(normalize_email(""))

    def test_clamp_sender_limit(self):
        self.assertEqual(clamp_sender_daily_limit(999), 150)
        self.assertEqual(clamp_sender_daily_limit(40), 40)

    def test_import_duplicate_skipped(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="dedup", name="Test"))
                db.add(
                    Lead(
                        tenant_id=tid,
                        company_name="Alt GmbH",
                        email="info@dup.de",
                        status=LeadStatus.NEW,
                    )
                )
                await db.commit()

            async with Session() as db:
                dup = await find_existing_lead_id(
                    db, tid, email="info@dup.de", company_name="Neu Name"
                )
                self.assertIsNotNone(dup)

            async with Session() as db:
                db.add(
                    Lead(
                        tenant_id=tid,
                        company_name="Zweit",
                        email="info@dup.de",
                        status=LeadStatus.NEW,
                    )
                )
                db.add(
                    Lead(
                        tenant_id=tid,
                        company_name="Dritt",
                        email="info@dup.de",
                        status=LeadStatus.NEW,
                    )
                )
                await db.commit()
                stats = await purge_duplicate_leads(db, tid)
                self.assertEqual(stats["removed"], 2)

            await engine.dispose()

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
