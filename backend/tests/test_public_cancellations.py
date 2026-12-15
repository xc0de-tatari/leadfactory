"""Public declarations: persistent receipt, no account enumeration or subscription mutation."""
import unittest
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, patch
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.database import get_db
from app.core.config import settings
from app.api.cancellations import router
from app.models.cancellation_request import CancellationRequest
from app.schemas.cancellation import CancellationSubmission
from app.services.cancellation_service import receive_cancellation, send_cancellation_receipt


class PublicCancellationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as con:
            await con.run_sync(CancellationRequest.__table__.create)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.db = self.factory()
        self.payload = {'request_id':str(uuid.uuid4()),'full_name':'Test Kundin','email':'kunde@example.com',
                        'contract_reference':'Workspace Muster','cancellation_type':'ordinary'}
        self.app = FastAPI()
        from app.middleware.enterprise import EnterpriseMiddleware
        self.app.add_middleware(EnterpriseMiddleware)
        self.app.include_router(router)
        from fastapi.exceptions import RequestValidationError
        from app.main import validation_error_handler
        self.app.add_exception_handler(RequestValidationError, validation_error_handler)
        from app.core.exceptions import AppError
        from fastapi.responses import JSONResponse
        @self.app.exception_handler(AppError)
        async def error(_, exc):
            return JSONResponse({'message':exc.message,'code':exc.code},status_code=exc.status_code)
        async def db_override():
            async with self.factory() as db:
                yield db
        self.app.dependency_overrides[get_db] = db_override
        self.client = AsyncClient(transport=ASGITransport(app=self.app),base_url='http://test')
        self.patches = [patch.object(settings,'email_dispatch_mode','resend'),
                        patch.object(settings,'email_from_default','billing@example.com'),
                        patch.object(settings,'billing_cancellation_admin_email','support@example.com')]
        for item in self.patches: item.start()

    async def asyncTearDown(self):
        for item in self.patches: item.stop()
        await self.client.aclose()
        await self.db.close()
        await self.engine.dispose()

    async def test_public_submit_no_login_persists_receipt_and_sends_only_once(self):
        with patch('app.services.cancellation_service.send_email',new_callable=AsyncMock,return_value=(True,None)) as send, \
             patch('stripe.Subscription.modify') as modify:
            response = await self.client.post('/api/cancellations',json=self.payload)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers.get('cache-control'), 'private, no-store')
            receipt=response.json()
            self.assertIn('jetzt kündigen',receipt['receipt_text'])
            self.assertIn('frühestmöglichen Zeitpunkt',receipt['receipt_text'])
            self.assertEqual(receipt['email_status'],'pending')
            repeated=await self.client.post('/api/cancellations',json=self.payload)
            self.assertEqual(repeated.json()['received_at'],receipt['received_at'])
            self.assertEqual(repeated.json()['email_status'],'accepted')
            self.assertEqual(send.await_count,2)  # customer and monitored operator mailbox
            modify.assert_not_called()
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(CancellationRequest)),1)

    async def test_changed_payload_same_request_key_rejected(self):
        await receive_cancellation(self.db,CancellationSubmission(**self.payload),'127.0.0.1')
        response=await self.client.post('/api/cancellations',json={**self.payload,'contract_reference':'another contract'})
        self.assertEqual(response.status_code,409)

    async def test_provider_failure_never_loses_receipt_or_blindly_retries(self):
        with patch('app.services.cancellation_service.send_email',new_callable=AsyncMock,side_effect=TimeoutError()) as send:
            first=await self.client.post('/api/cancellations',json=self.payload)
            second=await self.client.post('/api/cancellations',json=self.payload)
            self.assertEqual(first.status_code,200)
            self.assertEqual(second.json()['email_status'],'unknown')
            self.assertEqual(send.await_count,2)
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(CancellationRequest)),1)

    async def test_reason_honeypot_and_size_validation(self):
        for change in ({'cancellation_type':'extraordinary'}, {'website':'bot.example'}, {'full_name':'x'*161}):
            response=await self.client.post('/api/cancellations',json={**self.payload,**change})
            self.assertEqual(response.status_code,422)

    async def test_email_limit_and_idempotent_receipt_after_limit(self):
        for _ in range(5):
            await receive_cancellation(self.db,CancellationSubmission(**{**self.payload,'request_id':str(uuid.uuid4())}),'127.0.0.1')
        response=await self.client.post('/api/cancellations',json=self.payload)
        self.assertEqual(response.status_code,429)
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(CancellationRequest)),5)

    async def test_resolution_email_only_after_operator_processed(self):
        record=await receive_cancellation(self.db,CancellationSubmission(**self.payload),'127.0.0.1')
        with patch('app.services.cancellation_service.send_email',new_callable=AsyncMock,return_value=(True,None)) as send:
            self.assertFalse(await send_cancellation_receipt(self.db,record.id,'resolution'))
            send.assert_not_awaited()
            record.handling_status='processed'
            record.resolution_json={'effective_end_date':'2026-11-04','operator':'reviewer','subscription_action_completed':True}
            await self.db.commit()
            self.assertTrue(await send_cancellation_receipt(self.db,record.id,'resolution'))
            self.assertIn('2026-11-04',send.call_args.kwargs['body_text'])
