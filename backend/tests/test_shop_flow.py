"""Offline shop regression tests. Only isolated SQLite; no Stripe or mail calls."""
import unittest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import Base
from app.core.config import settings
from app.models.tenant import Tenant
from app.models.lead import Lead, LeadStatus
from app.services.database_shop_service import (
    build_shop_quote, create_shop_order, fulfill_database_order,
    get_catalog_tenant, order_status_public, get_catalog_stats, recover_database_orders, mark_order_paid,
)
from app.services.shop_export_service import stream_shop_csv
from app.schemas.database_shop import ShopCheckoutRequest


class TestShopFlow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.config = patch.object(settings, "shop_catalog_tenant_slug", "shop-test")
        self.config.start()
        self.catalog = Tenant(slug="shop-test", name="Catalog")
        self.other = Tenant(slug="other", name="Other")
        self.db.add_all([self.catalog, self.other])
        await self.db.flush()
        self.rows = []
        for i in range(5):
            row = Lead(tenant_id=self.catalog.id, company_name=f"Elektriker {i}", industry="Elektriker",
                       city="Berlin", bundesland="Berlin", email=f"info{i}@example.com",
                       resale_approved=True, resale_license_reference="synthetic-test-license",
                       phone="12345", geschaeftsfuehrer="Test GF", lead_score=60)
            self.rows.append(row)
        self.db.add_all(self.rows)
        self.db.add(Lead(tenant_id=self.other.id, company_name="Elektriker Fremd", industry="Elektriker", email="other@example.com"))
        await self.db.commit()
        self.args = dict(industry="Elektriker", bundesland="Berlin", city="Berlin", quantity=5, quality_tier="email")

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()
        self.config.stop()

    async def test_real_quote_scoped_and_shortage(self):
        quote = await build_shop_quote(self.db, **self.args)
        self.assertEqual(quote["available_count"], 5)
        self.assertTrue(quote["can_checkout"])
        self.assertEqual(len(quote["preview"]), 5)
        self.assertNotEqual(quote["preview"][0]["company_name"], self.rows[0].company_name)
        missing = await build_shop_quote(self.db, **{**self.args, "city": "Hamburg"})
        self.assertEqual(missing["available_count"], 0)
        self.assertFalse(missing["can_checkout"])
        with self.assertRaises(ValueError):
            await create_shop_order(self.db, **{**self.args, "quantity": 6}, customer_email="buyer@example.com")

    async def test_empty_quality_and_suppressed_records_not_sellable(self):
        self.rows[0].email = " "
        self.rows[1].status = LeadStatus.DO_NOT_CONTACT
        self.rows[2].geschaeftsfuehrer = ""
        await self.db.commit()
        quote = await build_shop_quote(self.db, **self.args)
        self.assertEqual(quote["available_count"], 3)
        premium = await build_shop_quote(self.db, **{**self.args, "quality_tier": "premium"})
        self.assertEqual(premium["available_count"], 2)

    async def test_snapshot_survives_mutation_and_email_failure(self):
        self.rows[0].company_name = "=DANGEROUS()"
        await self.db.commit()
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        await self.db.commit()
        await fulfill_database_order(self.db, order.id)
        self.assertEqual(order.status, "pending_payment")
        self.rows[0].company_name = "Changed after purchase"
        self.rows[1].status = LeadStatus.REJECTED
        order.status = "paid"
        await self.db.commit()
        with patch("app.services.database_shop_service._send_order_emails", AsyncMock(side_effect=RuntimeError("offline"))):
            await fulfill_database_order(self.db, order.id)
        self.assertEqual(order.status, "ready")
        text = "".join([part async for part in stream_shop_csv(order.filters_json["_shop_snapshot"])])
        self.assertIn("'=DANGEROUS()", text)
        self.assertNotIn("Changed after purchase", text)
        self.assertNotIn("Status;", text)
        self.assertNotIn("GF;", text)
        self.assertEqual(len(order.filters_json["_shop_snapshot"]), 5)
        order.download_expires_at = datetime.utcnow() - timedelta(days=1)
        self.assertFalse(order_status_public(order)["download_ready"])

    async def test_stale_price_rejected(self):
        with self.assertRaisesRegex(ValueError, "Preis"):
            await create_shop_order(self.db, **self.args, customer_email="buyer@example.com", expected_price_eur_cents=1)

    async def test_no_implicit_catalog_fallback(self):
        with patch.object(settings, "shop_catalog_tenant_slug", ""):
            with self.assertRaises(ValueError):
                await get_catalog_tenant(self.db)

    async def test_filter_and_email_validation(self):
        for change in ({"bundesland": "Unknown"}, {"city": "%"}, {"quality_tier": "unknown"}):
            with self.assertRaises(ValueError):
                await build_shop_quote(self.db, **{**self.args, **change})
        with self.assertRaises(ValueError):
            ShopCheckoutRequest(**self.args, customer_email="invalid@@example.com")

    async def test_resale_rights_are_explicit_for_every_source(self):
        from app.models.lead import DataSource
        for i, source in enumerate(DataSource):
            self.rows[i].source = source
            self.rows[i].resale_approved = False
        await self.db.commit()
        self.assertEqual((await build_shop_quote(self.db, **self.args))["available_count"], 0)
        self.assertEqual((await get_catalog_stats(self.db))["total"], 0)
        self.rows[0].resale_approved = True
        self.rows[0].resale_license_reference = " "
        await self.db.commit()
        self.assertEqual((await build_shop_quote(self.db, **self.args))["available_count"], 0)
        self.rows[0].resale_license_reference = "reviewed-test-rights"
        await self.db.commit()
        self.assertEqual((await build_shop_quote(self.db, **self.args))["available_count"], 1)

    async def test_recovery_reclaims_only_expired_lease(self):
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        order.status = "fulfilling"
        order.paid_at = datetime.utcnow()
        order.fulfillment_claim_token = "abandoned-worker"
        order.fulfillment_lease_expires_at = datetime.utcnow() + timedelta(minutes=5)
        await self.db.commit()
        self.assertEqual(await recover_database_orders(self.db), 0)
        order.fulfillment_lease_expires_at = datetime.utcnow() - timedelta(seconds=1)
        await self.db.commit()
        with patch.object(settings, "email_dispatch_mode", "resend"), patch("app.services.database_shop_service._send_order_emails", AsyncMock()) as mail:
            self.assertEqual(await recover_database_orders(self.db), 1)
            self.assertEqual(await recover_database_orders(self.db), 0)
            mail.assert_not_awaited()
        self.assertEqual(order.status, "ready")
        self.assertIsNone(order.fulfillment_claim_token)

    async def test_failed_missing_snapshot_and_notification_can_be_recovered(self):
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        saved_filters = order.filters_json
        order.filters_json = {}
        order.status = "paid"
        order.paid_at = datetime.utcnow()
        await self.db.commit()
        with patch("app.services.database_shop_service._notify_admin_failure", AsyncMock(side_effect=RuntimeError("offline"))):
            self.assertFalse(await fulfill_database_order(self.db, order.id))
        self.assertEqual(order.status, "failed")
        order.filters_json = saved_filters
        await self.db.commit()
        self.assertEqual(await recover_database_orders(self.db), 0)
        self.assertEqual(await recover_database_orders(self.db, include_failed=True), 1)
        self.assertEqual(order.status, "ready")

    async def test_duplicate_webhook_does_not_reset_ready_or_repeat_notification(self):
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        order.stripe_session_id = "cs_verified"
        await self.db.commit()
        with patch.object(settings, "email_dispatch_mode", "resend"), patch("app.services.database_shop_service._send_order_emails", AsyncMock()) as mail:
            await mark_order_paid(self.db, order.id, "cs_verified")
            completed_at = order.fulfilled_at
            await mark_order_paid(self.db, order.id, "cs_verified")
            self.assertEqual(order.status, "ready")
            self.assertEqual(order.fulfilled_at, completed_at)
            mail.assert_awaited_once()

    async def test_legacy_order_without_rights_requires_review(self):
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        order.filters_json = {k: v for k, v in order.filters_json.items() if k != "_resale_evidence"}
        order.status = "paid"
        await self.db.commit()
        self.assertFalse(await fulfill_database_order(self.db, order.id, notify=False))
        self.assertEqual(order.status, "failed")

    async def test_catalog_stats_and_quote_exclude_archived_and_missing_catalog(self):
        self.rows[0].archived_at = datetime.utcnow()
        self.rows[1].status = LeadStatus.CONTACTED
        await self.db.commit()
        self.assertEqual((await get_catalog_stats(self.db))["total"], 3)
        self.assertEqual((await build_shop_quote(self.db, **self.args))["available_count"], 3)
        with patch.object(settings, "shop_catalog_tenant_slug", "missing"):
            self.assertEqual(await get_catalog_stats(self.db), {"total": 0, "with_email": 0})

    async def test_export_uses_contact_email_when_primary_is_whitespace(self):
        self.rows[0].email = " "
        self.rows[0].contact_email = "contact@example.com"
        await self.db.commit()
        quote = await build_shop_quote(self.db, **self.args)
        self.assertTrue(all(row["has_email"] for row in quote["preview"]))
        order = await create_shop_order(self.db, **self.args, customer_email="buyer@example.com")
        values = [row["E-Mail"] for row in order.filters_json["_shop_snapshot"]]
        self.assertIn("contact@example.com", values)
