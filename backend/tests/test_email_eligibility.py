"""No network: consent and queued-send regressions."""
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.core.database import Base
from app.models.tenant import Tenant
from app.models.lead import Lead, LeadStatus
from app.models.email_campaign import EmailCampaign, EmailCampaignStep, EmailSender, CampaignStatus
from app.models.email_queue import EmailOutbox, EmailCampaignEnrollment, OutboxStatus, EnrollmentStatus
from app.models.email_suppression import EmailSuppression, SuppressionReason
from app.models.email_domain import EmailSendingDomain, DomainVerificationStatus
from app.services.email_eligibility_service import marketing_permission_error
from app.services import email_dispatcher
from app.services.campaign_service import send_campaign_test_email


def permission(tid, email):
    return {"email_marketing_permission": {
        "status": "granted", "channel": "email_marketing", "tenant_id": str(tid),
        "email": email, "granted_at": "2020-01-01T00:00:00Z", "evidence_reference": "doi-event-123",
    }}


class PermissionTests(unittest.TestCase):
    def test_purchased_address_and_legal_basis_do_not_authorize(self):
        tid = uuid.uuid4()
        lead = Lead(tenant_id=tid, company_name="Test", email="user@example.org", status=LeadStatus.NEW,
                    gdpr_legal_basis="berechtigtes Interesse")
        self.assertIsNotNone(marketing_permission_error(lead, tid, lead.email))

    def test_evidence_scope_revocation_expiry(self):
        tid = uuid.uuid4()
        lead = Lead(tenant_id=tid, company_name="Test", email="user@example.org", status=LeadStatus.NEW)
        lead.custom_fields = permission(tid, lead.email)
        self.assertIsNone(marketing_permission_error(lead, tid, lead.email))
        for key, value in [("tenant_id", str(uuid.uuid4())), ("email", "other@example.org"),
                           ("channel", "phone"), ("evidence_reference", ""), ("granted_at", "2099-01-01T00:00:00Z"),
                           ("revoked_at", "2021-01-01T00:00:00Z"), ("expires_at", "2021-01-01T00:00:00Z")]:
            with self.subTest(key=key):
                lead.custom_fields = permission(tid, lead.email)
                lead.custom_fields["email_marketing_permission"][key] = value
                self.assertIsNotNone(marketing_permission_error(lead, tid, lead.email))
        lead.custom_fields = permission(tid, lead.email)
        self.assertIsNotNone(marketing_permission_error(lead, tid, "old@example.org"))
        lead.archived_at = datetime.utcnow()
        self.assertIsNotNone(marketing_permission_error(lead, tid, lead.email))


class DispatchSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, expire_on_commit=False)
        self.tid = uuid.uuid4()
        async with self.Session() as db:
            db.add(Tenant(id=self.tid, slug="dispatch-test", name="Test"))
            db.add(EmailSendingDomain(tenant_id=self.tid, domain="example.org",
                resend_domain_id="verified-test-domain", status=DomainVerificationStatus.VERIFIED))
            self.lead = Lead(tenant_id=self.tid, company_name="Test", email="user@example.org", status=LeadStatus.NEW,
                             custom_fields=permission(self.tid, "user@example.org"))
            self.sender = EmailSender(tenant_id=self.tid, from_email="sender@example.org", is_active=True, daily_limit=10)
            self.campaign = EmailCampaign(tenant_id=self.tid, name="Test", status=CampaignStatus.ACTIVE,
                                         max_per_day=10, steps=[EmailCampaignStep(subject="Hello", body_html="Hi")])
            db.add_all([self.lead, self.sender, self.campaign]); await db.flush()
            self.campaign.sender_ids = [self.sender.id]
            self.enr = EmailCampaignEnrollment(tenant_id=self.tid, campaign_id=self.campaign.id, lead_id=self.lead.id,
                                               status=EnrollmentStatus.ACTIVE, next_send_at=datetime.utcnow())
            db.add(self.enr); await db.flush()
            self.row = EmailOutbox(tenant_id=self.tid, campaign_id=self.campaign.id, enrollment_id=self.enr.id,
                                  lead_id=self.lead.id, step_id=self.campaign.steps[0].id, sender_id=self.sender.id,
                                  to_email=self.lead.email, subject="Hello", body_html="Hi", status=OutboxStatus.PENDING,
                                  scheduled_at=datetime.utcnow() - timedelta(minutes=1))
            db.add(self.row); await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _dispatch(self):
        with patch.object(email_dispatcher.settings, "email_unsubscribe_secret", "test-secret-" * 4), \
             patch.object(email_dispatcher.settings, "email_public_api_url", "https://api.example.org"), \
             patch.object(email_dispatcher.settings, "email_dispatch_mode", "resend"), \
             patch.object(email_dispatcher, "AsyncSessionLocal", self.Session), \
             patch.object(email_dispatcher, "process_scheduled_campaigns", AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, "process_scheduled_jobs", AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, "send_email", AsyncMock(return_value=(True, None))) as transport, \
             patch.object(email_dispatcher, "assert_mail_send_allowed", AsyncMock()), \
             patch.object(email_dispatcher, "record_mail_sent", AsyncMock()):
            result = await email_dispatcher.process_outbox_batch()
            return result, transport.await_count

    async def test_unsubscribe_after_queueing_cancels_before_transport(self):
        async with self.Session() as db:
            db.add(EmailSuppression(tenant_id=self.tid, email=" USER@EXAMPLE.ORG ", reason=SuppressionReason.UNSUBSCRIBE))
            await db.commit()
        self.assertEqual(await self._dispatch(), (0, 0))
        async with self.Session() as db:
            self.assertEqual((await db.get(EmailOutbox, self.row.id)).status, OutboxStatus.CANCELLED)

    async def test_bounce_on_lead_blocks_new_email(self):
        async with self.Session() as db:
            db.add(EmailSuppression(tenant_id=self.tid, email="old@example.org", lead_id=self.lead.id, reason=SuppressionReason.BOUNCE))
            await db.commit()
        self.assertEqual(await self._dispatch(), (0, 0))

    async def test_foreign_sender_cannot_be_used(self):
        async with self.Session() as db:
            (await db.get(EmailSender, self.sender.id)).tenant_id = uuid.uuid4()
            await db.commit()
        self.assertEqual(await self._dispatch(), (0, 0))

    async def test_missing_enrollment_cannot_send(self):
        async with self.Session() as db:
            (await db.get(EmailOutbox, self.row.id)).enrollment_id = 99999
            await db.commit()
        self.assertEqual(await self._dispatch(), (0, 0))

    async def test_valid_permission_reaches_mock_transport(self):
        self.assertEqual(await self._dispatch(), (1, 1))

    async def test_test_email_cannot_bypass_suppression(self):
        async with self.Session() as db:
            db.add(EmailSuppression(tenant_id=self.tid, email=self.lead.email, reason=SuppressionReason.UNSUBSCRIBE))
            await db.commit()
            with patch("app.services.email_transport.send_email", AsyncMock()) as transport:
                with self.assertRaisesRegex(ValueError, "Sperrliste"):
                    await send_campaign_test_email(db, self.campaign.id, self.tid, self.lead.id)
                transport.assert_not_awaited()

    async def test_test_email_cannot_bypass_sender_quota(self):
        async with self.Session() as db:
            (await db.get(EmailSender, self.sender.id)).daily_limit = 0
            await db.commit()
            with patch("app.services.email_transport.send_email", AsyncMock()) as transport:
                with self.assertRaisesRegex(ValueError, "Tageslimit"):
                    await send_campaign_test_email(db, self.campaign.id, self.tid, self.lead.id)
                transport.assert_not_awaited()

    async def test_dry_run_does_not_consume_outbox(self):
        with patch.object(email_dispatcher.settings, "email_dispatch_mode", "dry_run"), \
             patch.object(email_dispatcher, "AsyncSessionLocal", self.Session), \
             patch.object(email_dispatcher, "process_scheduled_jobs", AsyncMock(return_value=1)) as jobs, \
             patch.object(email_dispatcher, "process_scheduled_campaigns", AsyncMock()) as campaigns, \
             patch.object(email_dispatcher, "send_email", AsyncMock()) as transport:
            self.assertEqual(await email_dispatcher.process_outbox_batch(), 0)
            jobs.assert_awaited_once()
            campaigns.assert_not_awaited()
            transport.assert_not_awaited()
        async with self.Session() as db:
            self.assertEqual((await db.get(EmailOutbox, self.row.id)).status, OutboxStatus.PENDING)

    async def test_signed_unsubscribe_cancels_pending_and_enrollment(self):
        from app.services.email_permission_service import unsubscribe_token, apply_unsubscribe
        with patch.object(email_dispatcher.settings, "email_unsubscribe_secret", "test-secret-" * 4):
            token = unsubscribe_token(self.tid, self.lead.id, self.lead.email)
            async with self.Session() as db:
                await apply_unsubscribe(db, token)
                self.assertEqual((await db.get(EmailOutbox, self.row.id)).status, OutboxStatus.CANCELLED)
                self.assertEqual((await db.get(EmailCampaignEnrollment, self.enr.id)).status, EnrollmentStatus.UNSUBSCRIBED)

    async def test_live_dispatch_blocks_sender_domain_revoked_after_queueing(self):
        from sqlalchemy import select
        async with self.Session() as db:
            domain = (await db.execute(select(EmailSendingDomain))).scalar_one()
            domain.status = DomainVerificationStatus.FAILED
            await db.commit()
        self.assertEqual(await self._dispatch(), (0, 0))

    async def test_live_test_send_blocks_sender_previously_created_in_dry_run(self):
        async with self.Session() as db:
            sender = await db.get(EmailSender, self.sender.id)
            sender.from_email = "arbitrary@unowned.example.org"
            await db.commit()
            with patch.object(email_dispatcher.settings, "email_dispatch_mode", "resend"), \
                 patch("app.services.email_transport.send_email", AsyncMock()) as transport:
                with self.assertRaisesRegex(ValueError, "nicht eindeutig zugeordnet"):
                    await send_campaign_test_email(db, self.campaign.id, self.tid, self.lead.id)
                transport.assert_not_awaited()
