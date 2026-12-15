"""Tenant isolation and webhook authentication regressions; provider calls mocked."""
import base64
import hashlib
import hmac
import time
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.core.database import Base
from app.core.config import settings
from app.models.tenant import Tenant
from app.models.lead import Lead
from app.models.email_campaign import EmailSender, EmailCampaign, EmailCampaignStep
from app.models.email_domain import EmailSendingDomain, DomainVerificationStatus
from app.models.email_queue import EmailOutbox, EmailCampaignEnrollment, OutboxStatus
from app.models.campaign_reply import CampaignInboundUnmatched
from app.services.inbound_unmatched_service import list_unmatched, count_unmatched, _load_unmatched_for_tenant, infer_tenant_from_to_addresses, dismiss_unmatched
from app.services.resend_inbound_service import _resolve_from_outbox, process_resend_email_received, verify_resend_webhook_request
from app.services.resend_client import verify_webhook_signature, create_domain
from app.services.email_domain_service import add_domain
from app.services.resend_domain_webhook_service import apply_resend_domain_event


class WebhookAuthTests(unittest.TestCase):
    def test_no_unsigned_requests_even_in_production(self):
        with patch.object(settings, 'resend_webhook_secret', ''), patch.object(settings, 'deploy_env', 'production'):
            self.assertFalse(verify_resend_webhook_request(b'{}', {}))
        self.assertFalse(verify_webhook_signature(b'{}', svix_id='', svix_timestamp='', svix_signature='', secret=''))

    def test_valid_signature_and_stale_or_tampered_rejected(self):
        secret = b'a-random-test-secret-with-entropy'
        def signed(ts):
            content = f'event-123.{ts}.'.encode() + b'{}'
            signature = base64.b64encode(hmac.new(secret, content, hashlib.sha256).digest()).decode()
            return dict(svix_id='event-123', svix_timestamp=str(ts), svix_signature='v1,' + signature,
                        secret='whsec_' + base64.b64encode(secret).decode())
        current = signed(int(time.time()))
        self.assertTrue(verify_webhook_signature(b'{}', **current))
        self.assertFalse(verify_webhook_signature(b'{"forged":true}', **current))
        self.assertFalse(verify_webhook_signature(b'{}', **signed(int(time.time()) - 1000)))


class TenantInboundTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, expire_on_commit=False)
        self.a, self.b = uuid.uuid4(), uuid.uuid4()
        async with self.Session() as db:
            db.add_all([Tenant(id=self.a, slug='a', name='A'), Tenant(id=self.b, slug='b', name='B')])
            self.leads, self.senders, self.campaigns = [], [], []
            for n, tid in enumerate([self.a, self.b]):
                lead = Lead(tenant_id=tid, company_name='Shared prospect', email='prospect@example.org')
                sender = EmailSender(tenant_id=tid, from_email=f'{n}@agency.example.org')
                campaign = EmailCampaign(tenant_id=tid, name=f'Campaign {n}', steps=[EmailCampaignStep(subject='Hi')])
                db.add_all([lead, sender, campaign]); await db.flush()
                enr = EmailCampaignEnrollment(tenant_id=tid, lead_id=lead.id, campaign_id=campaign.id)
                db.add(enr); await db.flush()
                db.add(EmailOutbox(tenant_id=tid, lead_id=lead.id, campaign_id=campaign.id, enrollment_id=enr.id,
                    step_id=campaign.steps[0].id, sender_id=sender.id, to_email=lead.email, subject='Hi', body_html='Hi',
                    status=OutboxStatus.SENT, scheduled_at=datetime.utcnow(), sent_at=datetime.utcnow() + timedelta(minutes=n)))
                self.leads.append(lead); self.senders.append(sender); self.campaigns.append(campaign)
            self.unknown = CampaignInboundUnmatched(tenant_id=None, source_key='unknown', from_email='private@example.org',
                                                   to_emails=['unowned@example.org'], body_text='Confidential')
            self.owned = CampaignInboundUnmatched(tenant_id=self.a, source_key='owned', from_email='person@example.org', to_emails=['0@agency.example.org'])
            db.add_all([self.unknown, self.owned]); await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_unowned_inbox_not_readable_assignable_or_deletable(self):
        async with self.Session() as db:
            self.assertEqual([r['id'] for r in await list_unmatched(db, self.a)], [self.owned.id])
            self.assertEqual(await count_unmatched(db, self.b), 0)
            self.assertIsNone(await _load_unmatched_for_tenant(db, self.unknown.id, self.a))
            self.assertIsNone(await _load_unmatched_for_tenant(db, self.owned.id, self.b))
            self.assertFalse(await dismiss_unmatched(db, self.a, self.unknown.id))

    async def test_exact_mailbox_not_shared_domain_and_ambiguous_rejected(self):
        async with self.Session() as db:
            self.assertEqual(await infer_tenant_from_to_addresses(db, ['0@agency.example.org']), self.a)
            self.assertIsNone(await infer_tenant_from_to_addresses(db, ['unknown@agency.example.org']))
            self.assertIsNone(await infer_tenant_from_to_addresses(db, ['0@agency.example.org', '1@agency.example.org']))
            db.add(EmailSender(tenant_id=self.b, from_email='0@agency.example.org')); await db.commit()
            self.assertIsNone(await infer_tenant_from_to_addresses(db, ['0@agency.example.org']))

    async def test_same_prospect_routes_to_actual_recipient_not_latest_other_tenant(self):
        async with self.Session() as db:
            hit = await _resolve_from_outbox(db, 'prospect@example.org', self.a, ['0@agency.example.org'])
            self.assertEqual(hit[0].tenant_id, self.a)
            self.assertIsNone(await _resolve_from_outbox(db, 'prospect@example.org', self.a, ['1@agency.example.org']))
            with patch.object(settings, 'resend_api_key', ''), patch('app.services.resend_inbound_service.record_campaign_reply', AsyncMock(return_value={'ok': True})) as record:
                result = await process_resend_email_received(db, {'data': {'email_id': 'reply-a', 'from': 'prospect@example.org', 'to': ['0@agency.example.org']}})
                self.assertTrue(result['matched'])
                self.assertEqual(record.await_args.kwargs['tenant_id'], self.a)

    async def test_unknown_recipient_quarantined_even_if_prospect_exists(self):
        async with self.Session() as db:
            with patch.object(settings, 'resend_api_key', ''), patch('app.services.resend_inbound_service.record_campaign_reply', AsyncMock()) as record:
                result = await process_resend_email_received(db, {'data': {'email_id': 'quarantine', 'from': 'prospect@example.org', 'to': ['unknown@agency.example.org']}})
                self.assertFalse(result['matched']); record.assert_not_awaited()
            row = (await db.execute(select(CampaignInboundUnmatched).where(CampaignInboundUnmatched.source_key == 'resend:quarantine'))).scalar_one()
            self.assertIsNone(row.tenant_id)

    async def test_domain_claim_rejects_other_tenant_without_provider_call(self):
        async with self.Session() as db:
            domain = EmailSendingDomain(tenant_id=self.a, domain='owned.example.org', resend_domain_id='provider-a', status=DomainVerificationStatus.VERIFIED)
            db.add(domain); await db.commit()
            with patch('app.services.email_domain_service.create_domain', AsyncMock()) as create:
                with self.assertRaisesRegex(ValueError, 'bereits zugeordnet'):
                    await add_domain(db, self.b, 'Owned.Example.org')
                create.assert_not_awaited()
                self.assertEqual((await add_domain(db, self.a, 'owned.example.org')).id, domain.id)
                create.assert_not_awaited()

    async def test_domain_webhook_does_not_claim_by_name(self):
        async with self.Session() as db:
            db.add(EmailSendingDomain(tenant_id=self.a, domain='pending.example.org'))
            await db.commit()
            self.assertIsNone(await apply_resend_domain_event(db, resend_domain_id='unknown-id', domain_name='pending.example.org', status='verified'))

    async def test_feedback_suppresses_only_exact_provider_message_tenant(self):
        from app.services.resend_feedback_service import process_resend_feedback
        from app.models.email_suppression import EmailSuppression
        async with self.Session() as db:
            row = (await db.execute(select(EmailOutbox).where(EmailOutbox.tenant_id == self.a))).scalar_one()
            row.merge_snapshot = {"provider": "resend", "provider_message_id": "actual-provider-id"}
            await db.commit()
            event = {"type": "email.complained", "data": {"email_id": "actual-provider-id", "to": ["prospect@example.org"]}}
            self.assertTrue((await process_resend_feedback(db, event))['suppressed'])
            self.assertTrue((await process_resend_feedback(db, event))['duplicate'])
            suppressions = list((await db.execute(select(EmailSuppression))).scalars())
            self.assertEqual(len(suppressions), 1)
            self.assertEqual(suppressions[0].tenant_id, self.a)
            enrollments = list((await db.execute(select(EmailCampaignEnrollment))).scalars())
            self.assertEqual(next(e for e in enrollments if e.tenant_id == self.a).status.value, 'unsubscribed')
            self.assertEqual(next(e for e in enrollments if e.tenant_id == self.b).status.value, 'active')

    async def test_unknown_ambiguous_and_wrong_recipient_feedback_never_suppresses(self):
        from app.services.resend_feedback_service import process_resend_feedback
        from app.models.email_suppression import EmailSuppression
        async with self.Session() as db:
            event = {"type": "email.bounced", "data": {"email_id": "unknown", "to": ["prospect@example.org"]}}
            with self.assertRaises(ValueError):
                await process_resend_feedback(db, event)
            rows = list((await db.execute(select(EmailOutbox))).scalars())
            rows[0].merge_snapshot = {"provider": "resend", "provider_message_id": "known"}
            await db.commit()
            event['data'] = {"email_id": "known", "to": ["wrong@example.org"]}
            with self.assertRaises(ValueError):
                await process_resend_feedback(db, event)
            rows[1].merge_snapshot = {"provider": "resend", "provider_message_id": "known"}
            await db.commit()
            event['data']['to'] = ['prospect@example.org']
            with self.assertRaises(ValueError):
                await process_resend_feedback(db, event)
            self.assertEqual(list((await db.execute(select(EmailSuppression))).scalars()), [])

    async def test_live_sender_exact_idna_owned_verification_required(self):
        from app.services.email_sender_service import sender_send_error
        async with self.Session() as db:
            db.add(EmailSendingDomain(tenant_id=self.a, domain='BÜCHER.de', resend_domain_id='owned-provider-id', status=DomainVerificationStatus.VERIFIED))
            await db.commit()
            self.senders[0].from_email = 'sender@xn--bcher-kva.de'
            self.senders[1].from_email = 'sender@xn--bcher-kva.de'
            with patch.object(settings, 'email_dispatch_mode', 'resend'):
                self.assertIsNone(await sender_send_error(db, self.senders[0], self.a))
                self.assertIsNotNone(await sender_send_error(db, self.senders[1], self.b))
                self.senders[0].from_email = 'sender@sub.xn--bcher-kva.de'
                self.assertIsNotNone(await sender_send_error(db, self.senders[0], self.a))
                self.senders[0].from_email = 'sender@xn--bcher-kva.de'
                db.add(EmailSendingDomain(tenant_id=self.b, domain='xn--bcher-kva.de', resend_domain_id='other-provider-id', status=DomainVerificationStatus.VERIFIED))
                await db.commit()
                self.assertIsNotNone(await sender_send_error(db, self.senders[0], self.a))


class ProviderDomainReuseTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_provider_domain_is_not_reused_for_new_claim(self):
        import httpx
        client = AsyncMock()
        client.post.return_value = httpx.Response(409, json={'message': 'Domain already exists'})
        client.__aenter__.return_value = client
        with patch('app.services.resend_client.httpx.AsyncClient', return_value=client), \
             patch.object(settings, 'resend_api_key', 'fake'), \
             patch('app.services.resend_client.find_best_resend_domain', AsyncMock()) as lookup:
            with self.assertRaisesRegex(ValueError, 'administrative Zuordnung'):
                await create_domain('existing.example.org')
            lookup.assert_not_awaited()

    async def test_successful_provider_response_preserves_message_id_for_feedback(self):
        import httpx
        from app.services.resend_client import send_via_resend
        client = AsyncMock()
        client.post.return_value = httpx.Response(200, json={'id': 'real-response-id'})
        client.__aenter__.return_value = client
        metadata = {}
        with patch('app.services.resend_client.httpx.AsyncClient', return_value=client), patch.object(settings, 'resend_api_key', 'fake'):
            result = await send_via_resend(to_email='person@example.org', from_email='sender@example.org',
                from_name='Sender', subject='Test', body_html='Test', delivery_metadata=metadata)
            self.assertEqual(result, (True, None))
            self.assertEqual(metadata, {'provider': 'resend', 'provider_message_id': 'real-response-id'})
