"""Billing — Plan-Aktivierung und Stripe-Session-Validierung."""

import unittest
import uuid
from datetime import date

from app.billing.plans import get_plan
from app.models.tenant import Tenant
from app.services.billing_service import activate_tenant_plan, init_pending_billing
from app.services.billing_stripe_service import subscription_checkout_paid


class TestActivateTenantPlan(unittest.TestCase):
    def _tenant(self) -> Tenant:
        t = Tenant(slug="test-ws", name="Test GmbH")
        t.id = uuid.uuid4()
        init_pending_billing(t)
        return t

    def test_activates_plan_and_grants_welcome_credits(self):
        tenant = self._tenant()
        plan = activate_tenant_plan(tenant, "growth")

        self.assertTrue(tenant.billing_active)
        self.assertEqual(tenant.plan_slug, "growth")
        self.assertEqual(tenant.bonus_discover_credits, plan.welcome_bonus_discover)
        self.assertEqual(tenant.bonus_mail_credits, plan.welcome_bonus_mails)
        self.assertTrue(tenant.welcome_credits_granted)
        self.assertEqual(tenant.discover_used, 0)
        self.assertEqual(tenant.billing_period_start, date.today().replace(day=1))

    def test_welcome_credits_not_granted_twice(self):
        tenant = self._tenant()
        activate_tenant_plan(tenant, "starter")
        first_bonus = tenant.bonus_discover_credits
        tenant.bonus_discover_credits = 3
        activate_tenant_plan(tenant, "agency")

        self.assertEqual(tenant.plan_slug, "agency")
        self.assertEqual(tenant.bonus_discover_credits, 3)
        self.assertNotEqual(tenant.bonus_discover_credits, get_plan("agency").welcome_bonus_discover)
        self.assertEqual(first_bonus, get_plan("starter").welcome_bonus_discover)


class TestSubscriptionCheckoutPaid(unittest.TestCase):
    def test_paid_subscription_session(self):
        session = {
            "mode": "subscription",
            "status": "complete",
            "payment_status": "paid",
        }
        self.assertTrue(subscription_checkout_paid(session))

    def test_unpaid_session_rejected(self):
        session = {
            "mode": "subscription",
            "status": "complete",
            "payment_status": "unpaid",
        }
        self.assertFalse(subscription_checkout_paid(session))

    def test_open_session_rejected(self):
        session = {
            "mode": "subscription",
            "status": "open",
            "payment_status": "unpaid",
        }
        self.assertFalse(subscription_checkout_paid(session))

    def test_payment_mode_rejected(self):
        session = {
            "mode": "payment",
            "status": "complete",
            "payment_status": "paid",
        }
        self.assertFalse(subscription_checkout_paid(session))


if __name__ == "__main__":
    unittest.main()
