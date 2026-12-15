"""Versioned SaaS declarations and fail-closed confirmation, without network."""
import copy
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
import stripe
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.tenant import Tenant
from app.models.subscription_contract import SubscriptionContract
from app.services.subscription_contract_service import (
    TERMS_VERSION, acceptance_snapshot, contract_confirmation_text, production_contract_ready,
    confirm_contract_before_activation,
)
from app.services.billing_stripe_service import create_checkout_session, activate_subscription_from_session


class SubscriptionContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as con:
            await con.run_sync(Tenant.__table__.create)
            await con.run_sync(SubscriptionContract.__table__.create)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.tenant = Tenant(slug='test', name='Test', billing_active=False)
        self.db.add(self.tenant)
        await self.db.commit()
        self.mail_config = patch.object(settings, 'email_dispatch_mode', 'resend')
        self.mail_config.start()
        self.evidence = acceptance_snapshot(plan_slug='starter', terms_version=TERMS_VERSION,
                                           terms_accepted=True, early_service_requested=True)

    async def asyncTearDown(self):
        self.mail_config.stop()
        await self.db.close()
        await self.engine.dispose()

    def test_requires_explicit_strict_current_declarations(self):
        for value in (False, 1, 'true', None):
            with self.assertRaises(AppError):
                acceptance_snapshot(plan_slug='starter', terms_version=TERMS_VERSION,
                                    terms_accepted=value, early_service_requested=True)
        with self.assertRaises(AppError):
            acceptance_snapshot(plan_slug='starter', terms_version='stale', terms_accepted=True, early_service_requested=True)
        self.assertIn('lässt Ihr Widerrufsrecht nicht erlöschen', self.evidence['terms_text'])
        self.assertIn('vierzehn', self.evidence['terms_text'])

    async def test_production_closed_before_stripe_until_provider_readiness(self):
        with patch.object(settings, 'deploy_env', 'production'), \
             patch.object(settings, 'billing_subscription_contracts_approved', False), \
             patch('stripe.checkout.Session.create') as create:
            self.assertFalse(production_contract_ready())
            with self.assertRaises(AppError) as exc:
                await create_checkout_session(self.db, self.tenant, 'starter', contract_acceptance=self.evidence)
            self.assertEqual(exc.exception.code, 'subscription_contract_not_ready')
            create.assert_not_called()

    def test_readiness_requires_current_version_and_delivery_credentials(self):
        with patch.object(settings, 'billing_subscription_contracts_approved', True),              patch.object(settings, 'billing_subscription_approved_version', TERMS_VERSION),              patch.object(settings, 'billing_cancellation_url', 'https://example.test/kuendigen'), \
             patch.object(settings, 'billing_cancellation_admin_email', 'support@example.test'),              patch.object(settings, 'email_dispatch_mode', 'resend'),              patch.object(settings, 'resend_api_key', 'mock'),              patch.object(settings, 'email_from_default', 'billing@example.test'):
            self.assertTrue(production_contract_ready())
            with patch.object(settings, 'billing_subscription_approved_version', 'old'):
                self.assertFalse(production_contract_ready())
            with patch.object(settings, 'resend_api_key', ''):
                self.assertFalse(production_contract_ready())

    async def prepare(self):
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), \
             patch('stripe.checkout.Session.create', return_value=stripe.StripeObject.construct_from(
                 {'id':'cs_contract','status':'open','url':'https://checkout.stripe.test/x'},None)):
            await create_checkout_session(self.db, self.tenant, 'starter', contract_acceptance=self.evidence)
        record = (await self.db.execute(select(SubscriptionContract))).scalar_one()
        session = dict(id='cs_contract',mode='subscription',status='complete',payment_status='paid',
                       currency='eur',amount_total=7900,subscription='sub_new',customer='cus_new',
                       customer_details={'email':'buyer@example.test'},client_reference_id=str(self.tenant.id),
                       metadata={'tenant_id':str(self.tenant.id),'plan_slug':'starter','checkout_attempt_id':record.checkout_attempt_id})
        return record, session

    async def test_retry_keeps_original_evidence_and_confirmation_failure_blocks_access(self):
        record, session = await self.prepare()
        original = copy.deepcopy(record.evidence_json)
        with patch('stripe.checkout.Session.retrieve', return_value=stripe.StripeObject.construct_from(
                {'id':'cs_contract','status':'open','url':'https://checkout.stripe.test/x'},None)), \
             patch.object(settings,'stripe_secret_key','sk_test_mock'):
            await create_checkout_session(self.db,self.tenant,'starter',contract_acceptance={**self.evidence,'accepted_at':'changed'})
        await self.db.refresh(record)
        self.assertEqual(record.evidence_json, original)
        with patch('stripe.Subscription.retrieve', return_value={'id':'sub_new','customer':'cus_new','status':'active',
                'current_period_start':datetime.utcnow().timestamp(),
                'current_period_end':(datetime.utcnow()+timedelta(days=30)).timestamp()}), \
             patch('app.services.subscription_contract_service.send_email', new_callable=AsyncMock, return_value=(False,'offline')):
            with self.assertRaises(AppError) as exc:
                await activate_subscription_from_session(self.db, session)
            self.assertEqual(exc.exception.code,'subscription_confirmation_reconciliation')
        await self.db.refresh(self.tenant)
        self.assertFalse(self.tenant.billing_active)
        self.assertIsNone(self.tenant.stripe_subscription_id)
        await self.db.refresh(record)
        self.assertIsNone(record.confirmation_sent_at)

    async def test_confirmation_contains_frozen_contract_and_is_not_resent_after_success(self):
        record, session = await self.prepare()
        with patch('app.services.subscription_contract_service.send_email', new_callable=AsyncMock, return_value=(True,None)) as send:
            await confirm_contract_before_activation(self.db, session)
            await confirm_contract_before_activation(self.db, session)
            send.assert_awaited_once()
            body = send.call_args.kwargs['body_text']
            self.assertIn(record.evidence_json['terms_text'],body)
            self.assertIn('79 EUR',body)
            self.assertIn('Muster-Widerrufsformular',body)
        self.assertIsNotNone(record.confirmation_sent_at)

    async def test_unknown_send_is_not_retried_automatically(self):
        record, session = await self.prepare()
        with patch('app.services.subscription_contract_service.send_email', new_callable=AsyncMock, side_effect=TimeoutError('unknown')) as send:
            for _ in range(2):
                with self.assertRaises(AppError):
                    await confirm_contract_before_activation(self.db, session)
            send.assert_awaited_once()
        await self.db.refresh(record)
        self.assertEqual(record.confirmation_status, 'unknown')
        self.assertIsNone(record.confirmation_sent_at)

    async def test_crash_after_claim_requires_reconciliation(self):
        record, session = await self.prepare()
        record.confirmation_status = 'sending'
        record.confirmation_attempt_started_at = datetime.utcnow()-timedelta(minutes=10)
        await self.db.commit()
        with patch('app.services.subscription_contract_service.send_email', new_callable=AsyncMock) as send:
            with self.assertRaises(AppError):
                await confirm_contract_before_activation(self.db, session)
            send.assert_not_awaited()
        self.assertEqual(record.confirmation_status, 'unknown')
