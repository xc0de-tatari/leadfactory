-- Row Level Security für Multi-Tenant (Supabase Auth)
-- Backend mit service_role umgeht RLS; direkter Client-Zugriff ist abgesichert.

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE scrape_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales_appointments ENABLE ROW LEVEL SECURITY;

-- Mandanten: nur eigene Mitgliedschaft sichtbar
CREATE POLICY tenant_members_select ON tenant_members
  FOR SELECT USING (user_id = auth.uid());

CREATE POLICY tenants_select ON tenants
  FOR SELECT USING (
    id IN (SELECT tenant_id FROM tenant_members WHERE user_id = auth.uid())
  );

-- Leads: nur innerhalb des Mandanten
CREATE POLICY leads_tenant_isolation ON leads
  FOR ALL USING (
    tenant_id IN (SELECT tenant_id FROM tenant_members WHERE user_id = auth.uid())
  )
  WITH CHECK (
    tenant_id IN (SELECT tenant_id FROM tenant_members WHERE user_id = auth.uid())
  );

-- Jobs: nur eigener Mandant
CREATE POLICY scrape_jobs_tenant_isolation ON scrape_jobs
  FOR ALL USING (
    tenant_id IN (SELECT tenant_id FROM tenant_members WHERE user_id = auth.uid())
  )
  WITH CHECK (
    tenant_id IN (SELECT tenant_id FROM tenant_members WHERE user_id = auth.uid())
  );

-- Sales: über Lead-Mandant
CREATE POLICY sales_tasks_tenant_isolation ON sales_tasks
  FOR ALL USING (
    lead_id IN (
      SELECT l.id FROM leads l
      JOIN tenant_members tm ON tm.tenant_id = l.tenant_id
      WHERE tm.user_id = auth.uid()
    )
  );

CREATE POLICY sales_appointments_tenant_isolation ON sales_appointments
  FOR ALL USING (
    lead_id IN (
      SELECT l.id FROM leads l
      JOIN tenant_members tm ON tm.tenant_id = l.tenant_id
      WHERE tm.user_id = auth.uid()
    )
  );
