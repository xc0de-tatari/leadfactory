"""No external messages: durable provider status and safe retries."""
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.database import Base
from app.core.config import settings
from app.models.database_order import DatabaseOrder
from app.services.database_shop_service import send_order_confirmation, retry_order_confirmations

class ShopConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine=create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.db=async_sessionmaker(self.engine, expire_on_commit=False)()
        self.order=DatabaseOrder(order_number='LF-SYNTHETIC', customer_email='buyer@example.com',
            industry='Test', quantity_requested=5, deliver_quantity=5, price_eur_cents=1900,
            download_token='synthetic-token', status='ready', paid_at=datetime.utcnow(), filters_json={})
        self.db.add(self.order); await self.db.commit()
        self.mode=patch.object(settings,'email_dispatch_mode','resend');self.mode.start()
        self.admin=patch.object(settings,'shop_admin_email','');self.admin.start()
    async def asyncTearDown(self):
        self.mode.stop(); self.admin.stop(); await self.db.close(); await self.engine.dispose()
    async def test_provider_false_requires_review_without_revoking_download(self):
        with patch('app.services.database_shop_service.send_email',AsyncMock(return_value=(False,'offline'))):
            self.assertFalse(await send_order_confirmation(self.db,self.order.id))
        self.assertEqual(self.order.status,'ready'); self.assertEqual(self.order.confirmation_status,'unknown')
        self.assertEqual(await retry_order_confirmations(self.db),0)
        # Operator has checked the provider and deliberately requeued this order.
        self.order.confirmation_status='pending';await self.db.commit()
        with patch('app.services.database_shop_service.send_email',AsyncMock(return_value=(True,None))) as sender:
            self.assertEqual(await retry_order_confirmations(self.db),1)
            self.assertEqual(await retry_order_confirmations(self.db),0)
            sender.assert_awaited_once()
            self.assertNotIn('/api/shop/',sender.call_args.kwargs['body_html'])
        self.assertEqual(self.order.confirmation_status,'accepted');self.assertEqual(self.order.confirmation_attempts,2)
    async def test_uncertain_outcome_is_not_blindly_retried(self):
        with patch('app.services.database_shop_service.send_email',AsyncMock(side_effect=TimeoutError())):
            self.assertFalse(await send_order_confirmation(self.db,self.order.id))
        self.assertEqual(self.order.confirmation_status,'unknown')
        with patch('app.services.database_shop_service.send_email',AsyncMock()) as sender:
            self.assertEqual(await retry_order_confirmations(self.db),0);sender.assert_not_awaited()
    async def test_dry_run_never_marks_real_confirmation(self):
        with patch.object(settings,'email_dispatch_mode','dry_run'), patch('app.services.database_shop_service.send_email',AsyncMock()) as sender:
            self.assertFalse(await send_order_confirmation(self.db,self.order.id));sender.assert_not_awaited()
        self.assertEqual(self.order.confirmation_status,'pending')
    async def test_unpaid_or_inflight_order_cannot_send(self):
        self.order.paid_at=None;await self.db.commit()
        self.assertFalse(await send_order_confirmation(self.db,self.order.id))
        self.order.paid_at=datetime.utcnow();self.order.confirmation_status='sending';await self.db.commit()
        self.assertFalse(await send_order_confirmation(self.db,self.order.id))
