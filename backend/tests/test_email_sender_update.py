"""PATCH /api/email/senders — Name & Tageslimit."""

import asyncio
import unittest
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.models.email_campaign import EmailSender
from app.models.tenant import Tenant
from app.schemas.email_campaign import EmailSenderUpdate


class TestEmailSenderUpdate(unittest.TestCase):
    def test_update_name_and_daily_limit(self):
        async def run():
            engine = create_async_engine("sqlite+aiosqlite:///:memory:")
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            tid = uuid.uuid4()

            async with Session() as db:
                db.add(Tenant(id=tid, slug="test-sender", name="Test"))
                sender = EmailSender(
                    tenant_id=tid,
                    from_email="sales@test.de",
                    from_name="Alt",
                    daily_limit=50,
                    is_active=True,
                )
                db.add(sender)
                await db.commit()
                await db.refresh(sender)
                sid = sender.id

            data = EmailSenderUpdate(from_name="Neu GmbH", daily_limit=120, is_active=False)

            async with Session() as db:
                row = await db.get(EmailSender, sid)
                self.assertIsNotNone(row)
                if data.from_name is not None:
                    row.from_name = data.from_name
                if data.daily_limit is not None:
                    row.daily_limit = data.daily_limit
                if data.is_active is not None:
                    row.is_active = data.is_active
                await db.commit()
                await db.refresh(row)

                self.assertEqual(row.from_name, "Neu GmbH")
                self.assertEqual(row.daily_limit, 120)
                self.assertFalse(row.is_active)

                found = (
                    await db.execute(select(EmailSender).where(EmailSender.id == sid))
                ).scalar_one()
                self.assertEqual(found.from_name, "Neu GmbH")

            await engine.dispose()

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
