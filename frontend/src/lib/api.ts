export interface Lead {
  id: number
  company_name: string
  legal_form?: string
  industry?: string
  email?: string
  phone?: string
  website?: string
  linkedin_url?: string
  contact_name?: string
  contact_role?: string
  contact_email?: string
  contact_email_source?: string
  lead_channel?: string
  street?: string
  postal_code?: string
  city?: string
  bundesland?: string
  country: string
  employee_count?: number
  employee_range?: string
  handelsregister_number?: string
  ust_id?: string
  geschaeftsfuehrer?: string
  source: string
  lead_score: number
  status: string
  tags: string[]
  gdpr_legal_basis?: string
  notes?: string
  created_at: string
  updated_at: string
  archived_at?: string
}

export interface LeadListResponse {
  items: Lead[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface Stats {
  total_leads: number
  archived_leads?: number
  with_email: number
  without_email: number
  with_website_no_email: number
  enrich_pending: number
  enrich_attempted_no_email: number
  with_phone: number
  qualified: number
  avg_score: number
  by_bundesland: Record<string, number>
  by_industry: Record<string, number>
  by_source: Record<string, number>
}

export interface Job {
  id: number
  job_type: string
  status: string
  progress: number
  total: number
  results_count: number
  config?: Record<string, unknown>
  error_message?: string
  scheduled_start_at?: string | null
  created_at: string
  started_at?: string
  completed_at?: string
}

export interface LeadGroupStats {
  total: number
  qualified: number
  not_qualified: number
}

export interface LeadGroupSummary {
  id: number
  name: string
  saved_filter: Record<string, unknown>
  stats: LeadGroupStats
  created_at: string
  updated_at: string
}

export interface LeadGroupDetail extends LeadGroupSummary {
  lead_ids: number[]
}

export interface LeadFilters {
  search?: string
  lead_channel?: string
  bundesland?: string
  city?: string
  postal_code_prefix?: string
  industry?: string
  source?: string
  status?: string
  has_email?: boolean
  has_phone?: boolean
  has_website?: boolean
  has_linkedin?: boolean
  has_contact_email?: boolean
  min_score?: number
  max_score?: number
  min_employees?: number
  max_employees?: number
  sort_by?: string
  sort_order?: string
  page?: number
  page_size?: number
  lead_ids?: number[]
}

export interface ExportPrepareResult {
  lead_ids: number[]
  total_matched: number
  export_count: number
}

export interface SalesStats {
  open_tasks: number
  overdue_tasks: number
  today_appointments: number
  pipeline_waiting: number
  pipeline_qualified: number
  pipeline_contacted: number
  pipeline_converted: number
}

export interface PipelineLead {
  id: number
  company_name: string
  contact_name?: string
  contact_role?: string
  email?: string
  contact_email?: string
  phone?: string
  website?: string
  geschaeftsfuehrer?: string
  city?: string
  postal_code?: string
  bundesland?: string
  lead_score: number
  status: string
  industry?: string
  last_reply_at?: string
  last_reply_preview?: string
  last_reply_subject?: string
}

export type PipelineLeadMeta = {
  openTasks: number
  overdueTasks: number
  nextAppt?: SalesAppointment
  hasEmail: boolean
  hasPhone: boolean
  hasWebsite: boolean
}

export interface CampaignLeadReply {
  id: number
  lead_id: number
  campaign_id?: number | null
  campaign_name?: string | null
  enrollment_id?: number | null
  from_email: string
  subject?: string | null
  body_text?: string | null
  body_html?: string | null
  is_auto_reply: boolean
  received_at: string
}

export interface CampaignReplyHandleResult {
  ok: boolean
  lead_id: number
  reply_id: number
  moved_to_waiting: boolean
  is_auto_reply: boolean
  message: string
}

export interface InboundUnmatchedItem {
  id: number
  from_email: string
  to_emails: string[]
  subject?: string | null
  body_preview?: string | null
  body_text?: string | null
  source_key: string
  received_at?: string | null
  created_at: string
}

export interface InboundUnmatchedAssignResult {
  ok: boolean
  lead_id: number
  reply_id: number
  company_name: string
  message: string
}

export type PipelineGrouped = Record<string, PipelineLead[]>

export interface SalesTask {
  id: number
  lead_id: number
  parent_id?: number
  title: string
  description?: string
  due_at?: string
  priority: 'low' | 'medium' | 'high'
  status: 'todo' | 'in_progress' | 'done' | 'cancelled'
  created_at: string
  updated_at: string
  subtasks: SalesTask[]
  lead_company_name?: string
}

export interface SalesTaskCreate {
  lead_id: number
  parent_id?: number
  title: string
  description?: string
  due_at?: string
  priority?: string
  status?: string
}

export interface SalesAppointment {
  id: number
  lead_id: number
  title: string
  starts_at: string
  ends_at?: string
  location?: string
  notes?: string
  status: 'scheduled' | 'completed' | 'cancelled'
  created_at: string
  updated_at: string
  lead_company_name?: string
}

export interface SalesActivity {
  id: number
  lead_id: number
  activity_type: string
  title: string
  body?: string
  payload: Record<string, unknown>
  occurred_at: string
  created_at: string
  lead_company_name?: string
}

export interface SalesUserProfile {
  user_id: string
  display_name: string
  avatar_url?: string | null
  role?: string | null
}

export interface TeamMember {
  user_id: string
  display_name: string
  avatar_url?: string | null
  role: string
}

export interface LeadComment {
  id: number
  lead_id: number
  author_user_id?: string | null
  author_name: string
  author_avatar_url?: string | null
  body: string
  mentions: string[]
  created_at: string
}

export interface SalesNotification {
  id: number
  kind: string
  title: string
  body?: string | null
  lead_id?: number | null
  lead_company_name?: string | null
  payload: Record<string, unknown>
  read: boolean
  resolved: boolean
  created_at: string
}

export interface LeadOutreachRound {
  step_order: number
  label: string
  status: string
  subject?: string | null
  sent_at?: string | null
  scheduled_at?: string | null
}

export interface LeadOutreachCampaign {
  campaign_id: number
  campaign_name: string
  enrollment_id: number
  enrollment_status: string
  open_score: number
  current_step_order: number
  rounds: LeadOutreachRound[]
}

export interface LeadOutreachSummary {
  lead_id: number
  campaigns: LeadOutreachCampaign[]
}

export interface EmailCampaignStep {
  id?: number
  step_order: number
  delay_days: number
  subject: string
  body_html: string
  body_text?: string
}

export interface EmailCampaignStats {
  enrolled: number
  sent: number
  pending: number
  failed: number
  sending?: number
  avg_open_score?: number
}

export interface CampaignPerformanceSummary extends EmailCampaignStats {
  sending: number
  cancelled: number
  avg_open_score: number
  auto_reply_count: number
  blacklist_count: number
  completed: number
  active_enrollments: number
}

export interface CampaignOutboxRow {
  id: number
  lead_id: number
  company_name: string
  to_email: string
  subject: string
  step_order: number
  status: string
  scheduled_at: string
  sent_at?: string | null
  error_message?: string | null
}

export interface CampaignEnrollmentSignal {
  enrollment_id: number
  lead_id: number
  company_name: string
  email: string
  open_score: number
  status: string
  auto_reply_at?: string | null
  blacklisted_at?: string | null
  reason?: string | null
  note?: string | null
}

export interface CampaignSuppressionRow {
  id: number
  email: string
  lead_id?: number | null
  company_name?: string | null
  reason: string
  note?: string | null
  detected_at: string
}

export interface CampaignPerformanceData {
  campaign_id: number
  campaign_name: string
  status: string
  summary: CampaignPerformanceSummary
  sent: CampaignOutboxRow[]
  planned: CampaignOutboxRow[]
  auto_replies: CampaignEnrollmentSignal[]
  blacklist: CampaignSuppressionRow[]
  enrollments_sample: CampaignEnrollmentSignal[]
}

export interface IntelligenceRule {
  id: string
  title: string
  description: string
  action: string
}

export interface IntelligenceSummary {
  blacklisted: number
  auto_replies: number
  recommended: number
  analyzing: number
}

export interface RecommendationRow {
  lead_id: number
  email: string
  company_name: string
  signal: string
  confidence: string
  note?: string | null
  campaign_id?: number | null
}

export interface OutreachIntelligenceData {
  campaign_id: number
  campaign_name: string
  summary: IntelligenceSummary
  rules: IntelligenceRule[]
  auto_replies: CampaignEnrollmentSignal[]
  blacklist: CampaignSuppressionRow[]
  recommendations: RecommendationRow[]
}

export interface EmailCampaign {
  id: number
  name: string
  status: string
  lead_filter: Record<string, unknown>
  send_window_start?: string
  send_window_end?: string
  timezone: string
  max_per_day: number
  sender_ids: number[]
  notes?: string
  scheduled_start_at?: string | null
  scheduled_end_at?: string | null
  auto_activate?: boolean
  planned_via?: string | null
  created_at: string
  updated_at: string
  steps: EmailCampaignStep[]
  stats?: EmailCampaignStats
}

export interface CampaignCalendarItem {
  id: number
  name: string
  status: string
  scheduled_start_at?: string | null
  scheduled_end_at?: string | null
  timezone: string
  max_per_day: number
  enrolled: number
  pending_sends: number
  sent: number
}

export interface CampaignCalendarResponse {
  from_date: string
  to_date: string
  items: CampaignCalendarItem[]
}

export interface DnsRecord {
  record?: string
  name?: string
  type?: string
  value?: string
  priority?: string | number | null
  ttl?: string | null
  status?: string
}

export interface SendingDomain {
  id: number
  domain: string
  status: string
  resend_domain_id?: string
  dns_records: DnsRecord[]
  created_at: string
  updated_at: string
}

export interface DomainSetupHelp {
  outlook_gmail_note: string
  domain_strategy: { title: string; recommendation: string; text: string }[]
  recipient_note: string
  setup_overview: string
  setup_steps: { step: number; title: string; text: string }[]
  dns_required_note: string
  no_own_resend_note: string
}

export interface EmailSender {
  id: number
  from_email: string
  from_name: string
  provider: string
  daily_limit: number
  warmup_status: string
  is_active: boolean
  signature_html?: string | null
  signature_label?: string | null
  has_signature?: boolean
  created_at: string
}

export interface WorkspaceOwner {
  user_id: string
  display_name: string
  avatar_url?: string | null
  role?: string | null
}

export interface WorkspaceCompany {
  company_name?: string | null
  company_email?: string | null
  company_phone?: string | null
  company_street?: string | null
  company_postal_code?: string | null
  company_city?: string | null
  company_country?: string | null
  auto_blacklist_on_auto_reply: boolean
  auto_blacklist_on_bounce: boolean
  default_sender_id?: number | null
  updated_at?: string | null
}

export interface OutreachRule {
  id: number
  rule_kind: 'auto_reply' | 'bounce' | 'blacklist_email' | 'blacklist_domain'
  label: string
  pattern: string
  enabled: boolean
  priority: number
}

export interface EmailSuppressionItem {
  id: number
  email: string
  reason: string
  note?: string | null
  detected_at: string
  lead_id?: number | null
}

export interface BillingPlanPublic {
  slug: string
  label: string
  price_eur_month: number
  discover_per_month: number
  mails_per_month: number
  welcome_bonus_discover: number
  welcome_bonus_mails: number
  max_users: number
  tagline: string
  featured: boolean
  badge?: string | null
}

export interface BillingPlansResponse {
  plans: BillingPlanPublic[]
  payment_required: boolean
}

export interface SubscriptionTerms {
  version: string
  text: string
  declarations: { terms_accepted: string; early_service_requested: string }
  cancellation_url: string | null
  checkout_available: boolean
  provider_approved: boolean
}

export interface BillingUsage {
  billing_active: boolean
  can_manage_billing: boolean
  has_billing_customer: boolean
  subscription_status: string
  plan_slug: string
  effective_plan_slug: string
  plan_label: string
  price_eur_month: number
  billing_period_start?: string | null
  period_ends_label: string
  discover_used: number
  discover_limit: number
  discover_monthly_remaining: number
  bonus_discover_remaining: number
  discover_total_remaining: number
  mails_sent: number
  mails_limit: number
  mails_monthly_remaining: number
  bonus_mails_remaining: number
  mails_total_remaining: number
  max_users: number
  welcome_bonus_discover: number
  welcome_bonus_mails: number
}

export interface WorkspaceSettingsBundle {
  tenant_slug: string
  tenant_name: string
  workspace: WorkspaceCompany
  owner: WorkspaceOwner
  rules: OutreachRule[]
  sending_domains: { id: number; domain: string; status: string }[]
  senders: { id: number; from_email: string; from_name?: string; daily_limit: number; is_active: boolean; is_default: boolean }[]
  suppression_count: number
}

export interface AuditLogItem {
  id: number
  action: string
  entity_type: string
  entity_id?: string | null
  summary: string
  user_id?: string | null
  request_id?: string | null
  created_at: string
}

export interface AuditLogListResponse {
  items: AuditLogItem[]
  total: number
}

export interface AuthConfig {
  auth_mode: string
  supabase_url?: string | null
  supabase_anon_key?: string | null
}

export interface TenantMembershipInfo {
  slug: string
  name: string
  role: string
}

export interface AuthMeResponse {
  auth_mode: string
  user_id?: string | null
  email?: string | null
  tenant: TenantMembershipInfo
  tenants: TenantMembershipInfo[]
}

export interface AuthBootstrapResponse {
  auth_mode: string
  user_id: string
  email?: string | null
  needs_registration: boolean
  tenant?: TenantMembershipInfo | null
  tenants: TenantMembershipInfo[]
}

export interface AuthRegisterResponse {
  tenant: TenantMembershipInfo
  message: string
}

export interface TeamMemberEnterprise {
  id: string
  user_id: string
  email?: string | null
  display_name: string
  role: string
  created_at: string
  is_self: boolean
}

export interface SalutationPreview {
  anrede: string
  anrede_komma: string
  geschlecht: string
  vorname?: string
  nachname?: string
  reason: string
}

export interface EmailPreviewResult {
  subject: string
  body_html: string
  body_text?: string
  merge_context: Record<string, string>
  salutation: SalutationPreview
}

export interface SalesAppointmentCreate {
  lead_id: number
  title: string
  starts_at: string
  ends_at?: string
  location?: string
  notes?: string
  status?: string
}

/** Lokal: leer lassen → Vite-Proxy /api → :8000. Production: VITE_API_BASE_URL setzen. */
export const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined ?? '')
  .replace(/\/$/, '')

export function apiFetchUrl(path: string): string {
  const p = path.startsWith('/') ? path : `/${path}`
  return API_BASE ? `${API_BASE}${p}` : p
}

/** Multi-Tenant: Mandant (z. B. demo) – muss zum Backend DEFAULT_TENANT_SLUG passen. */
export const TENANT_SLUG =
  (import.meta.env.VITE_TENANT_SLUG as string | undefined) || 'demo'

export function apiUrl(path: string): string {
  return apiFetchUrl(path)
}

/** Profilbild-URL (relativ /uploads/… oder absolut). */
export function resolveAvatarUrl(url?: string | null): string | null {
  if (!url?.trim()) return null
  if (/^https?:\/\//i.test(url) || url.startsWith('data:')) return url
  const q = url.indexOf('?')
  const path = q >= 0 ? url.slice(0, q) : url
  const query = q >= 0 ? url.slice(q) : ''
  const normalized = path.startsWith('/') ? path : `/${path}`
  return `${apiUrl(normalized)}${query}`
}

import { getAccessToken, getActiveTenantSlug } from './auth'
import { normalizeLeadFiltersForExport } from './leadFilters'
import { ApiError } from './toast'

function tenantHeaders(extra?: HeadersInit): Headers {
  const h = new Headers(extra)
  const slug = getActiveTenantSlug()
  if (slug) h.set('X-Tenant-Slug', slug)
  const token = getAccessToken()
  if (token) h.set('Authorization', `Bearer ${token}`)
  return h
}

function isLocalApiDev(): boolean {
  if (!API_BASE) return true
  return /localhost|127\.0\.0\.1|:8000/i.test(API_BASE)
}

/** Render Cold Start / kurze Netzwerkabbrüche — kein echter Ausfall. */
export function isTransientConnectionError(err: unknown): boolean {
  if (err instanceof ApiError) {
    return (
      err.code === 'network_error'
      || err.status === 502
      || err.status === 503
      || err.status === 504
    )
  }
  const raw = err instanceof Error ? err.message : String(err)
  return /failed to fetch|network|load failed|aborted|502|503|504|ECONNREFUSED/i.test(raw)
}

const GET_RETRY_DELAYS_MS = [2500, 4000, 8000, 15000, 25000]

function isIdempotentRequest(method: string): boolean {
  return method === 'GET' || method === 'HEAD'
}

function sleep(ms: number): Promise<void> {
  return new Promise(resolve => window.setTimeout(resolve, ms))
}

function importFetchError(path: string, cause: unknown): ApiError {
  const raw = cause instanceof Error ? cause.message : String(cause)
  const isJobStatusPoll = /\/api\/jobs\/\d+/.test(path)
  const isImportPreview = path.includes('/import/preview')
  const isImportStage = path.includes('/import/stage')
  const isImportChunk = path.includes('/import/chunk')
  const isImportStart = path.includes('/import/start')
  if (/failed to fetch|network|load failed|aborted|timeout|ECONNREFUSED/i.test(raw)) {
    const localHint = isLocalApiDev()
      ? ' Backend lokal: cd backend && ./start-dev.sh'
      : ''
    const message = isJobStatusPoll
      ? 'Backend verarbeitet gerade den Import — Status wird automatisch erneut abgefragt (kein erneuter Upload nötig).'
        + localHint
      : isImportChunk
        ? (isLocalApiDev()
            ? 'Import-Block unterbrochen — Backend lokal prüfen, dann erneut versuchen.'
            : 'Import-Block unterbrochen — Verbindung instabil. Kurz warten und erneut versuchen (bereits importierte Zeilen bleiben in der Datenbank).')
          + localHint
      : isImportStage
        ? (isLocalApiDev()
            ? 'Datei-Upload unterbrochen — Backend lokal prüfen (cd backend && ./start-dev.sh), dann erneut versuchen.'
            : 'Datei-Upload unterbrochen — Verbindung instabil oder Backend startet gerade. 30 Sekunden warten, Seite neu laden, dann Import erneut starten (nicht mehrfach klicken).')
          + localHint
      : isImportStart
        ? (isLocalApiDev()
            ? 'Import konnte nicht gestartet werden — Backend lokal prüfen (cd backend && ./start-dev.sh), dann erneut versuchen.'
            : 'Import konnte nicht gestartet werden — bitte kurz warten und erneut versuchen.')
          + localHint
      : isImportPreview
        ? 'Vorschau-Upload unterbrochen — bei großen Dateien kurz warten und erneut versuchen.'
          + localHint
        : (isLocalApiDev()
            ? 'Backend nicht erreichbar — Terminal: cd backend && ./start-dev.sh (Port 8000), dann Seite neu laden.'
            : 'Backend startet gerade — bitte 15–30 Sekunden warten. Die Seite lädt automatisch erneut; du bleibst angemeldet.')
    return new ApiError(message, { code: 'network_error' })
  }
  return new ApiError(raw || 'Anfrage fehlgeschlagen', { code: 'request_failed' })
}

async function requestOnce<T>(
  path: string,
  options?: RequestInit & { timeoutMs?: number },
): Promise<T> {
  const { timeoutMs, ...fetchOptions } = options ?? {}
  const headers = tenantHeaders(fetchOptions?.headers)
  if (fetchOptions?.body && !(fetchOptions.body instanceof FormData)) {
    if (!headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json')
    }
  }

  const controller = timeoutMs ? new AbortController() : undefined
  const timer =
    controller && timeoutMs
      ? window.setTimeout(() => controller.abort(), timeoutMs)
      : undefined

  let res: Response
  try {
    res = await fetch(apiUrl(path), {
      ...fetchOptions,
      headers,
      signal: controller?.signal,
    })
  } catch (e) {
    if (timer) window.clearTimeout(timer)
    throw importFetchError(path, e)
  }
  if (timer) window.clearTimeout(timer)

  const requestId = res.headers.get('X-Request-Id') ?? undefined
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    let message =
      typeof err.message === 'string'
        ? err.message
        : typeof err.detail === 'string'
          ? err.detail
          : Array.isArray(err.detail)
            ? err.detail.map((d: { msg?: string }) => d.msg).join(', ')
            : 'Anfrage fehlgeschlagen'
    if (res.status === 404) {
      const host = API_BASE || (typeof window !== 'undefined' ? window.location.origin : '')
      message =
        `API-Endpunkt nicht gefunden (${path}) — falsche oder veraltete Backend-URL (${host}). `
        + 'Netlify: VITE_API_BASE_URL muss https://lead-factory.onrender.com sein. '
        + 'Seite hart neu laden (Cmd+Shift+R).'
    }
    throw new ApiError(message || 'Anfrage fehlgeschlagen', {
      code: err.code ?? 'request_failed',
      requestId: err.request_id ?? requestId,
      status: res.status,
    })
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export async function request<T>(
  path: string,
  options?: RequestInit & { timeoutMs?: number },
): Promise<T> {
  const method = (options?.method ?? 'GET').toUpperCase()
  const retryDelays =
    isIdempotentRequest(method) && !isLocalApiDev() ? GET_RETRY_DELAYS_MS : []

  let lastErr: unknown
  for (let attempt = 0; attempt <= retryDelays.length; attempt++) {
    try {
      return await requestOnce<T>(path, options)
    } catch (e) {
      lastErr = e
      if (attempt >= retryDelays.length || !isTransientConnectionError(e)) throw e
      await sleep(retryDelays[attempt])
    }
  }
  throw lastErr
}

export { ApiError } from './toast'

export const api = {
  getLeads: (filters: LeadFilters = {}) => {
    const params = new URLSearchParams()
    Object.entries(filters).forEach(([k, v]) => {
      if (v === undefined || v === null || v === '') return
      if (k === 'lead_ids' && Array.isArray(v)) {
        if (v.length) params.set('lead_ids', v.join(','))
        return
      }
      params.set(k, String(v))
    })
    return request<LeadListResponse>(`/api/leads?${params}`, { timeoutMs: 90_000 })
  },

  createLead: (data: {
    company_name: string
    email?: string
    contact_email?: string
    contact_name?: string
    contact_role?: string
    geschaeftsfuehrer?: string
    industry?: string
    city?: string
    bundesland?: string
    postal_code?: string
    street?: string
    phone?: string
    website?: string
    notes?: string
    tags?: string[]
    source?: string
    contact_email_source?: string
  }) =>
    request<Lead>('/api/leads', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getStats: (summary = false) =>
    request<Stats>(`/api/leads/stats${summary ? '?summary=true' : ''}`),

  getBundeslaender: () => request<string[]>('/api/meta/bundeslaender'),

  getCities: () => request<string[]>('/api/leads/meta/cities'),

  getIndustries: () => request<string[]>('/api/meta/industries'),

  deleteLead: (id: number) => request<void>(`/api/leads/${id}`, { method: 'DELETE' }),

  deleteLeadsBulk: (leadIds: number[]) =>
    request<{ deleted: number }>('/api/leads/bulk-delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lead_ids: leadIds }),
    }),

  getLead: (id: number) => request<Lead>(`/api/leads/${id}`),

  updateLead: (id: number, data: Partial<Lead>) =>
    request<Lead>(`/api/leads/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getArchivedLeads: (opts?: { page?: number; search?: string; page_size?: number }) => {
    const q = new URLSearchParams()
    if (opts?.page) q.set('page', String(opts.page))
    if (opts?.search) q.set('search', opts.search)
    if (opts?.page_size) q.set('page_size', String(opts.page_size))
    const qs = q.toString()
    return request<LeadListResponse>(`/api/leads/archive${qs ? `?${qs}` : ''}`)
  },

  deleteArchivedLeads: (leadIds: number[]) =>
    request<{ deleted: number }>('/api/leads/archive/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lead_ids: leadIds }),
    }),

  prepareExport: (data: {
    filters?: LeadFilters
    group_id?: number
    max_leads: number
  }) =>
    request<ExportPrepareResult>('/api/leads/export/prepare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...data,
        filters: data.filters ? normalizeLeadFiltersForExport(data.filters) : undefined,
      }),
    }),

  _downloadExportBlob: async (res: Response, ext: 'csv' | 'xlsx') => {
    if (!res.ok) {
      const payload = await res.json().catch(() => null)
      const detail = payload?.detail ?? payload?.error?.message ?? payload?.message
      throw new Error(typeof detail === 'string' ? detail : `Export fehlgeschlagen (${res.status})`)
    }
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `leadfactory_export_${new Date().toISOString().slice(0, 10)}.${ext}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    // Give browsers time to consume the URL before releasing the download data.
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
  },

  _exportWithLeadIds: async (path: string, filters: LeadFilters, ext: 'csv' | 'xlsx') => {
    const headers: Record<string, string> = {}
    const slug = getActiveTenantSlug()
    if (slug) headers['X-Tenant-Slug'] = slug
    const token = getAccessToken()
    if (token) headers['Authorization'] = `Bearer ${token}`
    const body: Record<string, unknown> = {}
    Object.entries(filters).forEach(([k, v]) => {
      if (v === undefined || v === null || v === '') return
      body[k] = v
    })
    headers['Content-Type'] = 'application/json'
    const res = await fetch(apiUrl(path), {
      method: 'POST',
      headers,
      body: JSON.stringify({ filters: body }),
    })
    await api._downloadExportBlob(res, ext)
  },

  exportCsv: async (filters: LeadFilters = {}) => {
    if (!filters.lead_ids?.length) {
      throw new Error('Bitte Leads in der Tabelle auswählen.')
    }
    await api._exportWithLeadIds('/api/leads/export/csv', filters, 'csv')
  },

  exportXlsx: async (filters: LeadFilters = {}) => {
    if (!filters.lead_ids?.length) {
      throw new Error('Bitte Leads in der Tabelle auswählen.')
    }
    await api._exportWithLeadIds('/api/leads/export/xlsx', filters, 'xlsx')
  },

  getJobs: () => request<Job[]>('/api/jobs'),

  getJob: (id: number) =>
    request<Job>(`/api/jobs/${id}`, { timeoutMs: 60_000 }),

  deleteJob: (id: number) => request<void>(`/api/jobs/${id}`, { method: 'DELETE' }),

  restartJob: (id: number, retry = false) =>
    request<Job>(`/api/jobs/${id}/restart${retry ? '?retry=true' : ''}`, { method: 'POST' }),

  startImpressumScan: (domains: string[], tags: string[] = []) =>
    request<Job>('/api/jobs/impressum-scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ domains, tags }),
    }),

  startGooglePlaces: (
    query: string,
    location: string,
    options?: {
      queries?: string[]
      max_results?: number
      deep_search?: boolean
      with_email?: boolean
      enrich_impressum?: boolean
      enrich_fields?: string[]
      use_playwright?: boolean
      radius_km?: number
      tags?: string[]
    },
  ) =>
    request<Job>('/api/jobs/google-places', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        queries: options?.queries,
        location,
        max_results: options?.max_results ?? 300,
        deep_search: options?.deep_search ?? true,
        with_email: options?.with_email ?? true,
        enrich_impressum: options?.enrich_impressum ?? true,
        enrich_fields: options?.enrich_fields,
        use_playwright: options?.use_playwright ?? true,
        radius_km: options?.radius_km ?? 50,
        tags: options?.tags ?? [],
      }),
    }),

  enrichEmails: (onlyWithoutEmail = true, source?: string) =>
    request<Job>('/api/jobs/enrich-emails', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ only_without_email: onlyWithoutEmail, source }),
    }),

  importCsv: (file: File, sourceType = 'csv_import', tags = '') => {
    const form = new FormData()
    form.append('file', file)
    form.append('source_type', sourceType)
    form.append('tags', tags)
    return request<Job>('/api/jobs/csv-import', { method: 'POST', body: form })
  },

  previewLeadImport: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<import('./leadImport').LeadImportPreview>('/api/leads/import/preview', {
      method: 'POST',
      body: form,
      timeoutMs: 180_000,
    })
  },

  cleanupDuplicateLeads: () =>
    request<{ removed: number; kept: number }>('/api/leads/duplicates/cleanup', { method: 'POST' }),

  /** Prüft vor dem Import, ob /import/chunk auf dem konfigurierten Backend existiert (405 = OK, 404 = falsche URL). */
  assertImportChunkAvailable: async () => {
    const res = await fetch(apiUrl('/api/leads/import/chunk'), {
      method: 'GET',
      headers: tenantHeaders(),
    })
    if (res.status !== 404) return
    throw new ApiError(
      `Import-API nicht gefunden — Backend-URL ist falsch oder veraltet (${API_BASE || 'leer'}). `
        + 'In Netlify muss VITE_API_BASE_URL=https://lead-factory.onrender.com stehen. '
        + 'Danach neu deployen und Seite hart neu laden (Cmd+Shift+R).',
      { status: 404, code: 'import_api_missing' },
    )
  },

  /** Chunk-Import: kleine JSON-Blöcke statt Datei-Upload (zuverlässig für große CSV). */
  importLeadChunk: (body: {
    session_id?: string
    chunk_index: number
    total_chunks: number
    rows: import('./leadImport').LeadImportMappedRow[]
    meta?: {
      filename: string
      column_mapping?: Record<string, string | null>
      status: string
      industry: string
      destination: 'all' | 'existing_group' | 'new_group'
      group_id?: number
      group_name?: string
      defer_group_assignment?: boolean
      row_count: number
    }
  }) =>
    request<{
      session_id: string
      chunk_index: number
      total_chunks: number
      done: boolean
      imported: number
      skipped: number
      duplicates_skipped: number
      invalid_email_skipped: number
      group_id?: number | null
      group_name?: string | null
      imported_lead_ids: number[]
      group_deferred: boolean
    }>('/api/leads/import/chunk', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      timeoutMs: 180_000,
    }),

  /** Lädt Import-Datei serverseitig zwischen (Schritt 1 von 2). */
  stageLeadImport: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<{
      staging_token: string
      filename: string
      size_bytes: number
    }>('/api/leads/import/stage', {
      method: 'POST',
      body: form,
      timeoutMs: 600_000,
    })
  },

  /** CSV/Excel: ein Upload, Import-Job startet danach (bewährt für CSV). */
  startLeadImportWithFile: (
    file: File,
    payload: {
      filename: string
      column_mapping: Record<string, string | null>
      status: string
      industry: string
      destination: 'all' | 'existing_group' | 'new_group'
      group_id?: number
      group_name?: string
      defer_group_assignment?: boolean
      row_count: number
    },
  ) => {
    const form = new FormData()
    form.append('file', file)
    form.append('payload', JSON.stringify(payload))
    return request<{
      job_id: number
      status: string
      row_count: number
      filename: string
    }>('/api/leads/import/start', {
      method: 'POST',
      body: form,
      timeoutMs: 600_000,
    })
  },

  /** Schritt 2 nach /import/stage — nur Konfiguration + staging_token. */
  startLeadImport: (payload: {
    filename: string
    column_mapping: Record<string, string | null>
    status: string
    industry: string
    destination: 'all' | 'existing_group' | 'new_group'
    group_id?: number
    group_name?: string
    defer_group_assignment?: boolean
    row_count: number
    staging_token: string
  }) => {
    const form = new FormData()
    form.append('payload', JSON.stringify(payload))
    return request<{
      job_id: number
      status: string
      row_count: number
      filename: string
    }>('/api/leads/import/start', {
      method: 'POST',
      body: form,
      timeoutMs: 90_000,
    })
  },

  /** Synchroner Import (Skripte/API) — UI nutzt startLeadImport + Job-Polling. */
  executeLeadImport: (
    file: File,
    payload: {
      column_mapping: Record<string, string | null>
      status: string
      industry: string
      destination: 'all' | 'existing_group' | 'new_group'
      group_id?: number
      group_name?: string
      defer_group_assignment?: boolean
    },
  ) => {
    const form = new FormData()
    form.append('file', file)
    form.append('payload', JSON.stringify(payload))
    return request<import('./leadImport').LeadImportResult>('/api/leads/import/execute', {
      method: 'POST',
      body: form,
      timeoutMs: 600_000,
    })
  },

  analyzeLeadImportBatch: (leadIds: number[]) =>
    request<import('./leadImport').LeadImportAnalyzeResult>('/api/leads/import/analyze-batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lead_ids: leadIds }),
    }),

  applyLeadImportReview: (leadIds: number[], action: import('./leadImport').ImportReviewAction) =>
    request<{
      affected: number
      remaining_lead_ids: number[]
      removed?: number
      kept?: number
    }>('/api/leads/import/review/apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lead_ids: leadIds, action }),
    }),

  finalizeLeadImport: (payload: {
    lead_ids: number[]
    destination: 'all' | 'existing_group' | 'new_group'
    group_id?: number
    group_name?: string
  }) =>
    request<{ group_id?: number | null; group_name?: string | null; assigned_count: number }>(
      '/api/leads/import/finalize',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
    ),

  // Sales Hub
  getSalesStats: () => request<SalesStats>('/api/sales/stats'),

  getPipeline: () => request<PipelineGrouped>('/api/sales/pipeline'),

  getSalesTasks: (params?: { lead_id?: number; status?: string }) => {
    const q = new URLSearchParams()
    if (params?.lead_id) q.set('lead_id', String(params.lead_id))
    if (params?.status) q.set('status', params.status)
    const suffix = q.toString() ? `?${q}` : ''
    return request<SalesTask[]>(`/api/sales/tasks${suffix}`)
  },

  createSalesTask: (data: SalesTaskCreate) =>
    request<SalesTask>('/api/sales/tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  updateSalesTask: (id: number, data: Partial<SalesTaskCreate>) =>
    request<SalesTask>(`/api/sales/tasks/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteSalesTask: (id: number) =>
    request<void>(`/api/sales/tasks/${id}`, { method: 'DELETE' }),

  getAppointments: (params?: { lead_id?: number; from?: string; to?: string }) => {
    const q = new URLSearchParams()
    if (params?.lead_id) q.set('lead_id', String(params.lead_id))
    if (params?.from) q.set('from', params.from)
    if (params?.to) q.set('to', params.to)
    const suffix = q.toString() ? `?${q}` : ''
    return request<SalesAppointment[]>(`/api/sales/appointments${suffix}`)
  },

  createAppointment: (data: SalesAppointmentCreate) =>
    request<SalesAppointment>('/api/sales/appointments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  updateAppointment: (id: number, data: Partial<SalesAppointmentCreate>) =>
    request<SalesAppointment>(`/api/sales/appointments/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteAppointment: (id: number) =>
    request<void>(`/api/sales/appointments/${id}`, { method: 'DELETE' }),

  getLeadTimeline: (leadId: number) =>
    request<SalesActivity[]>(`/api/leads/${leadId}/timeline`),

  logCall: (data: {
    lead_id: number
    outcome: string
    duration_seconds?: number
    notes?: string
    follow_up_at?: string
  }) =>
    request<SalesActivity>('/api/sales/calls', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getSalesMe: () => request<SalesUserProfile>('/api/sales/me'),

  getSalesTeam: () => request<TeamMember[]>('/api/sales/team'),

  getSalesNotifications: (unreadOnly = false) =>
    request<SalesNotification[]>(`/api/sales/notifications?unread_only=${unreadOnly}`),

  markNotificationRead: (id: number) =>
    request<{ ok: boolean }>(`/api/sales/notifications/${id}/read`, { method: 'PATCH' }),

  resolveNotification: (
    id: number,
    data: { feedback: string; comment?: string; author_name?: string },
  ) =>
    request<SalesNotification>(`/api/sales/notifications/${id}/resolve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  resolveSalesItem: (data: {
    lead_id: number
    item_type: 'task' | 'appointment' | 'call'
    item_id: number
    feedback: string
    comment?: string
    author_name?: string
  }) =>
    request<{ item_type: string; item_id: number; status: string }>('/api/sales/items/resolve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  dismissSalesItem: (data: {
    lead_id: number
    item_type: 'task' | 'appointment' | 'call'
    item_id: number
  }) =>
    request<{ item_type: string; item_id: number; action: string }>('/api/sales/items/dismiss', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  markAllNotificationsRead: () =>
    request<{ ok: boolean }>('/api/sales/notifications/read-all', { method: 'POST' }),

  getLeadComments: (leadId: number) =>
    request<LeadComment[]>(`/api/sales/leads/${leadId}/comments`),

  createLeadComment: (
    leadId: number,
    data: { body: string; mention_user_ids?: string[]; author_name?: string; author_avatar_url?: string | null },
  ) =>
    request<LeadComment>(`/api/sales/leads/${leadId}/comments`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  polishCommentText: (text: string, context?: string) =>
    request<{ text: string }>('/api/sales/comments/ai-polish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, context }),
    }),

  getLeadOutreach: (leadId: number) =>
    request<LeadOutreachSummary>(`/api/sales/leads/${leadId}/outreach`),

  getLeadCampaignReplies: (leadId: number) =>
    request<CampaignLeadReply[]>(`/api/sales/leads/${leadId}/campaign-replies`),

  getHomeTasks: () =>
    request<{
      tasks: import('./homeAgent').HomeTaskInfo[]
      openai_configured: boolean
      openai_model: string
      openai_model_fallback: string
    }>('/api/home/tasks'),

  getHomeContext: () => request<import('./homeAgent').HomeContext>('/api/home/context'),

  getHomeUpcoming: () =>
    request<{ items: import('./homeAgent').HomeUpcomingItem[] }>('/api/home/upcoming'),

  getHomeWeather: (city = 'Frankfurt am Main') =>
    request<import('./homeAgent').HomeWeather>(
      `/api/home/weather?city=${encodeURIComponent(city)}`,
    ),

  startHomeAgent: (taskId: string) =>
    request<import('./homeAgent').AgentSession>('/api/home/agent/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task_id: taskId }),
    }),

  advanceHomeAgent: (
    sessionId: string,
    data: {
      field?: string
      value?: string
      values?: Record<string, string>
      confirmed?: boolean
      choice?: string
    },
  ) =>
    request<import('./homeAgent').AgentSession>(`/api/home/agent/${sessionId}/advance`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  cancelHomeAgent: (sessionId: string) =>
    request<import('./homeAgent').AgentSession>(`/api/home/agent/${sessionId}/cancel`, {
      method: 'POST',
    }),

  polishHomeAgentText: (text: string, kind: 'email' | 'general' = 'email', context?: string) =>
    request<{ text: string; used_openai: boolean; model_used: string }>('/api/home/agent/polish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, kind, context }),
    }),

  getInboundSetup: () =>
    request<{
      webhook_url: string
      event_type: string
      resend_api_configured: boolean
      webhook_secret_configured: boolean
      unmatched_count: number
      hint: string
    }>('/api/email/inbound-setup'),

  getInboundUnmatched: () =>
    request<InboundUnmatchedItem[]>('/api/email/inbound-unmatched'),

  assignInboundUnmatched: (id: number, data: { lead_id: number; campaign_id?: number }) =>
    request<InboundUnmatchedAssignResult>(`/api/email/inbound-unmatched/${id}/assign`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  dismissInboundUnmatched: (id: number) =>
    request<void>(`/api/email/inbound-unmatched/${id}`, { method: 'DELETE' }),

  recordCampaignReply: (data: {
    from_email: string
    subject?: string
    body_text?: string
    body_html?: string
    lead_id?: number
    campaign_id?: number
  }) =>
    request<CampaignReplyHandleResult>('/api/email/campaigns/inbound-reply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getEmailMeta: () =>
    request<{ template_variables: unknown[]; default_body_template: string; salutation_help: string }>(
      '/api/email/meta',
    ),

  getEmailCampaigns: () => request<EmailCampaign[]>('/api/email/campaigns'),

  getEmailCampaign: (id: number) => request<EmailCampaign>(`/api/email/campaigns/${id}`),

  getCampaignPerformance: (id: number, scan = true) =>
    request<CampaignPerformanceData>(
      `/api/email/campaigns/${id}/performance?scan=${scan ? 'true' : 'false'}`,
    ),

  scanCampaignSignals: (id: number) =>
    request<{
      auto_reply_detected: number
      bounce_detected: number
      do_not_contact: number
      scores_updated: number
      recommendations_found?: number
    }>(`/api/email/campaigns/${id}/scan-signals`, { method: 'POST' }),

  getCampaignIntelligence: (id: number) =>
    request<OutreachIntelligenceData>(`/api/email/campaigns/${id}/intelligence`),

  scanCampaignIntelligence: (id: number) =>
    request<{
      auto_reply_detected: number
      bounce_detected: number
      do_not_contact: number
      scores_updated: number
      recommendations_found: number
    }>(`/api/email/campaigns/${id}/intelligence/scan`, { method: 'POST' }),

  applyCampaignRecommendations: (id: number, leadIds: number[] = []) =>
    request<{ applied: number; skipped: number }>(
      `/api/email/campaigns/${id}/intelligence/apply-recommendations`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lead_ids: leadIds }),
      },
    ),

  blacklistCampaignLead: (campaignId: number, leadId: number, note?: string) =>
    request<{ status: string; lead_id: number }>(
      `/api/email/campaigns/${campaignId}/blacklist`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lead_id: leadId, note }),
      },
    ),

  createEmailCampaign: (data: {
    name: string
    steps: EmailCampaignStep[]
    lead_filter?: Record<string, unknown>
    max_per_day?: number
    timezone?: string
    sender_ids?: number[]
    send_window_start?: string
    send_window_end?: string
  }) =>
    request<EmailCampaign>('/api/email/campaigns', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        lead_filter: data.lead_filter ?? { has_email: true },
        max_per_day: data.max_per_day ?? 500,
        timezone: data.timezone ?? 'Europe/Berlin',
        sender_ids: data.sender_ids ?? [],
        ...data,
      }),
    }),

  updateEmailCampaign: (id: number, data: Partial<EmailCampaign>) =>
    request<EmailCampaign>(`/api/email/campaigns/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteEmailCampaign: (id: number) =>
    request<void>(`/api/email/campaigns/${id}`, { method: 'DELETE' }),

  replaceCampaignSteps: (id: number, steps: EmailCampaignStep[]) =>
    request<EmailCampaign>(`/api/email/campaigns/${id}/steps`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(steps),
    }),

  enrollCampaign: (id: number) =>
    request<{ enrolled: number; skipped: number; matched: number }>(
      `/api/email/campaigns/${id}/enroll`,
      { method: 'POST' },
    ),

  activateCampaign: (id: number) =>
    request<{
      status: string
      enroll: unknown
      scheduled_outbox: number
      dispatch_mode: string
      message?: string
    }>(`/api/email/campaigns/${id}/activate`, { method: 'POST' }),

  scheduleEmailCampaign: (
    id: number,
    data: {
      scheduled_start_at: string
      scheduled_end_at?: string
      auto_activate?: boolean
      sender_ids?: number[]
      enroll_now?: boolean
      max_per_day?: number
    },
  ) =>
    request<{
      status: string
      scheduled: boolean
      scheduled_start_at?: string
      enrolled_preview?: number
      message?: string
    }>(`/api/email/campaigns/${id}/schedule`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getEmailCampaignCalendar: (from: string, to: string) => {
    const q = new URLSearchParams({ from, to })
    return request<CampaignCalendarResponse>(`/api/email/campaigns/calendar?${q}`)
  },

  getLeadTags: () => request<string[]>('/api/leads/meta/tags'),

  getLeadGroups: () => request<LeadGroupSummary[]>('/api/lead-groups'),

  getLeadGroup: (id: number) => request<LeadGroupDetail>(`/api/lead-groups/${id}`),

  getLeadGroupLeads: (
    groupId: number,
    params: { page?: number; page_size?: number; sort_by?: string; sort_order?: string } = {},
  ) => {
    const q = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null) q.set(k, String(v))
    })
    return request<LeadListResponse>(`/api/lead-groups/${groupId}/leads?${q}`)
  },

  updateLeadGroup: (
    id: number,
    data: { name?: string; saved_filter?: Record<string, unknown> },
  ) =>
    request<LeadGroupSummary>(`/api/lead-groups/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  createLeadGroup: (data: {
    name: string
    saved_filter?: Record<string, unknown>
    lead_ids?: number[]
  }) =>
    request<LeadGroupDetail>('/api/lead-groups', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  addLeadsToGroup: (groupId: number, leadIds: number[]) =>
    request<{ added: number; stats: LeadGroupStats }>(`/api/lead-groups/${groupId}/members`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lead_ids: leadIds }),
    }),

  syncLeadGroupFilter: (groupId: number) =>
    request<{ added: number; stats: LeadGroupStats }>(`/api/lead-groups/${groupId}/sync-filter`, {
      method: 'POST',
    }),

  deleteLeadGroup: (groupId: number, deleteLeads = false) =>
    request<{
      group_name: string
      member_count: number
      leads_deleted: number
      leads_released: number
    }>(`/api/lead-groups/${groupId}?delete_leads=${deleteLeads ? 'true' : 'false'}`, {
      method: 'DELETE',
    }),

  resolveRecipients: (emails: string[]) =>
    request<{
      leads: { id: number; company_name: string; email?: string; contact_email?: string }[]
      unmatched: string[]
    }>('/api/email/resolve-recipients', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ emails }),
    }),

  ensureCampaignRecipients: (recipients: { email: string; display_name: string }[]) =>
    request<{
      leads: {
        id: number
        company_name: string
        email?: string
        contact_email?: string
        display_name?: string
        created?: boolean
      }[]
    }>('/api/email/ensure-recipients', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ recipients }),
    }),

  pauseCampaign: (id: number) =>
    request<{ status: string; cancelled: number }>(
      `/api/email/campaigns/${id}/pause`,
      { method: 'POST' },
    ),

  sendCampaignTestMail: (id: number, data: { lead_id: number; step_order?: number }) =>
    request<{ to_email: string; subject: string; dispatch_mode: string }>(
      `/api/email/campaigns/${id}/test-send`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      },
    ),

  cancelCampaignQueue: (id: number) =>
    request<{ cancelled: number }>(`/api/email/campaigns/${id}/cancel-queue`, { method: 'POST' }),

  previewSalutation: (data: { lead_id?: number; geschaeftsfuehrer?: string }) =>
    request<SalutationPreview>('/api/email/salutation/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  previewEmail: (data: {
    lead_id: number
    subject: string
    body_html: string
    sender_id?: number
  }) =>
    request<EmailPreviewResult>('/api/email/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getDomainSetupHelp: () => request<DomainSetupHelp>('/api/email/domains/help'),

  getSendingDomains: () => request<SendingDomain[]>('/api/email/domains'),

  registerSendingDomain: (domain: string) =>
    request<SendingDomain>('/api/email/domains', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ domain }),
    }),

  verifySendingDomain: (id: number) =>
    request<SendingDomain>(`/api/email/domains/${id}/verify`, { method: 'POST' }),

  getEmailSenders: () => request<EmailSender[]>('/api/email/senders'),

  createEmailSender: (data: {
    from_email: string
    from_name?: string
    daily_limit?: number
    signature_html?: string | null
    signature_label?: string | null
  }) =>
    request<EmailSender>('/api/email/senders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider: 'ses', ...data }),
    }),

  updateEmailSender: (
    id: number,
    data: {
      from_name?: string
      daily_limit?: number
      is_active?: boolean
      signature_html?: string | null
      signature_label?: string | null
    },
  ) =>
    request<EmailSender>(`/api/email/senders/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getBillingPlans: () => request<BillingPlansResponse>('/api/billing/plans'),

  getBillingUsage: () => request<BillingUsage>('/api/billing/usage'),

  createBillingPortal: () => request<{ portal_url: string }>('/api/billing/portal', { method: 'POST' }),

  refreshBillingSubscription: () => request<BillingUsage>('/api/billing/refresh', { method: 'POST' }),

  getStripeConfigured: () => request<{ configured: boolean }>('/api/billing/stripe-configured'),

  getSubscriptionTerms: () => request<SubscriptionTerms>('/api/billing/subscription-terms'),

  createBillingCheckout: (plan_slug: string, consent: { terms_version: string; terms_accepted: boolean; early_service_requested: boolean }) =>
    request<{ checkout_url: string }>('/api/billing/checkout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ plan_slug, ...consent }),
    }),

  syncBillingCheckout: (session_id: string) =>
    request<BillingUsage>('/api/billing/sync-checkout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id }),
    }),

  devActivateBillingPlan: (plan_slug: string) =>
    request<BillingUsage>('/api/billing/dev-activate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ plan_slug }),
    }),

  getWorkspaceSettings: () => request<WorkspaceSettingsBundle>('/api/settings'),

  getAuditLogs: (params?: { limit?: number; offset?: number }) => {
    const q = new URLSearchParams()
    if (params?.limit != null) q.set('limit', String(params.limit))
    if (params?.offset != null) q.set('offset', String(params.offset))
    const qs = q.toString()
    return request<AuditLogListResponse>(`/api/audit/logs${qs ? `?${qs}` : ''}`)
  },

  patchWorkspaceCompany: (data: Partial<WorkspaceCompany>) =>
    request<WorkspaceSettingsBundle>('/api/settings/workspace', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  patchOwnerProfile: (data: { display_name?: string; avatar_url?: string | null }) =>
    request<WorkspaceSettingsBundle>('/api/settings/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  uploadOwnerAvatar: async (file: Blob) => {
    const fd = new FormData()
    fd.append('file', file, 'avatar.jpg')
    return request<WorkspaceSettingsBundle>('/api/settings/profile/avatar', {
      method: 'POST',
      body: fd,
    })
  },

  deleteOwnerAvatar: () =>
    request<WorkspaceSettingsBundle>('/api/settings/profile/avatar', { method: 'DELETE' }),

  getOutreachRules: () => request<OutreachRule[]>('/api/settings/rules'),

  createOutreachRule: (data: {
    rule_kind: OutreachRule['rule_kind']
    label: string
    pattern: string
    enabled?: boolean
    priority?: number
  }) =>
    request<OutreachRule>('/api/settings/rules', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  updateOutreachRule: (
    id: number,
    data: Partial<Pick<OutreachRule, 'label' | 'pattern' | 'enabled' | 'priority'>>,
  ) =>
    request<OutreachRule>(`/api/settings/rules/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteOutreachRule: (id: number) =>
    request<void>(`/api/settings/rules/${id}`, { method: 'DELETE' }),

  getEmailSuppressions: () => request<EmailSuppressionItem[]>('/api/settings/suppressions'),

  addEmailSuppression: (data: { email: string; note?: string }) =>
    request<EmailSuppressionItem>('/api/settings/suppressions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteEmailSuppression: (id: number) =>
    request<void>(`/api/settings/suppressions/${id}`, { method: 'DELETE' }),

  getAuthConfig: () => request<AuthConfig>('/api/auth/config'),

  getAuthBootstrap: () => request<AuthBootstrapResponse>('/api/auth/bootstrap'),

  registerWorkspace: (data: { company_name: string; display_name?: string }) =>
    request<AuthRegisterResponse>('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getAuthMe: () => request<AuthMeResponse>('/api/auth/me'),

  getTeamMembers: () =>
    request<{ items: TeamMemberEnterprise[] }>('/api/team/members').then(r => ({
      items: r.items,
    })),

  inviteTeamMember: (data: { email: string; role: string; display_name?: string }) =>
    request<{ member: TeamMemberEnterprise; invited: boolean }>('/api/team/members', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  updateTeamMember: (id: string, data: { role?: string; display_name?: string }) =>
    request<TeamMemberEnterprise>(`/api/team/members/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  removeTeamMember: (id: string) =>
    request<void>(`/api/team/members/${id}`, { method: 'DELETE' }),
}
