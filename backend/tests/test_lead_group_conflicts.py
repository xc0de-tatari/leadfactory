"""Offline regressions for production folder-name uniqueness and CORS-visible conflicts."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.main import app
from app.core.database import Base, get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.core.exceptions import ConflictError
from app.models.tenant import Tenant
from app.models.lead_group import LeadGroup
from app.services.lead_group_service import create_group


class TestLeadGroupConflicts(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.tenant = Tenant(slug='folder-conflict-test', name='Synthetic')
        self.other = Tenant(slug='other-folder-test', name='Synthetic other')
        self.db.add_all([self.tenant, self.other]); await self.db.commit()
        async def database():
            yield self.db
        app.dependency_overrides[get_db] = database
        app.dependency_overrides[get_tenant_context] = lambda: TenantContext(self.tenant.id, self.tenant.slug, self.tenant.name)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://offline.test',
                                       headers={'Origin': 'https://offline-frontend.test'})

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_tenant_context, None)
        await self.db.close(); await self.engine.dispose()

    async def test_repeat_create_is_cors_visible_409_and_does_not_mix_groups(self):
        body={'name': 'Logistik & Transport · München', 'saved_filter': {'tags': ['run-1']}}
        first=await self.client.post('/api/lead-groups', json=body)
        self.assertEqual(first.status_code, 201)
        repeat=await self.client.post('/api/lead-groups', json={**body, 'saved_filter': {'tags': ['run-2']}})
        self.assertEqual(repeat.status_code, 409)
        self.assertEqual(repeat.json()['code'], 'lead_group_name_conflict')
        self.assertIn('access-control-allow-origin', repeat.headers)
        groups=list((await self.db.execute(select(LeadGroup))).scalars())
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].saved_filter, {'tags': ['run-1']})
        other=await create_group(self.db, self.other.id, name=body['name'])
        self.assertNotEqual(other.id, first.json()['id'])

    async def test_concurrent_insert_constraint_is_translated_and_session_usable(self):
        await create_group(self.db, self.tenant.id, name='Same name')
        # Simulate both concurrent prechecks seeing an available name. The real DB
        # uniqueness constraint must still prevent the second commit and map to409.
        with patch('app.services.lead_group_service.ensure_group_name_available', AsyncMock(return_value='Same name')):
            with self.assertRaises(ConflictError) as error:
                await create_group(self.db, self.tenant.id, name='Same name')
        self.assertEqual(error.exception.code, 'lead_group_name_conflict')
        await self.db.refresh(self.tenant)
        await create_group(self.db, self.tenant.id, name='Different name')
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(LeadGroup)), 2)

    async def test_rename_collision409_and_same_name_allowed(self):
        first=await create_group(self.db,self.tenant.id,name='First')
        second=await create_group(self.db,self.tenant.id,name='Second')
        response=await self.client.patch(f'/api/lead-groups/{second.id}',json={'name':'First'})
        self.assertEqual(response.status_code,409)
        self.assertIn('access-control-allow-origin',response.headers)
        response=await self.client.patch(f'/api/lead-groups/{first.id}',json={'name':'First'})
        self.assertEqual(response.status_code,200)

    async def test_blank_and_overlong_names_fail_before_insert(self):
        for name in ('   ','a'*121):
            response=await self.client.post('/api/lead-groups',json={'name':name})
            self.assertEqual(response.status_code,400)
