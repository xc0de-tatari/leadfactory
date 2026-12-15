"""Durable Stripe checkout claim regressions; no external requests."""
import asyncio
import copy
import threading
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import stripe
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.models.tenant import Tenant
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.billing_stripe_service import create_checkout_session


def checkout(sid='cs_one', status='open'):
    return stripe.StripeObject.construct_from({'id': sid, 'status': status, 'url': 'https://checkout.stripe.test/'+sid}, None)


class CheckoutClaimTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as connection:
            await connection.run_sync(Tenant.__table__.create)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.db = self.factory()
        self.tenant = Tenant(id=uuid.uuid4(), name='Test', slug='test', billing_active=False)
        self.db.add(self.tenant)
        await self.db.commit()
        self.config = patch.object(settings, 'stripe_secret_key', 'sk_test_mock_only')
        self.config.start()

    async def asyncTearDown(self):
        self.config.stop()
        await self.db.close()
        await self.engine.dispose()

    async def test_same_plan_reuses_session_and_other_plan_cannot_create(self):
        with patch('stripe.checkout.Session.create', return_value=checkout()) as create, \
             patch('stripe.checkout.Session.retrieve', return_value=checkout()):
            first = await create_checkout_session(self.db, self.tenant, 'starter')
            second = await create_checkout_session(self.db, self.tenant, 'starter')
            self.assertEqual(first, second)
            with self.assertRaises(AppError):
                await create_checkout_session(self.db, self.tenant, 'agency')
            create.assert_called_once()

    async def test_lost_response_retries_exact_payload_key_and_blocks_other_plan(self):
        with patch('stripe.checkout.Session.create', side_effect=[stripe.error.APIConnectionError('lost response'), checkout()]) as create:
            with self.assertRaises(AppError):
                await create_checkout_session(self.db, self.tenant, 'starter', customer_email='first@example.test')
            first = copy.deepcopy(create.call_args.kwargs)
            with self.assertRaises(AppError):
                await create_checkout_session(self.db, self.tenant, 'growth')
            self.assertEqual(create.call_count, 1)
            await create_checkout_session(self.db, self.tenant, 'starter', customer_email='changed@example.test')
            self.assertEqual(create.call_args.kwargs, first)

    async def test_confirmed_expiry_allows_new_plan_and_new_key(self):
        with patch('stripe.checkout.Session.create', side_effect=[checkout(), checkout('cs_two')]) as create, \
             patch('stripe.checkout.Session.retrieve', return_value=checkout(status='expired')):
            await create_checkout_session(self.db, self.tenant, 'starter')
            first_key = create.call_args.kwargs['idempotency_key']
            await create_checkout_session(self.db, self.tenant, 'growth')
            self.assertEqual(create.call_count, 2)
            self.assertNotEqual(first_key, create.call_args.kwargs['idempotency_key'])
            self.assertEqual(self.tenant.checkout_plan_slug, 'growth')

    async def test_unknown_old_attempt_requires_reconciliation(self):
        self.tenant.checkout_attempt_id = 'unknown-attempt'
        self.tenant.checkout_plan_slug = 'starter'
        self.tenant.checkout_request_json = {'mode': 'subscription'}
        self.tenant.checkout_attempt_started_at = datetime.utcnow()-timedelta(hours=24)
        await self.db.commit()
        with patch('stripe.checkout.Session.create') as create:
            with self.assertRaises(AppError) as exc:
                await create_checkout_session(self.db, self.tenant, 'starter')
            self.assertEqual(exc.exception.code, 'checkout_reconciliation_required')
            create.assert_not_called()

    async def test_network_call_has_no_open_transaction(self):
        def create(**kwargs):
            self.assertFalse(self.db.in_transaction())
            return checkout()
        with patch('stripe.checkout.Session.create', side_effect=create):
            await create_checkout_session(self.db, self.tenant, 'starter')

    async def test_concurrent_other_plan_rejected_while_stripe_response_pending(self):
        entered, release = threading.Event(), threading.Event()
        def create(**kwargs):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("test timed out")
            return checkout()
        with patch('stripe.checkout.Session.create', side_effect=create) as create_mock:
            first = asyncio.create_task(create_checkout_session(self.db, self.tenant, 'starter'))
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 3))
                async with self.factory() as second_db:
                    second_tenant = await second_db.get(Tenant, self.tenant.id)
                    with self.assertRaises(AppError) as exc:
                        await create_checkout_session(second_db, second_tenant, 'agency')
                    self.assertEqual(exc.exception.code, 'checkout_already_pending')
                self.assertEqual(create_mock.call_count, 1)
            finally:
                release.set()
                await first
