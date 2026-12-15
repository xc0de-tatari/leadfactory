"""Offline authorization and Stripe-hosted portal safety."""
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from app.api.billing import require_billing_manager
from app.core.tenant import TenantContext
from app.models.tenant import TenantRole
from app.core.config import settings
from app.core.exceptions import AppError
from app.services.billing_stripe_service import create_customer_portal


class BillingPortalTests(unittest.IsolatedAsyncioTestCase):
    def test_member_cannot_manage_billing_in_production(self):
        with patch.object(settings, 'deploy_env', 'production'):
            for role in (TenantRole.MEMBER, None):
                with self.assertRaises(AppError) as exc:
                    require_billing_manager(TenantContext(uuid.uuid4(), 'test', 'Test', role=role))
                self.assertEqual(exc.exception.status_code, 403)
            for role in (TenantRole.OWNER, TenantRole.ADMIN):
                require_billing_manager(TenantContext(uuid.uuid4(), 'test', 'Test', role=role))

    async def test_portal_uses_only_persisted_customer_and_server_return(self):
        db = AsyncMock()
        tenant = SimpleNamespace(stripe_customer_id='cus_own')
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), \
             patch.object(settings, 'app_public_url', 'https://app.example.test'), \
             patch('stripe.billing_portal.Session.create', return_value={'url':'https://billing.stripe.com/p/session'}) as create:
            self.assertEqual(await create_customer_portal(db, tenant), 'https://billing.stripe.com/p/session')
            create.assert_called_once_with(customer='cus_own', return_url='https://app.example.test/app?billing=portal')
            db.commit.assert_awaited_once()

    async def test_missing_customer_never_calls_stripe(self):
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), patch('stripe.billing_portal.Session.create') as create:
            with self.assertRaises(AppError):
                await create_customer_portal(AsyncMock(), SimpleNamespace(stripe_customer_id=None))
            create.assert_not_called()

    async def test_production_uses_explicit_app_portal(self):
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), \
             patch.object(settings, 'deploy_env', 'production'), \
             patch.object(settings, 'stripe_portal_configuration_id', 'bpc_leadfactory'), \
             patch('stripe.billing_portal.Session.create', return_value={'url':'https://billing.stripe.com/p/session'}) as create:
            await create_customer_portal(AsyncMock(), SimpleNamespace(stripe_customer_id='cus_own'))
            self.assertEqual(create.call_args.kwargs['configuration'], 'bpc_leadfactory')

    async def test_production_never_falls_back_to_shared_account_portal(self):
        with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), \
             patch.object(settings, 'deploy_env', 'production'), \
             patch.object(settings, 'stripe_portal_configuration_id', ''), \
             patch('stripe.billing_portal.Session.create') as create:
            with self.assertRaises(AppError):
                await create_customer_portal(AsyncMock(), SimpleNamespace(stripe_customer_id='cus_own'))
            create.assert_not_called()

    async def test_untrusted_redirect_rejected(self):
        for url in ('https://evil.test', 'http://billing.stripe.com/x', 'https://billing.stripe.com.evil.test/x'):
            with patch.object(settings, 'stripe_secret_key', 'sk_test_mock'), \
                 patch('stripe.billing_portal.Session.create', return_value={'url':url}):
                with self.assertRaises(AppError):
                    await create_customer_portal(AsyncMock(), SimpleNamespace(stripe_customer_id='cus_own'))
