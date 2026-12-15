"""Isolated database tests; no payment, mail, or external Auth requests."""
import unittest
import uuid
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.database import Base
from app.core.tenant import TenantContext
from app.models.tenant import Tenant, TenantMember
from app.models.database_order import DatabaseOrder
from app.models.lead import Lead
from app.models.lead_group import LeadGroupMember
from app.services.supabase_admin import SupabaseAuthUser
from app.services.purchase_workspace_service import import_purchase

class PurchaseImportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.user = SupabaseAuthUser(uuid.uuid4(), 'buyer@example.com', 'Buyer', True)
        self.tenant = Tenant(slug='buyer', name='Buyer')
        self.other = Tenant(slug='other', name='Other')
        self.db.add_all([self.tenant, self.other])
        await self.db.flush()
        self.db.add_all([TenantMember(tenant_id=t.id, user_id=self.user.id) for t in [self.tenant, self.other]])
        self.ctx = TenantContext(self.tenant.id, 'buyer', 'Buyer', self.user.id)
        self.order = DatabaseOrder(order_number='LF-TEST', customer_email='buyer@example.com', industry='Test',
            quantity_requested=2, deliver_quantity=2, price_eur_cents=100, download_token='test-token',
            status='ready', paid_at=datetime.utcnow(), filters_json={'_shop_snapshot': [
                {'Firma': 'Snapshot company', 'E-Mail': 'same@example.com', 'Stadt': 'Berlin'},
                {'Firma': 'Repeated row', 'E-Mail': 'same@example.com', 'Stadt': 'Berlin'}]})
        self.db.add(self.order)
        await self.db.commit()
    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()
    async def test_atomic_dedup_and_repeat_without_permission(self):
        result = await import_purchase(self.db, 'test-token', self.ctx, self.user)
        self.assertEqual((result['imported'], result['duplicates']), (1, 1))
        lead = (await self.db.execute(select(Lead))).scalar_one()
        self.assertEqual(lead.company_name, 'Snapshot company')
        self.assertIsNone(lead.gdpr_legal_basis)
        self.assertFalse(lead.resale_approved)
        self.assertNotIn('email_marketing_permission', lead.custom_fields)
        repeated = await import_purchase(self.db, 'test-token', self.ctx, self.user)
        self.assertTrue(repeated['already_imported'])
        self.assertEqual(repeated['group_id'], result['group_id'])
        self.assertEqual((await self.db.execute(select(func.count()).select_from(LeadGroupMember))).scalar_one(), 1)
    async def test_purchase_cannot_be_claimed_by_second_workspace(self):
        await import_purchase(self.db, 'test-token', self.ctx, self.user)
        other = TenantContext(self.other.id, 'other', 'Other', self.user.id)
        with self.assertRaises(HTTPException) as err:
            await import_purchase(self.db, 'test-token', other, self.user)
        self.assertEqual(err.exception.status_code, 409)
    async def test_buyer_email_membership_and_confirmation_required(self):
        for user in [SupabaseAuthUser(self.user.id, 'wrong@example.com', None, True),
                     SupabaseAuthUser(self.user.id, 'buyer@example.com', None, False),
                     SupabaseAuthUser(uuid.uuid4(), 'buyer@example.com', None, True)]:
            with self.assertRaises(HTTPException):
                await import_purchase(self.db, 'test-token', self.ctx, user)
        self.assertEqual((await self.db.execute(select(func.count()).select_from(Lead))).scalar_one(), 0)
    async def test_unpaid_or_incomplete_snapshots_blocked(self):
        self.order.paid_at = None
        await self.db.commit()
        with self.assertRaises(HTTPException):
            await import_purchase(self.db, 'test-token', self.ctx, self.user)
        self.order.paid_at = datetime.utcnow()
        self.order.filters_json = {'_shop_snapshot': [{'Firma': 'Only one'}]}
        await self.db.commit()
        with self.assertRaises(HTTPException):
            await import_purchase(self.db, 'test-token', self.ctx, self.user)
    async def test_existing_workspace_contact_preserved(self):
        self.db.add(Lead(tenant_id=self.tenant.id, company_name='Existing', email='same@example.com',
                         notes='Keep notes', gdpr_legal_basis='Existing documented basis'))
        await self.db.commit()
        result = await import_purchase(self.db, 'test-token', self.ctx, self.user)
        self.assertEqual(result['imported'], 0)
        lead = (await self.db.execute(select(Lead))).scalar_one()
        self.assertEqual(lead.notes, 'Keep notes')
        self.assertEqual(lead.gdpr_legal_basis, 'Existing documented basis')
