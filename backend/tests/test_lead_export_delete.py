"""Isolated synthetic SQLite workspace exports and deletion. No external calls."""
import csv
import io
import unittest
from datetime import datetime
from openpyxl import load_workbook
from sqlalchemy import event, func, insert, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.requests import Request
from app.main import app
from app.api.routes import bulk_delete_leads, delete_lead, _csv_export_response
from app.core.database import Base
from app.core.tenant import TenantContext
from app.models.tenant import Tenant, TenantRole
from app.models.lead import Lead, LeadStatus
from app.models.lead_group import LeadGroup, LeadGroupMember
from app.models.sales import SalesTask, SalesAppointment
from app.models.email_campaign import EmailCampaign, EmailCampaignStep
from app.models.email_queue import EmailCampaignEnrollment, EmailOutbox
from app.models.email_suppression import EmailSuppression, SuppressionReason
from app.schemas.lead import LeadFilter, LeadBulkDeleteRequest, ExportPrepareRequest
from app.services.export_service import build_xlsx, stream_csv, resolve_export_leads, validate_export
from fastapi import HTTPException

class TestLeadExportDelete(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        @event.listens_for(self.engine.sync_engine, 'connect')
        def enable_fk(connection, record):
            connection.execute('PRAGMA foreign_keys=ON')
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, expire_on_commit=False)()
        self.tenant = Tenant(slug='export-audit', name='Synthetic workspace')
        self.other = Tenant(slug='foreign-audit', name='Foreign synthetic workspace')
        self.db.add_all([self.tenant, self.other]); await self.db.flush()
        self.context = TenantContext(self.tenant.id, self.tenant.slug, self.tenant.name, role=TenantRole.OWNER)
        self.request = Request({'type': 'http', 'headers': [], 'client': ('127.0.0.1', 1)})
        self.rows = [Lead(tenant_id=self.tenant.id, company_name=n, status=s, email=e) for n,s,e in [
            ('Müller & Söhne',LeadStatus.NEW,'a@example.test'), ('Qualified',LeadStatus.QUALIFIED,'b@example.test'),
            ('Archived',LeadStatus.REJECTED,'c@example.test'), ('Duplicate',LeadStatus.NEW,'a@example.test'),
            ('=1+1',LeadStatus.NEW,'d@example.test')]]
        self.foreign = Lead(tenant_id=self.other.id, company_name='Private foreign company')
        self.db.add_all([*self.rows,self.foreign]); await self.db.commit()

    async def asyncTearDown(self):
        await self.db.close(); await self.engine.dispose()

    async def csv_rows(self, filters):
        output = ''.join([p async for p in stream_csv(self.db,filters,self.tenant.id)])
        self.assertTrue(output.startswith('\ufeff'))
        return list(csv.reader(io.StringIO(output.lstrip('\ufeff')),delimiter=';'))

    async def test_explicit_selection_and_safe_text(self):
        filters=LeadFilter(lead_ids=[r.id for r in self.rows],search='does not match')
        rows=await self.csv_rows(filters)
        self.assertEqual(len(rows)-1,5)
        self.assertEqual(rows[1][0],'Müller & Söhne'); self.assertEqual(rows[-1][0],"'=1+1")
        book=load_workbook(io.BytesIO(await build_xlsx(self.db,filters,self.tenant.id)))
        self.assertEqual(book.active.max_row,6)
        self.assertEqual(book.active['A2'].value,'Müller & Söhne')
        self.assertEqual(book.active['A6'].data_type,'s')
        self.assertEqual(book.active['A6'].value,"'=1+1")

    async def test_filter_export_retains_list_rules(self):
        rows=await self.csv_rows(LeadFilter())
        self.assertEqual(len(rows)-1,2)
        self.assertNotIn('Private foreign company',str(rows))

    async def test_invalid_selection_rejected_before_response(self):
        for ids in ([],[self.foreign.id],[self.rows[0].id,9999999]):
            with self.assertRaises(HTTPException) as error:
                await _csv_export_response(LeadFilter(lead_ids=ids),self.db,self.context)
            self.assertEqual(error.exception.status_code,400)
            with self.assertRaises(ValueError):
                await build_xlsx(self.db,LeadFilter(lead_ids=ids),self.tenant.id)

    async def test_unique_selection_no_max_rows_truncation(self):
        filters=LeadFilter(lead_ids=[self.rows[0].id,self.rows[0].id,self.rows[1].id])
        self.assertEqual(len(await self.csv_rows(filters))-1,2)
        book=load_workbook(io.BytesIO(await build_xlsx(self.db,filters,self.tenant.id,max_rows=1)))
        self.assertEqual(book.active.max_row,3)

    async def test_delete_related_records_preserve_suppression_and_other_tenant(self):
        lead=self.rows[0]
        group=LeadGroup(tenant_id=self.tenant.id,name='Synthetic group')
        campaign=EmailCampaign(tenant_id=self.tenant.id,name='Synthetic campaign')
        self.db.add_all([group,campaign]); await self.db.flush()
        step=EmailCampaignStep(campaign_id=campaign.id,subject='Synthetic')
        enrollment=EmailCampaignEnrollment(tenant_id=self.tenant.id,campaign_id=campaign.id,lead_id=lead.id)
        self.db.add_all([step,enrollment]); await self.db.flush()
        self.db.add_all([
            LeadGroupMember(tenant_id=self.tenant.id,group_id=group.id,lead_id=lead.id),
            SalesTask(lead_id=lead.id,title='Synthetic task'),
            SalesAppointment(lead_id=lead.id,title='Synthetic meeting',starts_at=datetime.utcnow()),
            EmailOutbox(tenant_id=self.tenant.id,campaign_id=campaign.id,enrollment_id=enrollment.id,
                lead_id=lead.id,step_id=step.id,to_email=lead.email,subject='Synthetic',body_html='Offline',scheduled_at=datetime.utcnow()),
            EmailSuppression(tenant_id=self.tenant.id,lead_id=lead.id,email=lead.email,reason=SuppressionReason.UNSUBSCRIBE)])
        await self.db.commit()
        result=await bulk_delete_leads(LeadBulkDeleteRequest(lead_ids=[lead.id,self.foreign.id]),self.request,self.db,self.context)
        self.assertEqual(result['deleted'],1)
        for model in (LeadGroupMember,SalesTask,SalesAppointment,EmailOutbox,EmailCampaignEnrollment):
            self.assertEqual(await self.db.scalar(select(func.count()).select_from(model)),0)
        suppression=(await self.db.execute(select(EmailSuppression))).scalar_one()
        self.assertIsNone(suppression.lead_id); self.assertEqual(suppression.email,lead.email)
        self.assertIsNotNone(await self.db.get(Lead,self.foreign.id))
        await delete_lead(self.rows[1].id,self.request,self.db,self.context)
        self.assertEqual(await self.db.scalar(select(func.count()).select_from(Lead)),4)

    async def test_60000_selected_rows_csv_and_excel_and_limit_rejection(self):
        for start in range(0,60000,1000):
            await self.db.execute(insert(Lead),[dict(tenant_id=self.tenant.id,
                company_name=f'Synthetic large export {i}') for i in range(start,start+1000)])
        await self.db.commit()
        prep=await resolve_export_leads(self.db,self.tenant.id,filters=LeadFilter(search='Synthetic large export'),max_leads=60000)
        self.assertEqual(prep['export_count'],60000); self.assertEqual(prep['total_matched'],60000)
        ExportPrepareRequest(max_leads=60000)
        filters=LeadFilter(lead_ids=prep['lead_ids'])
        self.assertEqual(len(await self.csv_rows(filters))-1,60000)
        book=load_workbook(io.BytesIO(await build_xlsx(self.db,filters,self.tenant.id)),read_only=True)
        self.assertEqual(sum(1 for _ in book.active.rows),60001); book.close()
        with self.assertRaisesRegex(ValueError,'60.000'):
            await validate_export(self.db,LeadFilter(lead_ids=prep['lead_ids']+[self.rows[0].id]),self.tenant.id)
        with self.assertRaisesRegex(ValueError,'60.000'):
            await validate_export(self.db,LeadFilter(exclude_archived=False,exclude_sales_pipeline=False,exclude_duplicates=False),self.tenant.id)
