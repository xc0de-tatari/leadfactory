"""Scheduling and multi-tenant queue progress; all mail transports mocked."""
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from app.models.email_campaign import EmailCampaign, EmailCampaignStep, CampaignStatus
from app.models.email_queue import EmailOutbox, EmailCampaignEnrollment, OutboxStatus, EnrollmentStatus
from app.models.tenant import Tenant
from app.services import email_dispatcher
from app.services.campaign_activation_service import schedule_campaign, get_campaign_calendar
from app.services.campaign_service import schedule_pending_steps, load_campaign
from tests import test_email_eligibility as fixtures


class CampaignDateSchemaTests(unittest.TestCase):
    def test_create_update_and_schedule_convert_iso_offsets_to_naive_utc(self):
        from app.schemas.email_campaign import EmailCampaignCreate, EmailCampaignUpdate, CampaignScheduleRequest
        for model in (EmailCampaignCreate, EmailCampaignUpdate, CampaignScheduleRequest):
            for stamp in ('2027-06-01T12:00:00+02:00', '2027-06-01T10:00:00Z'):
                with self.subTest(model=model.__name__, stamp=stamp):
                    value = model.model_validate({'name': 'Test', 'scheduled_start_at': stamp,
                                                  'scheduled_end_at': '2027-06-02T10:00:00Z'})
                    self.assertEqual(value.scheduled_start_at, datetime(2027, 6, 1, 10))
                    self.assertEqual(value.scheduled_end_at, datetime(2027, 6, 2, 10))

    def test_response_dates_explicitly_identify_utc(self):
        from app.schemas.email_campaign import CampaignCalendarItem, CampaignCalendarResponse, EmailCampaignResponse
        c = dict(id=1, name='Test', status='scheduled', timezone='Europe/Berlin', max_per_day=100,
                 scheduled_start_at=datetime(2027,6,1,10), scheduled_end_at=None)
        for model in (CampaignCalendarItem, EmailCampaignResponse):
            value = model.model_validate({**c, 'lead_filter': {}, 'created_at': datetime(2027,1,1),
                                           'updated_at': datetime(2027,1,1)})
            data = value.model_dump(mode='json')
            self.assertEqual(data['scheduled_start_at'], '2027-06-01T10:00:00+00:00')
            self.assertIsNone(data['scheduled_end_at'])
        calendar = CampaignCalendarResponse(from_date=datetime(2027,1,1), to_date=datetime(2027,2,1), items=[])
        self.assertTrue(calendar.model_dump(mode='json')['from_date'].endswith('+00:00'))


class CampaignScheduleSafetyTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.DispatchSafetyTests.asyncSetUp
    asyncTearDown = fixtures.DispatchSafetyTests.asyncTearDown

    async def test_iso_timezone_schedule_preserves_instant_and_clamps_cap(self):
        start = (datetime.now(timezone.utc) + timedelta(days=1)).astimezone(timezone(timedelta(hours=2)))
        end = start + timedelta(hours=3)
        with patch.object(email_dispatcher.settings, 'outreach_max_campaign_per_day', 250):
            async with self.Session() as db:
                result = await schedule_campaign(db, self.campaign.id, self.tid,
                    scheduled_start_at=start, scheduled_end_at=end, enroll_now=False, max_per_day=999999)
                c = await db.get(EmailCampaign, self.campaign.id)
                self.assertEqual(c.scheduled_start_at, start.astimezone(timezone.utc).replace(tzinfo=None))
                self.assertEqual(c.scheduled_end_at, end.astimezone(timezone.utc).replace(tzinfo=None))
                self.assertEqual(c.max_per_day, 250)
                self.assertEqual(datetime.fromisoformat(result['scheduled_start_at']), start)
                calendar = await get_campaign_calendar(db, self.tid, from_date=start-timedelta(days=1), to_date=end)
                self.assertEqual(len(calendar['items']), 1)
                self.assertIsNotNone(calendar['items'][0]['scheduled_start_at'].tzinfo)

    async def test_invalid_end_rejected_without_changing_campaign(self):
        start = datetime.now(timezone.utc) + timedelta(days=1)
        async with self.Session() as db:
            with self.assertRaisesRegex(ValueError, 'Endzeit'):
                await schedule_campaign(db, self.campaign.id, self.tid,
                    scheduled_start_at=start, scheduled_end_at=start-timedelta(hours=1))
            self.assertIsNone((await db.get(EmailCampaign, self.campaign.id)).scheduled_start_at)

    async def test_expired_active_campaign_cancels_pending_without_transport(self):
        async with self.Session() as db:
            (await db.get(EmailCampaign, self.campaign.id)).scheduled_end_at = datetime.utcnow()-timedelta(seconds=1)
            await db.commit()
        with patch.object(email_dispatcher.settings, 'email_dispatch_mode', 'resend'), \
             patch.object(email_dispatcher, 'AsyncSessionLocal', self.Session), \
             patch.object(email_dispatcher, 'process_scheduled_jobs', AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, 'process_scheduled_campaigns', AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, 'send_email', AsyncMock()) as transport:
            self.assertEqual(await email_dispatcher.process_outbox_batch(), 0)
            transport.assert_not_awaited()
        async with self.Session() as db:
            self.assertEqual((await db.get(EmailCampaign, self.campaign.id)).status, CampaignStatus.COMPLETED)
            self.assertEqual((await db.get(EmailOutbox, self.row.id)).status, OutboxStatus.CANCELLED)
            self.assertEqual((await db.get(EmailCampaignEnrollment, self.enr.id)).status, EnrollmentStatus.COMPLETED)

    async def test_expired_campaign_cannot_enqueue_more_steps(self):
        async with self.Session() as db:
            c = await load_campaign(db, self.campaign.id, self.tid)
            c.scheduled_end_at = datetime.utcnow()-timedelta(seconds=1)
            self.assertEqual(await schedule_pending_steps(db, c, self.tid), 0)
            self.assertEqual(c.status, CampaignStatus.COMPLETED)

    async def test_blocked_oldest_row_does_not_starve_next_tenant(self):
        blocked_tid = uuid.uuid4()
        async with self.Session() as db:
            db.add(Tenant(id=blocked_tid, slug='blocked', name='Blocked'))
            blocked_campaign = EmailCampaign(tenant_id=blocked_tid, name='Blocked', status=CampaignStatus.ACTIVE,
                max_per_day=1, steps=[EmailCampaignStep(subject='Old', body_html='Old')])
            db.add(blocked_campaign)
            await db.flush()
            db.add(EmailOutbox(tenant_id=blocked_tid, campaign_id=blocked_campaign.id,
                enrollment_id=self.enr.id, lead_id=self.lead.id, sender_id=self.sender.id,
                step_id=blocked_campaign.steps[0].id, to_email='old@example.org',
                subject='Old', body_html='Old', status=OutboxStatus.PENDING,
                scheduled_at=datetime.utcnow()-timedelta(days=2)))
            await db.commit()
        async def cap(db, campaign):
            return campaign.tenant_id != blocked_tid
        with patch.object(email_dispatcher.settings, 'email_dispatch_mode', 'resend'), \
             patch.object(email_dispatcher, 'AsyncSessionLocal', self.Session), \
             patch.object(email_dispatcher, 'process_scheduled_jobs', AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, 'process_scheduled_campaigns', AsyncMock(return_value=0)), \
             patch.object(email_dispatcher, '_campaign_under_daily_cap', AsyncMock(side_effect=cap)), \
             patch.object(email_dispatcher, 'assert_mail_send_allowed', AsyncMock()), \
             patch.object(email_dispatcher, 'record_mail_sent', AsyncMock()), \
             patch.object(email_dispatcher, 'with_unsubscribe_footer', return_value=('body', 'text')), \
             patch.object(email_dispatcher, 'send_email', AsyncMock(return_value=(True,None))) as transport:
            self.assertEqual(await email_dispatcher.process_outbox_batch(batch_size=1), 0)
            self.assertEqual(await email_dispatcher.process_outbox_batch(batch_size=1), 1)
            transport.assert_awaited_once()
            self.assertEqual(transport.call_args.kwargs['to_email'], self.lead.email)


if __name__ == '__main__':
    unittest.main()
