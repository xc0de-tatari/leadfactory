"""Offline contract evidence and inclusive pricing checks."""
import unittest
import uuid
import stripe
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.models.tenant import Tenant
from app.models.database_order import DatabaseOrder
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from pydantic import ValidationError
from app.core.exceptions import AppError
from app.core.config import settings
from app.schemas.database_shop import ShopCheckoutRequest
from app.services.consumer_checkout import acceptance_snapshot, acceptance_confirmation, TERMS_VERSION
from app.services.database_shop_stripe_service import create_database_shop_checkout
from app.services.billing_stripe_service import create_checkout_session

ACCEPTANCE = dict(terms_version=TERMS_VERSION, terms_accepted=True, immediate_delivery=True, withdrawal_acknowledged=True)

class TestConsumerCheckout(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as connection:
            await connection.run_sync(Tenant.__table__.create)
            await connection.run_sync(DatabaseOrder.__table__.create)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()

    def session(self):
        return stripe.StripeObject.construct_from({'id':'cs_mock','status':'open','url':'https://mock'}, None)

    def test_missing_false_stale_or_coerced_acceptance_rejected(self):
        for key in ('terms_accepted', 'immediate_delivery', 'withdrawal_acknowledged'):
            for value in (False, 1, 'true', None):
                with self.assertRaises(AppError):
                    acceptance_snapshot(**{**ACCEPTANCE, key: value})
        with self.assertRaises(AppError):
            acceptance_snapshot(**{**ACCEPTANCE, 'terms_version': 'old'})
        with self.assertRaises(ValidationError):
            ShopCheckoutRequest(checkout_request_id=str(uuid.uuid4()), industry='Elektro', customer_email='buyer@example.com', **{**ACCEPTANCE, 'immediate_delivery': 'true'})

    def test_durable_copy_has_all_consents_and_full_conditions(self):
        snapshot = acceptance_snapshot(**ACCEPTANCE)
        text = acceptance_confirmation(SimpleNamespace(filters_json={'_checkout_acceptance': snapshot}))
        self.assertIn('Muster-Widerrufsformular', text)
        self.assertIn('Muster GmbH', text)
        self.assertIn(TERMS_VERSION, text)
        self.assertEqual(len(snapshot['consents']), 3)
        self.assertIn('accepted_at', snapshot)

    async def test_shop_preserves_quoted_gross_total_and_stores_evidence(self):
        request_id = str(uuid.uuid4())
        order = DatabaseOrder(order_number='LF1', city='Berlin', bundesland=None,
                              industry='Elektro', quality_tier='email', deliver_quantity=5, quantity_requested=5,
                              customer_email='buyer@example.com', price_eur_cents=499,
                              download_token='token', filters_json={'_shop_snapshot': [1]},
                              status='pending_payment', checkout_request_id=request_id)
        async def create_order(*args, **kwargs):
            self.db.add(order)
            await self.db.flush()
            return order
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), patch('app.services.database_shop_stripe_service.create_shop_order', side_effect=create_order), patch('stripe.checkout.Session.create', return_value=self.session()) as create:
            await create_database_shop_checkout(self.db, checkout_request_id=request_id, industry='Elektro', bundesland=None, city='Berlin', quantity=5, quality_tier='email', customer_email='buyer@example.com', **ACCEPTANCE)
            args=create.call_args.kwargs
            self.assertEqual(args['line_items'][0]['price_data']['tax_behavior'], 'inclusive')
            self.assertEqual(args['line_items'][0]['price_data']['unit_amount'],499)
            self.assertNotIn('automatic_tax',args)
            self.assertIn('_checkout_acceptance',order.filters_json)
            self.assertEqual(order.filters_json['_shop_snapshot'],[1])

    async def test_nonterminal_subscription_blocks_new_payment(self):
        tenant=Tenant(slug='test',name='Test',billing_active=False,stripe_subscription_id='sub_existing')
        self.db.add(tenant)
        await self.db.commit()
        with patch.object(settings,'stripe_secret_key','sk_test_mock'), patch('stripe.Subscription.retrieve', return_value={'status':'past_due'}), patch('stripe.checkout.Session.create') as create:
            with self.assertRaises(AppError):
                await create_checkout_session(self.db,tenant,'starter')
            create.assert_not_called()

    async def test_terminal_subscription_allows_checkout(self):
        tenant=Tenant(slug='test',name='Test',billing_active=False,stripe_subscription_id='sub_old')
        self.db.add(tenant)
        await self.db.commit()
        with patch.object(settings,'stripe_secret_key','sk_test_mock'), patch('stripe.Subscription.retrieve',return_value={'status':'canceled'}), patch('stripe.checkout.Session.create', return_value=self.session()) as create:
            self.assertEqual(await create_checkout_session(self.db,tenant,'starter'),'https://mock')
            self.assertEqual(create.call_args.kwargs['line_items'][0]['price_data']['tax_behavior'],'inclusive')
            self.assertIn('idempotency_key',create.call_args.kwargs)
