"""Qualifizierte Leads: Sammelliste vs. Sales-Pipeline."""

import asyncio
import unittest
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.models.lead import Lead, LeadStatus
from app.models.tenant import Tenant
from app.schemas.lead import LeadFilter
from app.services.lead_group_service import create_group, list_group_leads
from app.services.lead_service import get_filtered_leads


class TestLeadSalesSplit(unittest.TestCase):
    def test_qualified_hidden_from_default_list_in_pipeline(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-split", name="Test"))
                db.add_all([
                    Lead(tenant_id=tid, company_name="Neu AG", status=LeadStatus.NEW),
                    Lead(
                        tenant_id=tid,
                        company_name="Quali GmbH",
                        status=LeadStatus.QUALIFIED,
                    ),
                    Lead(
                        tenant_id=tid,
                        company_name="Kontakt KG",
                        status=LeadStatus.CONTACTED,
                    ),
                    Lead(
                        tenant_id=tid,
                        company_name="Gewartet OHG",
                        status=LeadStatus.WAITING,
                    ),
                ])
                await db.commit()

            async with Session() as db:
                leads, total = await get_filtered_leads(
                    db, LeadFilter(page=1, page_size=50), tid
                )
                names = {l.company_name for l in leads}
                self.assertEqual(total, 1)
                self.assertEqual(names, {"Neu AG"})

            async with Session() as db:
                result = await db.execute(
                    select(Lead).where(
                        Lead.tenant_id == tid,
                        Lead.status.in_([
                            LeadStatus.WAITING,
                            LeadStatus.QUALIFIED,
                            LeadStatus.CONTACTED,
                        ]),
                    )
                )
                pipeline_names = {l.company_name for l in result.scalars().all()}
                self.assertEqual(
                    pipeline_names,
                    {"Quali GmbH", "Kontakt KG", "Gewartet OHG"},
                )

            await engine.dispose()

        asyncio.run(run())

    def test_qualified_hidden_in_group_folder(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-grp", name="Test"))
                new_lead = Lead(tenant_id=tid, company_name="In Gruppe Neu", status=LeadStatus.NEW)
                qual_lead = Lead(
                    tenant_id=tid,
                    company_name="In Gruppe Quali",
                    status=LeadStatus.QUALIFIED,
                )
                db.add_all([new_lead, qual_lead])
                await db.flush()
                group = await create_group(
                    db,
                    tid,
                    name="Ordner A",
                    lead_ids=[new_lead.id, qual_lead.id],
                )
                gid = group.id

            async with Session() as db:
                leads, total = await list_group_leads(db, gid, tid)
                names = [l.company_name for l in leads]
                self.assertEqual(total, 1)
                self.assertEqual(names, ["In Gruppe Neu"])

            await engine.dispose()

        asyncio.run(run())

    def test_explicit_status_filter_still_finds_qualified(self):
        """Sales-Hub-Suche mit status=qualified umgeht den Sammellisten-Ausschluss."""
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-explicit", name="Test"))
                db.add(
                    Lead(
                        tenant_id=tid,
                        company_name="Nur Quali",
                        status=LeadStatus.QUALIFIED,
                    )
                )
                await db.commit()

            async with Session() as db:
                leads, total = await get_filtered_leads(
                    db,
                    LeadFilter(status=[LeadStatus.QUALIFIED], page=1, page_size=50),
                    tid,
                )
                self.assertEqual(total, 1)
                self.assertEqual(leads[0].company_name, "Nur Quali")

            await engine.dispose()

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
