"""Shop retry safety without external payments or catalog dependencies."""
import copy
import unittest
import uuid
from unittest.mock import AsyncMock, patch

import stripe
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import select, func
from app.models.database_order import DatabaseOrder
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.consumer_checkout import TERMS_VERSION
from app.services.database_shop_stripe_service import create_database_shop_checkout
from app.schemas.database_shop import ShopCheckoutRequest


def checkout(status='open'):
    return stripe.StripeObject.construct_from({'id': 'cs_shop', 'status': status,
                                               'url': 'https://checkout.stripe.test/shop'}, None)


class ShopCheckoutClaimTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as connection:
            await connection.run_sync(DatabaseOrder.__table__.create)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.args = dict(checkout_request_id=str(uuid.uuid4()), industry='Software', bundesland=None, city=None,
                         quantity=5, quality_tier='basis', customer_email='buyer@example.test',
                         expected_price_eur_cents=1900, terms_version=TERMS_VERSION, terms_accepted=True,
                         immediate_delivery=True, withdrawal_acknowledged=True)
        self.config = patch.object(settings, 'stripe_secret_key', 'sk_test_mock_only')
        self.config.start()
        async def create_order(db, **kwargs):
            row = DatabaseOrder(checkout_request_id=kwargs['checkout_request_id'],
                order_number='LF-'+uuid.uuid4().hex[:8], customer_email=kwargs['customer_email'],
                industry=kwargs['industry'], quantity_requested=kwargs['quantity'],
                quality_tier=kwargs['quality_tier'], price_eur_cents=1900, deliver_quantity=5,
                download_token=uuid.uuid4().hex, status='pending_payment', filters_json={})
            db.add(row)
            await db.flush()
            return row
        self.creator = patch('app.services.database_shop_stripe_service.create_shop_order', side_effect=create_order)
        self.create_order = self.creator.start()

    async def asyncTearDown(self):
        self.creator.stop()
        self.config.stop()
        await self.db.close()
        await self.engine.dispose()

    async def test_same_request_reuses_order_and_session(self):
        with patch('stripe.checkout.Session.create', return_value=checkout()) as create, \
             patch('stripe.checkout.Session.retrieve', return_value=checkout()):
            first, url = await create_database_shop_checkout(self.db, **self.args)
            second, second_url = await create_database_shop_checkout(self.db, **self.args)
            self.assertEqual(first.id, second.id)
            self.assertEqual(url, second_url)
            create.assert_called_once()
            self.create_order.assert_called_once()

    async def test_lost_response_reuses_order_and_frozen_payload(self):
        with patch('stripe.checkout.Session.create', side_effect=[stripe.error.APIConnectionError('lost'), checkout()]) as create:
            with self.assertRaises(AppError):
                await create_database_shop_checkout(self.db, **self.args)
            payload = copy.deepcopy(create.call_args.kwargs)
            await create_database_shop_checkout(self.db, **self.args)
            self.assertEqual(payload, create.call_args.kwargs)
            self.assertEqual(await self.db.scalar(select(func.count()).select_from(DatabaseOrder)), 1)

    async def test_changed_cart_with_same_key_is_rejected(self):
        with patch('stripe.checkout.Session.create', return_value=checkout()) as create:
            await create_database_shop_checkout(self.db, **self.args)
            with self.assertRaises(AppError) as exc:
                await create_database_shop_checkout(self.db, **{**self.args, 'quantity': 10})
            self.assertEqual(exc.exception.code, 'checkout_request_conflict')
            create.assert_called_once()

    async def test_confirmed_expiry_requires_new_request_id(self):
        with patch('stripe.checkout.Session.create', return_value=checkout()) as create, \
             patch('stripe.checkout.Session.retrieve', return_value=checkout('expired')):
            await create_database_shop_checkout(self.db, **self.args)
            with self.assertRaises(AppError) as exc:
                await create_database_shop_checkout(self.db, **self.args)
            self.assertEqual(exc.exception.code, 'checkout_expired')
            create.assert_called_once()

    async def test_paid_order_does_not_create_another_checkout(self):
        with patch('stripe.checkout.Session.create', return_value=checkout()) as create:
            order, _ = await create_database_shop_checkout(self.db, **self.args)
            order.status = 'ready'
            await self.db.commit()
            with self.assertRaises(AppError) as exc:
                await create_database_shop_checkout(self.db, **self.args)
            self.assertEqual(exc.exception.code, 'checkout_already_completed')
            create.assert_called_once()

    def test_schema_requires_valid_request_uuid(self):
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            ShopCheckoutRequest(**{**self.args, 'checkout_request_id': 'not-a-uuid'})
