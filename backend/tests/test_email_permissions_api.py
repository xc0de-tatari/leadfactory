"""Audited evidence and signed unsubscribe; entirely local with no transport."""
import json
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch
import httpx
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.api.email_permissions import router
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.models.tenant import Tenant
from app.models.lead import Lead, LeadStatus
from app.models.audit_log import AuditLog
from app.models.email_suppression import EmailSuppression
from app.services.email_permission_service import unsubscribe_token, decode_unsubscribe_token, with_unsubscribe_footer


class EmailPermissionApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, expire_on_commit=False)
        self.tid, self.actor = uuid.uuid4(), uuid.uuid4()
        async with self.Session() as db:
            db.add(Tenant(id=self.tid, slug='permissions-test', name='Test'))
            self.lead = Lead(tenant_id=self.tid, company_name='Test', email='person@example.org', status=LeadStatus.NEW)
            db.add(self.lead); await db.commit()
        from app.api.routes import router as leads_router
        self.app = FastAPI(); self.app.include_router(router); self.app.include_router(leads_router)
        async def db_override():
            async with self.Session() as db:
                yield db
        self.app.dependency_overrides[get_db] = db_override
        self.app.dependency_overrides[get_tenant_context] = lambda: TenantContext(self.tid, 'test', 'Test', self.actor)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://local.test')
        self.secret = patch.object(settings, 'email_unsubscribe_secret', 'test-only-signing-secret-' * 3)
        self.secret.start()

    async def asyncTearDown(self):
        self.secret.stop(); await self.client.aclose(); await self.engine.dispose()

    async def test_grant_audits_actor_scope_and_requires_confirmation(self):
        path = f'/api/email-permissions/{self.lead.id}'
        payload = {'status': 'granted', 'evidence_reference': 'actual-proof-123', 'granted_at': '2020-01-01T00:00:00Z'}
        self.assertEqual((await self.client.put(path, json=payload)).status_code, 422)
        payload['confirmed'] = True
        result = await self.client.put(path, json=payload)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['permission']['recorded_by'], str(self.actor))
        self.assertTrue((await self.client.get(path)).json()['eligible'])
        async with self.Session() as db:
            audit = (await db.execute(select(AuditLog))).scalar_one()
            self.assertEqual(audit.user_id, self.actor)
            self.assertEqual(audit.action, 'email_permission.granted')
            self.assertEqual(json.loads(audit.meta_json)['after']['email'], self.lead.email)

    async def test_foreign_tenant_cannot_read_or_grant(self):
        self.app.dependency_overrides[get_tenant_context] = lambda: TenantContext(uuid.uuid4(), 'other', 'Other', self.actor)
        self.assertEqual((await self.client.get(f'/api/email-permissions/{self.lead.id}')).status_code, 404)
        response = await self.client.put(f'/api/email-permissions/{self.lead.id}', json={
            'status': 'granted', 'evidence_reference': 'proof', 'granted_at': '2020-01-01T00:00:00Z', 'confirmed': True})
        self.assertEqual(response.status_code, 404)

    async def test_unsubscribe_get_read_only_post_idempotent_and_signed(self):
        token = unsubscribe_token(self.tid, self.lead.id, self.lead.email)
        path = f'/api/email-permissions/unsubscribe?token={token}'
        self.assertEqual((await self.client.get(path)).status_code, 200)
        async with self.Session() as db:
            self.assertIsNone((await db.execute(select(EmailSuppression))).scalar_one_or_none())
        self.assertEqual((await self.client.post(path)).status_code, 200)
        self.assertEqual((await self.client.post(path)).status_code, 200)
        async with self.Session() as db:
            suppression = (await db.execute(select(EmailSuppression))).scalar_one()
            self.assertEqual(suppression.tenant_id, self.tid)
            self.assertEqual(suppression.email, self.lead.email)
            lead = await db.get(Lead, self.lead.id)
            self.assertEqual(lead.custom_fields['email_marketing_permission']['status'], 'revoked')
            self.assertEqual(lead.custom_fields['email_marketing_permission']['recorded_by'], 'signed-recipient-link')
        self.assertEqual((await self.client.post(path + 'x')).status_code, 400)

    async def test_footer_requires_explicit_config_and_contains_scoped_signed_link(self):
        with patch.object(settings, 'email_public_api_url', ''):
            with self.assertRaises(ValueError):
                with_unsubscribe_footer(self.tid, self.lead.id, self.lead.email, 'Body', None)
        with patch.object(settings, 'email_public_api_url', 'https://api.example.org'):
            body, text = with_unsubscribe_footer(self.tid, self.lead.id, self.lead.email, 'Body', 'Text')
            self.assertIn('Hier abmelden', body)
            token = text.split('token=')[1].strip()
            self.assertEqual(decode_unsubscribe_token(token), (self.tid, self.lead.id, self.lead.email))
            with patch.object(settings, 'email_unsubscribe_secret', ''):
                with self.assertRaises(ValueError):
                    with_unsubscribe_footer(self.tid, self.lead.id, self.lead.email, 'Body', None)

    async def test_future_or_naive_consent_time_rejected(self):
        for date in ['2099-01-01T00:00:00Z', '2020-01-01T00:00:00']:
            response = await self.client.put(f'/api/email-permissions/{self.lead.id}', json={
                'status': 'granted', 'evidence_reference': 'proof', 'granted_at': date, 'confirmed': True})
            self.assertEqual(response.status_code, 422)

    async def test_generic_create_cannot_import_permission(self):
        for supplied in ({"status": "granted"}, None):
            response = await self.client.post('/api/leads', json={
                "company_name": "Other", "email": "other@example.org",
                "custom_fields": {"email_marketing_permission": supplied}})
            self.assertEqual(response.status_code, 422)
            self.assertIn('/api/email-permissions/', response.text)

    async def test_generic_update_cannot_grant_change_or_clear_permission(self):
        path = f'/api/leads/{self.lead.id}'
        forged = {"status": "granted", "evidence_reference": "forged"}
        response = await self.client.patch(path, json={"custom_fields": {"email_marketing_permission": forged}})
        self.assertEqual(response.status_code, 422)
        grant = await self.client.put(f'/api/email-permissions/{self.lead.id}', json={
            "status": "granted", "evidence_reference": "real-evidence-reference",
            "granted_at": "2020-01-01T00:00:00Z", "confirmed": True})
        self.assertEqual(grant.status_code, 200)
        saved = grant.json()['permission']
        for supplied in (forged, None, {}, {**saved, "status": "revoked"}):
            response = await self.client.patch(path, json={"custom_fields": {"email_marketing_permission": supplied}})
            self.assertEqual(response.status_code, 422)
        for replacement in ({"unrelated": "allowed"}, {}, None, {"email_marketing_permission": saved, "unrelated": "same"}):
            response = await self.client.patch(path, json={"custom_fields": replacement})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['custom_fields']['email_marketing_permission'], saved)
        async with self.Session() as db:
            audits = list((await db.execute(select(AuditLog))).scalars())
            self.assertEqual(len(audits), 1)
            self.assertEqual(audits[0].action, 'email_permission.granted')
