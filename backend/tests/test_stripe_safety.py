"""No-network payment regression tests."""
import unittest
import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.billing.database_shop_pricing import calculate_shop_price
from app.core.exceptions import AppError
from app.models.tenant import Tenant
from app.services.billing_service import assert_billing_active, ensure_billing_period
from app.services.billing_stripe_service import _apply_subscription_state, activate_subscription_from_session
from app.services.database_shop_stripe_service import handle_database_shop_checkout


class PricingTests(unittest.TestCase):
    def test_price_never_decreases_for_more_leads(self):
        for tier in ('basis', 'email', 'premium'):
            previous = 0
            for quantity in range(5, 10001):
                price = calculate_shop_price(quantity, available_count=quantity, quality_tier=tier)
                self.assertGreaterEqual(price.price_eur_cents, previous)
                previous = price.price_eur_cents

    def test_graduated_boundaries(self):
        for quantity, cents in ((249, 2988), (250, 2998), (499, 5488), (500, 5496),
                                (999, 9488), (1000, 9494), (2499, 18488), (2500, 18493)):
            self.assertEqual(calculate_shop_price(quantity, available_count=quantity).price_eur_cents, cents)


class ShopPaymentTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.order = SimpleNamespace(id=uuid.uuid4(), stripe_session_id='cs_paid', price_eur_cents=1900)
        self.session = dict(mode='payment', status='complete', payment_status='paid', id='cs_paid',
                            amount_total=1900, currency='eur', client_reference_id=str(self.order.id),
                            metadata={'order_type': 'database_shop', 'order_id': str(self.order.id)})
        self.db = AsyncMock()
        self.db.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: self.order)

    async def test_unpaid_and_open_never_fulfill(self):
        for key, value in [('payment_status', 'unpaid'), ('status', 'open'), ('mode', 'subscription')]:
            with patch('app.services.database_shop_stripe_service.mark_order_paid', new_callable=AsyncMock) as mark:
                await handle_database_shop_checkout(self.db, {**self.session, key: value})
                mark.assert_not_awaited()

    async def test_wrong_amount_currency_session_or_order_never_fulfill(self):
        for key, value in [('amount_total', 1), ('currency', 'usd'), ('id', 'cs_other'),
                           ('client_reference_id', str(uuid.uuid4()))]:
            with patch('app.services.database_shop_stripe_service.mark_order_paid', new_callable=AsyncMock) as mark:
                with self.assertRaises(AppError):
                    await handle_database_shop_checkout(self.db, {**self.session, key: value})
                mark.assert_not_awaited()

    async def test_exact_paid_session_fulfills(self):
        with patch('app.services.database_shop_stripe_service.mark_order_paid', new_callable=AsyncMock) as mark:
            await handle_database_shop_checkout(self.db, self.session)
            mark.assert_awaited_once_with(self.db, self.order.id, 'cs_paid')

    async def test_subscription_sync_rejects_shop_session(self):
        with self.assertRaises(AppError):
            await activate_subscription_from_session(self.db, self.session, expected_tenant_id=uuid.uuid4())


class SubscriptionTests(unittest.IsolatedAsyncioTestCase):
    def tenant(self):
        return Tenant(slug='test', name='Test', billing_active=True, stripe_subscription_id='sub_test',
                      stripe_subscription_status='active', subscription_period_end=datetime.utcnow()+timedelta(days=5),
                      discover_used=4, mails_sent_period=20)

    def test_cancelled_and_past_due_revoke(self):
        for status in ('canceled', 'past_due', 'unpaid', 'incomplete'):
            tenant = self.tenant()
            _apply_subscription_state(tenant, {'status': status,
                'current_period_end': (datetime.utcnow()+timedelta(days=5)).timestamp()})
            self.assertFalse(tenant.billing_active)

    def test_expired_period_blocks_even_without_webhook(self):
        tenant = self.tenant()
        tenant.subscription_period_end = datetime.utcnow()-timedelta(seconds=1)
        with self.assertRaises(AppError):
            assert_billing_active(tenant)

    async def test_calendar_month_does_not_reset_paid_subscription(self):
        tenant = self.tenant()
        tenant.billing_period_start = (datetime.utcnow()-timedelta(days=32)).date()
        await ensure_billing_period(AsyncMock(), tenant)
        self.assertEqual(tenant.discover_used, 4)
        self.assertEqual(tenant.mails_sent_period, 20)

    def test_duplicate_subscription_update_preserves_usage(self):
        tenant = self.tenant()
        start = datetime.utcnow()-timedelta(days=2)
        tenant.billing_period_start = start.date()
        _apply_subscription_state(tenant, {'status': 'active', 'current_period_start': start.timestamp(),
            'current_period_end': (datetime.utcnow()+timedelta(days=5)).timestamp()})
        self.assertEqual(tenant.discover_used, 4)
        self.assertTrue(tenant.billing_active)
