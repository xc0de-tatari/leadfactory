"""Offline authorization and seat-limit regressions using an isolated database."""
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.core.config import settings
from app.core.database import Base
from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.core.tenant import TenantContext, get_tenant_context
from app.models.tenant import Tenant, TenantMember, TenantRole
from app.services.team_service import invite_member, update_member, remove_member


class TenantSecurityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.auth = patch.object(settings, 'tenant_auth_mode', 'jwt')
        self.auth.start()
        self.workspace = Tenant(slug='own', name='Own', billing_active=True, plan_slug='growth')
        self.other = Tenant(slug='other', name='Other')
        self.db.add_all([self.workspace, self.other])
        await self.db.flush()
        self.user = uuid.uuid4()
        self.owner = TenantMember(tenant_id=self.workspace.id, user_id=self.user,
                                  role=TenantRole.OWNER, email='owner@example.com')
        self.foreign = TenantMember(tenant_id=self.other.id, user_id=uuid.uuid4(), role=TenantRole.OWNER)
        self.db.add_all([self.owner, self.foreign])
        await self.db.flush()
        self.context = TenantContext(self.workspace.id, 'own', 'Own', self.user, TenantRole.OWNER)

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()
        self.auth.stop()

    async def test_explicit_foreign_unknown_or_empty_selection_denied(self):
        with patch('app.core.tenant._verify_supabase_user', AsyncMock(return_value=self.user)):
            for slug in ('other', 'nonexistent', ''):
                with self.assertRaises(HTTPException) as error:
                    await get_tenant_context(self.db, slug, 'Bearer test')
                self.assertEqual(error.exception.status_code, 403)

    async def test_own_selection_and_no_header_resolve_membership(self):
        with patch('app.core.tenant._verify_supabase_user', AsyncMock(return_value=self.user)):
            for slug in ('own', None):
                result = await get_tenant_context(self.db, slug, 'Bearer test')
                self.assertEqual(result.tenant_id, self.workspace.id)

    async def test_cross_workspace_member_cannot_be_updated_or_removed(self):
        with self.assertRaises(NotFoundError):
            await update_member(self.db, self.context, self.foreign.id, display_name='changed')
        with self.assertRaises(NotFoundError):
            await remove_member(self.db, self.context, self.foreign.id)

    async def test_admin_cannot_edit_owner_profile_without_role_change(self):
        admin = TenantContext(self.workspace.id, 'own', 'Own', uuid.uuid4(), TenantRole.ADMIN)
        with self.assertRaises(ForbiddenError):
            await update_member(self.db, admin, self.owner.id, display_name='changed')

    async def test_last_owner_cannot_be_demoted(self):
        with self.assertRaises(AppError) as error:
            await update_member(self.db, self.context, self.owner.id, role='member')
        self.assertEqual(error.exception.code, 'last_owner')

    async def test_full_plan_blocks_before_external_invitation(self):
        self.workspace.plan_slug = 'starter'
        with patch('app.services.team_service.invite_user_by_email', new_callable=AsyncMock) as invite:
            with self.assertRaises(AppError) as error:
                await invite_member(self.db, self.context, email='new@example.com', role='member')
            self.assertEqual(error.exception.code, 'plan_user_limit')
            invite.assert_not_awaited()

    async def test_inactive_plan_blocks_before_external_invitation(self):
        self.workspace.billing_active = False
        with patch('app.services.team_service.invite_user_by_email', new_callable=AsyncMock) as invite:
            with self.assertRaises(AppError) as error:
                await invite_member(self.db, self.context, email='new@example.com', role='member')
            self.assertEqual(error.exception.code, 'billing_inactive')
            invite.assert_not_awaited()

    async def test_growth_seat_can_be_added_but_duplicate_sends_no_invite(self):
        auth_user = SimpleNamespace(id=uuid.uuid4(), email='new@example.com', display_name=None)
        with patch('app.services.team_service.invite_user_by_email', AsyncMock(return_value=auth_user)) as invite:
            member, invited = await invite_member(self.db, self.context, email=auth_user.email, role='member')
            self.assertTrue(invited)
            self.assertEqual(member.tenant_id, self.workspace.id)
            with self.assertRaises(AppError) as error:
                await invite_member(self.db, self.context, email='NEW@example.com', role='member')
            self.assertEqual(error.exception.code, 'member_exists')
            invite.assert_awaited_once()
