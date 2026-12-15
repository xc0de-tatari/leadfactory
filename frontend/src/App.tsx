import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import EmailPermissionEditor from './components/campaign/EmailPermissionEditor'
import {
  Download, Upload, Filter, Mail, MapPin, PanelLeft, PanelLeftClose, Phone,
  RefreshCw, Search, Target, Users, Linkedin,
  CheckCircle2, XCircle, Clock, AlertCircle, X, RotateCw,
  BarChart3, Database, Shield, Sparkles, Briefcase, Trash2,
  ScanSearch, Activity, Handshake, Send, Home,
} from 'lucide-react'
import { api, Lead, LeadFilters, Stats, Job } from './lib/api'
import { notifyApiError } from './lib/notify'
import JobProgress from './components/JobProgress'
import Logo from './components/Logo'
import LeadSearchBar from './components/LeadSearchBar'
import LeadTimeline from './components/LeadTimeline'
import LeadMetaKeynote, { LeadIndustryField } from './components/LeadMetaKeynote'
import AppAbstractBackdrop from './components/AppAbstractBackdrop'
import TabContentSkeleton from './components/TabContentSkeleton'
import type { AppTab } from './lib/homeAgent'
import { prefetchTab } from './lib/prefetchTabs'

const HomeHub = lazy(() => import('./components/home/HomeHub'))
const SalesHub = lazy(() => import('./components/SalesHub'))
const CampaignsHub = lazy(() => import('./components/CampaignsHub'))
const CollectWizard = lazy(() => import('./components/CollectWizard'))
const DirectCollect = lazy(() => import('./components/DirectCollect'))
import LeadGroupStrip, { LeadGroupActiveBar } from './components/LeadGroupStrip'
import LeadGroupDeleteModal, { type GroupDeleteMode } from './components/LeadGroupDeleteModal'
import LeadGroupTransferMenu from './components/LeadGroupTransferMenu'
import LeadExportModal from './components/LeadExportModal'
import LeadImportModal from './components/LeadImportModal'
import LeadImportReviewModal from './components/LeadImportReviewModal'
import type { LeadImportReviewContext } from './lib/leadImport'
import { LeadSelectionStatus, LeadTableSelectHeader } from './components/LeadBulkSelection'
import WorkspaceSettingsModal from './components/WorkspaceSettingsModal'
import WorkspaceProfileButton from './components/WorkspaceProfileButton'
import { useAuthOptional } from './components/enterprise/AuthProvider'
import { LeadGroupSummary } from './lib/api'
import { LEAD_CHANNEL_LABELS } from './lib/leadChannels'
import { LEAD_SOURCE_LABELS, leadSourceLabel } from './lib/leadSources'
import { CollectConfig } from './lib/scraperFields'
import { discoverResultIds, linkDiscoverResults } from './lib/discoverResults'
import { createDiscoverRunFolder } from './lib/discoverRunFolder'
import {
  getJobDisplayName,
  getJobDisplaySubline,
  getJobResultsLabel,
  canRestartJob,
  getJobStatusLabel,
  getRestartJobLabel,
  getRestartJobLabelForPending,
  getRestartJobTitle,
} from './lib/jobs'
import { formatJobCompletionMessage } from './lib/jobProgress'

const STATUS_COLORS: Record<string, string> = {
  new: 'bg-brand-500/20 text-brand-300',
  qualified: 'bg-emerald-500/20 text-emerald-300',
  contacted: 'bg-amber-500/20 text-amber-300',
  waiting: 'bg-cyan-500/20 text-cyan-300',
  converted: 'bg-purple-500/20 text-purple-300',
  rejected: 'bg-red-500/20 text-red-300',
  do_not_contact: 'bg-slate-500/20 text-slate-400',
}

function ScoreBadge({ score }: { score: number }) {
  const color = score >= 70 ? 'text-emerald-400' : score >= 40 ? 'text-amber-400' : 'text-slate-400'
  return (
    <div className={`flex items-center gap-1 font-semibold ${color}`}>
      <Target className="w-3.5 h-3.5" />
      {score.toFixed(0)}
    </div>
  )
}

function PageHeader({ kicker, title, subtitle }: { kicker: string; title: React.ReactNode; subtitle?: string }) {
  return (
    <div className="mb-8">
      <div className="keynote-kicker">
        <Sparkles className="w-4 h-4" />
        {kicker}
      </div>
      <h2 className="keynote-title">{title}</h2>
      {subtitle && <p className="keynote-subtitle">{subtitle}</p>}
    </div>
  )
}

function StatCard({ label, value, icon: Icon, sub }: {
  label: string; value: string | number; icon: React.ElementType; sub?: string
}) {
  return (
    <div className="fancy-stat group hover:border-brand-500/30 transition-all duration-300">
      <div className="fancy-stat-glow group-hover:bg-brand-500/20 transition-colors" />
      <div className="relative flex items-start justify-between">
        <div>
          <p className="text-slate-400 text-sm">{label}</p>
          <p className="text-3xl font-bold mt-1 tracking-tight">{value}</p>
          {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
        </div>
        <div className="p-3 rounded-xl bg-brand-600/15">
          <Icon className="w-5 h-5 text-brand-400" />
        </div>
      </div>
    </div>
  )
}

function JobStatusIcon({ status }: { status: string }) {
  if (status === 'completed') return <CheckCircle2 className="w-4 h-4 text-emerald-400" />
  if (status === 'failed') return <XCircle className="w-4 h-4 text-red-400" />
  if (status === 'running') return <RefreshCw className="w-4 h-4 text-brand-400 animate-spin" />
  return <Clock className="w-4 h-4 text-slate-400" />
}

type Tab = AppTab
type CollectMode = 'google_business' | 'direct'

type NavTab = { id: Tab; label: string; icon: React.ElementType }

const NAV_TABS_LEFT: NavTab[] = [
  { id: 'leads', label: 'Leads', icon: Users },
  { id: 'collect', label: 'Discover', icon: ScanSearch },
]

const NAV_TAB_HOME: NavTab = { id: 'home', label: 'Home', icon: Home }

const NAV_TABS_RIGHT: NavTab[] = [
  { id: 'jobs', label: 'Pulse', icon: Activity },
  { id: 'sales', label: 'Sales Hub', icon: Handshake },
  { id: 'campaigns', label: 'Outreach', icon: Send },
]

function NavTabButton({
  item,
  active,
  onSelect,
  center,
}: {
  item: NavTab
  active: boolean
  onSelect: (id: Tab) => void
  center?: boolean
}) {
  const Icon = item.icon
  return (
    <button
      type="button"
      onClick={() => onSelect(item.id)}
      onMouseEnter={() => prefetchTab(item.id)}
      onFocus={() => prefetchTab(item.id)}
      className={`glass-tab ${center ? 'glass-tab-home' : ''} ${active ? 'glass-tab-active' : 'glass-tab-inactive'}`}
    >
      <Icon className="w-4 h-4 shrink-0" />
      <span>{item.label}</span>
    </button>
  )
}

function HeaderNav({ tab, onTabChange }: { tab: Tab; onTabChange: (tab: Tab) => void }) {
  return (
    <nav className="header-nav header-nav--centered" aria-label="Hauptnavigation">
      <div className="header-nav-group glass-tabs">
        {NAV_TABS_LEFT.map(item => (
          <NavTabButton key={item.id} item={item} active={tab === item.id} onSelect={onTabChange} />
        ))}
      </div>
      <div className="header-nav-home glass-tabs">
        <NavTabButton item={NAV_TAB_HOME} active={tab === 'home'} onSelect={onTabChange} center />
      </div>
      <div className="header-nav-group glass-tabs">
        {NAV_TABS_RIGHT.map(item => (
          <NavTabButton key={item.id} item={item} active={tab === item.id} onSelect={onTabChange} />
        ))}
      </div>
    </nav>
  )
}

function TabPanel({
  show,
  mounted,
  label,
  children,
}: {
  show: boolean
  mounted: boolean
  label: string
  children: React.ReactNode
}) {
  if (!mounted) return null
  return (
    <div className={show ? 'fancy-fade-in' : 'hidden'} aria-hidden={!show}>
      <Suspense fallback={<TabContentSkeleton label={label} />}>{children}</Suspense>
    </div>
  )
}

export default function App() {
  const auth = useAuthOptional()
  const canDeleteLeads = auth?.me?.auth_mode === 'header' ||
    ['owner', 'admin'].includes(auth?.me?.tenant.role ?? '')
  const [tab, setTab] = useState<Tab>('home')
  const [visitedTabs, setVisitedTabs] = useState<Set<Tab>>(() => new Set(['home']))
  const leadsLoadedOnceRef = useRef(false)
  const filterMetaLoadedRef = useRef(false)
  const jobsRef = useRef<Job[]>([])
  const tabRef = useRef<Tab>('home')
  tabRef.current = tab

  const goHome = useCallback(() => {
    setTab('home')
    setVisitedTabs(prev => {
      if (prev.has('home')) return prev
      const next = new Set(prev)
      next.add('home')
      return next
    })
  }, [])

  const lastAuthUserRef = useRef<string | null>(null)
  useEffect(() => {
    const uid = auth?.me?.user_id ?? null
    if (!uid) {
      lastAuthUserRef.current = null
      return
    }
    if (lastAuthUserRef.current !== uid) {
      lastAuthUserRef.current = uid
      goHome()
    }
  }, [auth?.me?.user_id, goHome])
  const [leads, setLeads] = useState<Lead[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [jobs, setJobs] = useState<Job[]>([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(0)
  const [loading, setLoading] = useState(false)
  const [leadsRefreshing, setLeadsRefreshing] = useState(false)
  const [filters, setFilters] = useState<LeadFilters>({ page: 1, page_size: 50, sort_by: 'lead_score', sort_order: 'desc' })
  const [draftFilters, setDraftFilters] = useState<LeadFilters>({ page: 1, page_size: 50, sort_by: 'lead_score', sort_order: 'desc' })
  const [showFilters, setShowFilters] = useState(true)
  const [bundeslaender, setBundeslaender] = useState<string[]>([])
  const [cities, setCities] = useState<string[]>([])
  const [industries, setIndustries] = useState<string[]>([])
  const [groupActionMsg, setGroupActionMsg] = useState('')
  const [openNewGroupModal, setOpenNewGroupModal] = useState(false)
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [ownerDisplayName, setOwnerDisplayName] = useState('')
  const [ownerAvatarUrl, setOwnerAvatarUrl] = useState<string | null>(null)
  const [restartingJobId, setRestartingJobId] = useState<number | null>(null)
  const jobStatusRef = useRef<Map<number, string>>(new Map())
  /** Discover-Lauf → Gruppe, die nach Job-Ende per Tag synchronisiert wird */
  const discoverGroupByJobRef = useRef<Map<number, number>>(new Map())
  const discoverOpeningRef = useRef<Set<number>>(new Set())

  // Collect
  const [collectLoading, setCollectLoading] = useState(false)
  const [collectMessage, setCollectMessage] = useState('')
  const [collectMode, setCollectMode] = useState<CollectMode>('google_business')
  const [showExportModal, setShowExportModal] = useState(false)
  const [showImportModal, setShowImportModal] = useState(false)
  const [importReviewOpen, setImportReviewOpen] = useState(false)
  const [importReviewCtx, setImportReviewCtx] = useState<LeadImportReviewContext | null>(null)
  const [timelineKey, setTimelineKey] = useState(0)

  const [leadGroups, setLeadGroups] = useState<LeadGroupSummary[]>([])
  const [groupsLoading, setGroupsLoading] = useState(false)
  const [activeGroupId, setActiveGroupId] = useState<number | null>(null)
  const [activeGroupName, setActiveGroupName] = useState<string | null>(null)
  const [groupToDelete, setGroupToDelete] = useState<LeadGroupSummary | null>(null)
  const [checkedLeadIds, setCheckedLeadIds] = useState<Set<number>>(new Set())
  const [selectAllLoading, setSelectAllLoading] = useState(false)
  const [selectionCapped, setSelectionCapped] = useState(false)

  const loadOwnerProfile = useCallback(async () => {
    try {
      const me = await api.getSalesMe()
      setOwnerDisplayName(me.display_name)
      setOwnerAvatarUrl(me.avatar_url ?? null)
    } catch {
      try {
        const ws = await api.getWorkspaceSettings()
        setOwnerDisplayName(ws.owner.display_name)
        setOwnerAvatarUrl(ws.owner.avatar_url ?? null)
      } catch {
        /* ignore */
      }
    }
  }, [])

  const loadLeadGroups = useCallback(async () => {
    setGroupsLoading(true)
    try {
      setLeadGroups(await api.getLeadGroups())
    } catch {
      setLeadGroups([])
    } finally {
      setGroupsLoading(false)
    }
  }, [])

  const loadStats = useCallback(async () => {
    try {
      setStats(await api.getStats(true))
    } catch {
      /* KPI-Karten optional */
    }
  }, [])

  useEffect(() => {
    setVisitedTabs(prev => {
      if (prev.has(tab)) return prev
      const next = new Set(prev)
      next.add(tab)
      return next
    })
  }, [tab])

  const loadData = useCallback(async () => {
    const blocking = !leadsLoadedOnceRef.current
    if (blocking) setLoading(true)
    else setLeadsRefreshing(true)
    try {
      const leadsRes = activeGroupId
        ? await api.getLeadGroupLeads(activeGroupId, {
            page: filters.page,
            page_size: filters.page_size,
            sort_by: filters.sort_by,
            sort_order: filters.sort_order,
          })
        : await api.getLeads(filters)
      setLeads(leadsRes.items)
      setTotal(leadsRes.total)
      setTotalPages(leadsRes.total_pages)
      leadsLoadedOnceRef.current = true
    } catch (e) {
      notifyApiError(e, 'Leads konnten nicht geladen werden')
      setLeads([])
      setTotal(0)
      setTotalPages(0)
      const msg = e instanceof Error ? e.message : 'Unbekannter Fehler'
      const isLocal =
        typeof window !== 'undefined' &&
        /localhost|127\.0\.0\.1/.test(window.location.hostname)
      const hint =
        isLocal && (msg.includes('fetch') || msg.includes('Failed') || msg.includes('erreichbar'))
          ? ' — Backend lokal starten: cd backend && ./start-dev.sh'
          : ''
      setCollectMessage(`Fehler beim Laden: ${msg}${hint}`)
    } finally {
      setLoading(false)
      setLeadsRefreshing(false)
    }
  }, [filters, activeGroupId])

  const loadJobs = useCallback(async (options?: { notifyOnComplete?: boolean }) => {
    try {
      const j = await api.getJobs()
      if (options?.notifyOnComplete) {
        for (const job of j) {
          const prev = jobStatusRef.current.get(job.id)
          if (prev !== 'completed' && job.status === 'completed') {
            let msg = formatJobCompletionMessage(job)
            const groupId = discoverGroupByJobRef.current.get(job.id)
            if (groupId) {
              try {
                const res = await linkDiscoverResults(api, groupId, job.config)
                const g = (await api.getLeadGroups()).find(x => x.id === groupId)
                msg = `${msg || `Job #${job.id} fertig`} · Ordner „${g?.name || 'Gruppe'}“: ${res.stats.total} Lead(s)`
                discoverGroupByJobRef.current.delete(job.id)
                await loadLeadGroups()
              } catch (e: unknown) {
                msg = `${msg || `Job #${job.id} fertig`} · Ordner-Sync: ${e instanceof Error ? e.message : 'Fehler'}`
              }
            }
            if (msg) setCollectMessage(msg)
          }
          jobStatusRef.current.set(job.id, job.status)
        }
      } else {
        for (const job of j) {
          jobStatusRef.current.set(job.id, job.status)
        }
      }
      setJobs(j)
    } catch (e) {
      notifyApiError(e, 'Jobs konnten nicht geladen werden')
    }
  }, [loadLeadGroups])

  useEffect(() => {
    loadOwnerProfile()
  }, [loadOwnerProfile])

  useEffect(() => {
    if (tab !== 'leads') return
    if (filterMetaLoadedRef.current) return
    filterMetaLoadedRef.current = true
    void Promise.all([
      api.getBundeslaender().then(setBundeslaender),
      api.getCities().then(setCities),
      api.getIndustries().then(setIndustries),
    ]).catch(console.error)
  }, [tab])

  useEffect(() => {
    if (tab !== 'leads') return
    void loadData()
  }, [tab, loadData])

  const prevGroupIdRef = useRef<number | null | undefined>(undefined)
  useEffect(() => {
    if (prevGroupIdRef.current === undefined) {
      prevGroupIdRef.current = activeGroupId
      return
    }
    if (prevGroupIdRef.current === activeGroupId) return
    prevGroupIdRef.current = activeGroupId
    leadsLoadedOnceRef.current = false
    if (tab === 'leads') void loadData()
  }, [activeGroupId, tab, loadData])

  useEffect(() => {
    if (tab === 'leads' || tab === 'collect') void loadStats()
  }, [tab, loadStats])

  useEffect(() => {
    if (tab === 'leads') loadLeadGroups()
  }, [tab, loadLeadGroups])

  useEffect(() => {
    jobsRef.current = jobs
  }, [jobs])

  useEffect(() => {
    if (tab !== 'jobs' && tab !== 'collect') return
    void loadJobs(tab === 'collect' ? { notifyOnComplete: true } : undefined)
  }, [tab, loadJobs])

  useEffect(() => {
    if (tab !== 'collect' && tab !== 'jobs') return
    const interval = setInterval(() => {
      const currentTab = tabRef.current
      const running = jobsRef.current.some(j => j.status === 'running')
      if (currentTab === 'jobs' && !running) return
      void loadJobs({ notifyOnComplete: currentTab === 'collect' })
    }, 4000)
    return () => clearInterval(interval)
  }, [tab, loadJobs])

  const updateDraftFilter = (key: keyof LeadFilters, value: unknown) => {
    setDraftFilters(prev => ({ ...prev, [key]: value, page: 1 }))
  }

  const applyFilters = () => {
    setActiveGroupId(null)
    setActiveGroupName(null)
    setFilters({ ...draftFilters, page: 1, lead_ids: undefined })
  }

  const clearFilters = () => {
    const defaults = { page: 1, page_size: 50, sort_by: 'lead_score', sort_order: 'desc' } as LeadFilters
    setDraftFilters(defaults)
    setFilters(defaults)
    setActiveGroupId(null)
    setActiveGroupName(null)
  }

  const filterSnapshot = (): Record<string, unknown> => {
    const { page: _p, page_size: _s, lead_ids: _l, ...rest } = draftFilters
    return rest
  }

  const baseListFilters = (): LeadFilters => ({
    page: 1,
    page_size: 50,
    sort_by: 'lead_score',
    sort_order: 'desc',
  })

  const selectLeadGroup = async (groupId: number | null) => {
    if (groupId === null) {
      setActiveGroupId(null)
      setActiveGroupName(null)
      const restored = { ...draftFilters, page: 1, lead_ids: undefined }
      setFilters(restored)
      return
    }
    try {
      const g = await api.getLeadGroup(groupId)
      setActiveGroupId(g.id)
      setActiveGroupName(g.name)
      setCheckedLeadIds(new Set())
      const clean = baseListFilters()
      setFilters(clean)
      setDraftFilters(clean)
      if (g.stats.total === 0) {
        setGroupActionMsg(`Ordner „${g.name}“ ist leer — Leads per „In Gruppe“ hinzufügen.`)
      }
    } catch (e: unknown) {
      setGroupActionMsg(`Fehler: ${e instanceof Error ? e.message : 'Gruppe laden fehlgeschlagen'}`)
    }
  }

  const toggleLeadCheck = (id: number, e?: React.MouseEvent) => {
    e?.stopPropagation()
    setCheckedLeadIds(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const filtersForSelection = useCallback((): LeadFilters => {
    const { page: _p, page_size: _s, lead_ids: _l, ...rest } = filters
    return { ...rest, sort_by: filters.sort_by, sort_order: filters.sort_order }
  }, [filters])

  const selectionContextKey = useMemo(() => {
    if (activeGroupId) return `group:${activeGroupId}`
    return `filter:${JSON.stringify(filtersForSelection())}`
  }, [activeGroupId, filtersForSelection])

  useEffect(() => {
    setCheckedLeadIds(new Set())
    setSelectionCapped(false)
  }, [selectionContextKey])

  const clearLeadSelection = () => {
    setCheckedLeadIds(new Set())
    setSelectionCapped(false)
  }

  const toggleAllPageLeads = () => {
    const ids = leads.map(l => l.id)
    const allOnPage = ids.length > 0 && ids.every(id => checkedLeadIds.has(id))
    setCheckedLeadIds(prev => {
      const next = new Set(prev)
      ids.forEach(id => (allOnPage ? next.delete(id) : next.add(id)))
      return next
    })
  }

  const allInScopeSelected = useMemo(() => {
    if (total === 0 || checkedLeadIds.size === 0) return false
    if (checkedLeadIds.size >= total) return true
    if (selectionCapped && checkedLeadIds.size >= Math.min(total, 60_000)) return true
    return false
  }, [checkedLeadIds.size, total, selectionCapped])

  const selectAllInScope = useCallback(async () => {
    if (total === 0) return
    if (allInScopeSelected) {
      clearLeadSelection()
      return
    }
    setSelectAllLoading(true)
    setGroupActionMsg('')
    try {
      const prep = activeGroupId
        ? await api.prepareExport({ group_id: activeGroupId, max_leads: 60_000 })
        : await api.prepareExport({ filters: filtersForSelection(), max_leads: 60_000 })
      setCheckedLeadIds(new Set(prep.lead_ids))
      setSelectionCapped(prep.export_count < prep.total_matched)
      if (prep.export_count < prep.total_matched) {
        setCollectMessage(
          `${prep.export_count.toLocaleString('de-DE')} von ${prep.total_matched.toLocaleString('de-DE')} ausgewählt (Maximum 60.000).`,
        )
      }
    } catch (e: unknown) {
      setCollectMessage(`Auswahl: ${e instanceof Error ? e.message : 'Fehler'}`)
    } finally {
      setSelectAllLoading(false)
    }
  }, [total, allInScopeSelected, activeGroupId, filtersForSelection])

  const transferToGroup = async (groupId: number) => {
    const ids = [...checkedLeadIds]
    if (!ids.length) return
    try {
      const res = await api.addLeadsToGroup(groupId, ids)
      const g = leadGroups.find(x => x.id === groupId)
      setGroupActionMsg(
        `${res.added} Lead(s) zu „${g?.name || 'Gruppe'}“ hinzugefügt · gesamt ${res.stats.total}`,
      )
      setCheckedLeadIds(new Set())
      await loadLeadGroups()
      if (activeGroupId === groupId) await selectLeadGroup(groupId)
    } catch (e: unknown) {
      setGroupActionMsg(`Fehler: ${e instanceof Error ? e.message : 'Transfer fehlgeschlagen'}`)
    }
  }

  const deleteSelectedLeads = async () => {
    const ids = [...checkedLeadIds]
    if (!ids.length || !canDeleteLeads) return
    if (ids.length > 10_000) {
      setCollectMessage('Maximal 10.000 Leads pro Löschvorgang. Bitte Auswahl verkleinern.')
      return
    }
    const label = ids.length === 1 ? 'diesen Lead' : `${ids.length.toLocaleString('de-DE')} Leads`
    if (!window.confirm(`${label} endgültig löschen? Das kann nicht rückgängig gemacht werden. Andere gespeicherte Dubletten bleiben erhalten und können danach sichtbar werden.`)) return
    try {
      const res = await api.deleteLeadsBulk(ids)
      setCollectMessage(`${res.deleted.toLocaleString('de-DE')} Lead(s) gelöscht.`)
      setCheckedLeadIds(new Set())
      await loadData()
      await loadStats()
      await loadLeadGroups()
    } catch (e: unknown) {
      setCollectMessage(`Löschen: ${e instanceof Error ? e.message : 'Fehler'}`)
    }
  }

  const createGroupByName = async (name: string) => {
    const ids = [...checkedLeadIds]
    try {
      const g = await api.createLeadGroup({
        name: name.trim(),
        saved_filter: filterSnapshot(),
        lead_ids: ids,
      })
      setGroupActionMsg(`Gruppe „${g.name}“ erstellt · ${ids.length} Lead(s) übernommen`)
      setCheckedLeadIds(new Set())
      await loadLeadGroups()
      await selectLeadGroup(g.id)
    } catch (e: unknown) {
      setGroupActionMsg(`Fehler: ${e instanceof Error ? e.message : 'Gruppe konnte nicht erstellt werden'}`)
      throw e
    }
  }

  const handleDeleteGroupConfirm = async (mode: GroupDeleteMode) => {
    if (!groupToDelete) return
    try {
      const res = await api.deleteLeadGroup(groupToDelete.id, mode === 'with_leads')
      if (activeGroupId === groupToDelete.id) {
        await selectLeadGroup(null)
      }
      setCheckedLeadIds(new Set())
      await loadLeadGroups()
      await loadData()
      if (mode === 'with_leads') {
        setCollectMessage(
          `Ordner „${res.group_name}“ aufgelöst · ${res.leads_deleted} Lead(s) endgültig gelöscht.`,
        )
      } else {
        setCollectMessage(
          `Ordner „${res.group_name}“ entfernt · ${res.leads_released} Lead(s) wieder unter „Alle“.`,
        )
      }
    } catch (e: unknown) {
      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Ordner konnte nicht gelöscht werden'}`)
      throw e
    }
  }

  const syncActiveGroupFilter = async () => {
    if (!activeGroupId) return
    await api.updateLeadGroup(activeGroupId, { saved_filter: filterSnapshot() })
    await api.syncLeadGroupFilter(activeGroupId)
    await loadLeadGroups()
    await selectLeadGroup(activeGroupId)
  }

  const handleCollectLaunch = async (config: CollectConfig) => {
    setCollectLoading(true)
    setCollectMessage('')
    try {
      let runTag: string | undefined
      let groupNote = ''
      let pendingGroupId: number | undefined
      if (config.group_name?.trim()) {
        const created = await createDiscoverRunFolder(data => api.createLeadGroup(data), config.group_name)
        const g = created.folder
        runTag = created.runTag
        pendingGroupId = g.id
        groupNote = ` · Ordner „${g.name}“ wird nach dem Lauf befüllt`
      }
      const tags = runTag ? [...config.tags, runTag] : config.tags
      const job = await api.startGooglePlaces(config.query, config.location, {
        queries: config.queries,
        max_results: config.max_results,
        deep_search: config.deep_search,
        with_email: config.with_email,
        enrich_impressum: config.enrich_impressum,
        enrich_fields: config.enrich_fields,
        use_playwright: config.use_playwright,
        radius_km: config.radius_km,
        tags,
      })
      if (pendingGroupId) discoverGroupByJobRef.current.set(job.id, pendingGroupId)
      jobStatusRef.current.set(job.id, job.status)
      setCollectMessage(
        `Suchlauf #${job.id} gestartet · Suchmenge: ${config.max_results.toLocaleString('de-DE')} Unternehmen aus ${config.queries?.length || 1} Branche(n). `
        + `Dieser Lauf: höchstens ${Math.min(config.max_results, 600).toLocaleString('de-DE')} Roh-Treffer, keine automatische Fortsetzung. Fortschritt unten.${groupNote}`,
      )
      await loadJobs()
      await loadLeadGroups()
    } catch (e: unknown) {
      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Unbekannt'}`)
    } finally {
      setCollectLoading(false)
    }
  }

  const handleDirectScan = async (domains: string[], tags: string[]) => {
    setCollectLoading(true)
    setCollectMessage('')
    try {
      const job = await api.startImpressumScan(domains, tags)
      jobStatusRef.current.set(job.id, job.status)
      setCollectMessage(`Direct-Scan Job #${job.id} — ${domains.length} Domains`)
      setTab('jobs')
    } catch (e: unknown) {
      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Unbekannt'}`)
    } finally {
      setCollectLoading(false)
    }
  }

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>, sourceType: string) => {
    const file = e.target.files?.[0]
    if (!file) return
    setCollectLoading(true)
    setCollectMessage('')
    try {
      const job = await api.importCsv(file, sourceType, '')
      setCollectMessage(`Import gestartet (Job #${job.id}) – ${file.name}`)
      setTab('jobs')
    } catch (err: unknown) {
      setCollectMessage(`Fehler: ${err instanceof Error ? err.message : 'Unbekannt'}`)
    } finally {
      setCollectLoading(false)
      e.target.value = ''
    }
  }

  const applyHeroSearch = useCallback((query: string) => {
    setActiveGroupId(null)
    setActiveGroupName(null)
    const apply = (prev: LeadFilters) => {
      const { lead_ids: _l, ...rest } = prev
      return { ...rest, search: query || undefined, page: 1 }
    }
    setDraftFilters(apply)
    setFilters(apply)
  }, [])

  const handleDismissJob = async (jobId: number) => {
    try {
      await api.deleteJob(jobId)
      setJobs(prev => prev.filter(j => j.id !== jobId))
    } catch (e: unknown) {
      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Unbekannt'}`)
    }
  }

  const handleRestartJob = async (job: Job) => {
    setRestartingJobId(job.id)
    setCollectMessage('')
    try {
      const newJob = await api.restartJob(job.id)
      setCollectMessage(`${getRestartJobLabel(job)} gestartet (Job #${newJob.id})`)
      await loadJobs()
    } catch (e: unknown) {
      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Unbekannt'}`)
    } finally {
      setRestartingJobId(null)
    }
  }

  const activeFilterCount = Object.entries(draftFilters).filter(([k, v]) =>
    v !== undefined && v !== '' && !['page', 'page_size', 'sort_by', 'sort_order'].includes(k)
  ).length

  const selectedLeadIdsArray = useMemo(() => [...checkedLeadIds], [checkedLeadIds])
  const selectionScopeLabel = activeGroupId
    ? `Ordner „${activeGroupName || 'Gruppe'}“`
    : 'aktuelle Filterliste'
  const pageFullySelected =
    leads.length > 0 && leads.every(l => checkedLeadIds.has(l.id))
  const pagePartiallySelected = leads.some(l => checkedLeadIds.has(l.id))
  const selectedWithEmailOnPage = useMemo(
    () =>
      leads.filter(
        l =>
          checkedLeadIds.has(l.id) &&
          Boolean((l.email && l.email.trim()) || (l.contact_email && l.contact_email.trim())),
      ).length,
    [leads, checkedLeadIds],
  )

  return (
    <div className="min-h-screen">
      {/* Header */}
      <header className="bg-slate-950/80 backdrop-blur-xl sticky top-0 z-50">
        <div className="max-w-[1600px] mx-auto px-4 sm:px-6">
          <div className="hidden md:grid md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4 py-3.5">
            <div className="justify-self-start min-w-0">
              <Logo showTagline={false} size="sm" />
            </div>
            <HeaderNav tab={tab} onTabChange={setTab} />
            <div className="justify-self-end flex items-center gap-2">
              <WorkspaceProfileButton
                displayName={ownerDisplayName}
                avatarUrl={ownerAvatarUrl}
                onClick={() => setShowSettings(true)}
              />
            </div>
          </div>

          <div className="md:hidden py-3 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <Logo showTagline={false} size="sm" />
              <div className="flex items-center gap-2 shrink-0">
                <WorkspaceProfileButton
                  displayName={ownerDisplayName}
                  avatarUrl={ownerAvatarUrl}
                  onClick={() => setShowSettings(true)}
                />
              </div>
            </div>
            <div className="flex justify-center nav-scroll-hide">
              <HeaderNav tab={tab} onTabChange={setTab} />
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-[1600px] mx-auto px-6 py-6">
        {collectMessage && (
          <div className={`fancy-card p-4 mb-6 flex items-center gap-2 text-sm ${
            collectMessage.startsWith('Fehler') ? 'border-red-800/50 text-red-300 bg-red-950/20' : 'border-emerald-800/50 text-emerald-300 bg-emerald-950/20'
          }`}>
            {collectMessage.startsWith('Fehler')
              ? <AlertCircle className="w-4 h-4 shrink-0" />
              : <CheckCircle2 className="w-4 h-4 shrink-0" />}
            {collectMessage}
          </div>
        )}

        {/* Stats – ausgeblendet auf Discover für fokussierten Wizard */}
        {stats && tab !== 'home' && tab !== 'collect' && tab !== 'sales' && tab !== 'campaigns' && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Gesamt Leads" value={stats.total_leads} icon={Database} />
            <StatCard label="Mit E-Mail" value={stats.with_email} icon={Mail}
              sub={stats.total_leads ? `${Math.round(stats.with_email / stats.total_leads * 100)}% Abdeckung` : undefined} />
            <StatCard label="Qualifiziert" value={stats.qualified} icon={Target} />
            <StatCard label="Ø Lead Score" value={stats.avg_score} icon={BarChart3} />
          </div>
        )}

        {/* Tabs moved to header */}
        <TabPanel show={tab === 'home'} mounted={visitedTabs.has('home')} label="Home wird geladen…">
          <HomeHub onNavigate={setTab} />
        </TabPanel>

        {/* LEADS TAB */}
        {tab === 'leads' && (
          <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface leads-hub">
            <div>
              <div className="mb-8 flex flex-col xl:flex-row xl:items-center xl:justify-between gap-5 xl:gap-12">
                <div className="shrink-0 min-w-0">
                  <PageHeader
                    kicker="LeadFactory DE · Lead Intelligence"
                    title={<>Deine <span className="keynote-accent">Leads</span></>}
                    subtitle={`${total.toLocaleString('de-DE')} Unternehmen in deiner Datenbank · intelligent gefiltert & bewertet`}
                  />
                </div>

                <div className="w-full xl:flex-1 xl:min-w-[420px]">
                  <LeadSearchBar
                    filters={filters}
                    onApplySearch={applyHeroSearch}
                    onSelectLead={setSelectedLead}
                    loading={loading}
                  />
                </div>
              </div>

              <LeadGroupStrip
                groups={leadGroups}
                activeGroupId={activeGroupId}
                onSelectGroup={selectLeadGroup}
                onCreateGroup={() => setOpenNewGroupModal(true)}
                onDeleteGroup={setGroupToDelete}
                loading={groupsLoading}
              />

              <div className="flex gap-6">
                {/* Filter Sidebar */}
                {showFilters && (
                  <aside className={`w-72 shrink-0 space-y-4 ${activeGroupId ? 'opacity-50 pointer-events-none' : ''}`}>
                    <div className="fancy-card p-5">
                      <div className="flex items-center justify-between mb-5">
                        <h3 className="font-semibold flex items-center gap-2">
                          <Filter className="w-4 h-4 text-brand-400" /> Filter
                          {activeFilterCount > 0 && (
                            <span className="badge bg-brand-600/30 text-brand-300">{activeFilterCount}</span>
                          )}
                        </h3>
                        {activeFilterCount > 0 && (
                          <button onClick={clearFilters} className="text-xs text-slate-500 hover:text-slate-300">Zurücksetzen</button>
                        )}
                      </div>

                      <div className="space-y-3">
                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Bundesland</label>
                          <select
                            className="input"
                            value={draftFilters.bundesland || ''}
                            onChange={e => updateDraftFilter('bundesland', e.target.value || undefined)}
                          >
                            <option value="">Alle</option>
                            {bundeslaender.map(b => <option key={b} value={b}>{b}</option>)}
                          </select>
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Branche</label>
                          <select
                            className="input"
                            value={draftFilters.industry || ''}
                            onChange={e => updateDraftFilter('industry', e.target.value || undefined)}
                          >
                            <option value="">Alle</option>
                            {industries.map(i => <option key={i} value={i}>{i}</option>)}
                          </select>
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">PLZ-Präfix</label>
                          <input
                            className="input"
                            placeholder="z.B. 80"
                            maxLength={5}
                            value={draftFilters.postal_code_prefix || ''}
                            onChange={e => updateDraftFilter('postal_code_prefix', e.target.value || undefined)}
                          />
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Standort</label>
                          <select
                            className="input"
                            value={typeof draftFilters.city === 'string' ? draftFilters.city : (draftFilters.city?.[0] || '')}
                            onChange={e => updateDraftFilter('city', e.target.value || undefined)}
                          >
                            <option value="">Alle Standorte</option>
                            {cities.map(c => (
                              <option key={c} value={c}>{c}</option>
                            ))}
                          </select>
                          {!cities.length && (
                            <p className="text-[10px] text-slate-600 mt-1">Städte erscheinen nach dem ersten Import.</p>
                          )}
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Min. Score</label>
                          <input
                            type="range" min={0} max={100}
                            value={draftFilters.min_score || 0}
                            onChange={e => updateDraftFilter('min_score', Number(e.target.value) || undefined)}
                            className="w-full accent-brand-500"
                          />
                          <span className="text-xs text-brand-400 font-medium">{draftFilters.min_score || 0}+</span>
                        </div>

                        <div className="space-y-2 pt-3 border-t border-slate-800/80">
                          <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Kontaktdaten</p>
                          {([
                            ['has_email', 'Hat E-Mail'],
                            ['has_phone', 'Hat Telefon'],
                            ['has_website', 'Hat Website'],
                            ['has_linkedin', 'Hat LinkedIn'],
                          ] as const).map(([key, label]) => (
                            <label key={key} className="flex items-center gap-2.5 text-sm cursor-pointer hover:text-slate-200 transition-colors">
                              <input
                                type="checkbox"
                                checked={draftFilters[key] === true}
                                onChange={e => updateDraftFilter(key, e.target.checked ? true : undefined)}
                                className="rounded border-slate-600 bg-slate-800 text-brand-500"
                              />
                              {label}
                            </label>
                          ))}
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Quelle</label>
                          <select
                            className="input"
                            value={draftFilters.source || ''}
                            onChange={e => updateDraftFilter('source', e.target.value || undefined)}
                          >
                            <option value="">Alle</option>
                            {Object.entries(LEAD_SOURCE_LABELS).map(([k, v]) => (
                              <option key={k} value={k}>{v}</option>
                            ))}
                          </select>
                        </div>

                        <div>
                          <label className="text-xs text-slate-400 mb-1.5 block uppercase tracking-wider">Status</label>
                          <select
                            className="input"
                            value={draftFilters.status || ''}
                            onChange={e => updateDraftFilter('status', e.target.value || undefined)}
                          >
                            <option value="">Alle (Sammelliste)</option>
                            <option value="new">Neu</option>
                            <option value="do_not_contact">Nicht kontaktieren</option>
                          </select>
                        </div>

                        <button
                          onClick={applyFilters}
                          disabled={loading}
                          className="btn-primary w-full flex items-center justify-center gap-2 mt-4"
                        >
                          <Search className="w-4 h-4" />
                          {loading ? 'Suche läuft...' : 'Filter anwenden'}
                        </button>
                        <button
                          type="button"
                          className="btn-secondary w-full text-xs mt-2"
                          onClick={async () => {
                            try {
                              const res = await api.cleanupDuplicateLeads()
                              setCollectMessage(
                                res.removed > 0
                                  ? `${res.removed} Duplikat(e) entfernt · ${res.kept} eindeutige E-Mail(s) behalten.`
                                  : 'Keine E-Mail-Duplikate gefunden.',
                              )
                              void loadData()
                              void loadStats()
                            } catch (e: unknown) {
                              setCollectMessage(
                                `Bereinigung: ${e instanceof Error ? e.message : 'Fehler'}`,
                              )
                            }
                          }}
                        >
                          E-Mail-Duplikate bereinigen
                        </button>
                        <p className="text-[10px] text-slate-600 mt-1.5 leading-relaxed">
                          Duplikate werden beim Import übersprungen. In der Liste siehst du pro E-Mail nur den ältesten Lead.
                        </p>
                      </div>
                    </div>

                    {stats && Object.keys(stats.by_bundesland).length > 0 && (
                      <div className="fancy-card p-5">
                        <h3 className="font-semibold text-sm mb-4 flex items-center gap-2">
                          <MapPin className="w-4 h-4 text-brand-400" /> Top Bundesländer
                        </h3>
                        <div className="space-y-2.5">
                          {Object.entries(stats.by_bundesland).slice(0, 8).map(([bl, count]) => (
                            <div key={bl} className="flex items-center gap-2">
                              <span className="text-xs text-slate-400 w-36 truncate">{bl}</span>
                              <div className="flex-1 bg-slate-800/80 rounded-full h-2">
                                <div
                                  className="progress-bar flex-1"
                                  style={{ width: `${(count / stats.total_leads) * 100}%` }}
                                />
                              </div>
                              <span className="text-xs text-slate-500 w-6 text-right font-medium">{count}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </aside>
                )}

                {/* Leads Table */}
                <main className="flex-1 min-w-0">
                  {activeGroupName && (
                    <LeadGroupActiveBar groupName={activeGroupName} onClear={() => selectLeadGroup(null)} />
                  )}

                  {groupActionMsg && (
                    <div
                      className={`mb-3 px-4 py-2.5 rounded-xl text-sm border ${
                        groupActionMsg.startsWith('Fehler')
                          ? 'border-red-500/30 bg-red-500/10 text-red-200'
                          : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                      }`}
                    >
                      {groupActionMsg}
                      <button
                        type="button"
                        className="ml-3 text-xs opacity-60 hover:opacity-100"
                        onClick={() => setGroupActionMsg('')}
                      >
                        Schließen
                      </button>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <p className="text-sm text-slate-400">
                      <span className="text-white font-semibold">
                        {loading ? '…' : total.toLocaleString('de-DE')}
                      </span>
                      {loading ? ' Leads werden geladen…' : activeGroupId ? ` Leads in „${activeGroupName}“` : ' Leads gefunden'}
                      {checkedLeadIds.size > 0 && (
                        <span className="text-brand-300 ml-2 tabular-nums">
                          · {checkedLeadIds.size.toLocaleString('de-DE')} ausgewählt
                          {total > 0 && (
                            <span className="text-slate-500">
                              {' '}
                              / {total.toLocaleString('de-DE')}
                              {activeGroupId ? ' im Ordner' : ''}
                            </span>
                          )}
                        </span>
                      )}
                    </p>
                    <div className="flex flex-wrap items-center gap-2">
                      {(checkedLeadIds.size > 0 || openNewGroupModal) && (
                        <LeadGroupTransferMenu
                          selectedCount={checkedLeadIds.size}
                          groups={leadGroups}
                          onAddToExisting={transferToGroup}
                          onCreateNew={createGroupByName}
                          openNewGroupModal={openNewGroupModal}
                          onNewGroupModalOpened={() => setOpenNewGroupModal(false)}
                        />
                      )}
                      {activeGroupId && (
                        <button type="button" className="btn-secondary text-xs" onClick={syncActiveGroupFilter}>
                          Filter → Gruppe
                        </button>
                      )}
                      <div className="leads-toolbar" role="group" aria-label="Leads-Aktionen">
                        <button
                          type="button"
                          onClick={() => setShowFilters(!showFilters)}
                          className={`leads-toolbar-btn ${showFilters ? 'leads-toolbar-btn--active' : ''}`}
                          title={showFilters ? 'Filter ausblenden' : 'Filter einblenden'}
                          aria-label={showFilters ? 'Filter ausblenden' : 'Filter einblenden'}
                          aria-pressed={showFilters}
                        >
                          {showFilters ? (
                            <PanelLeftClose className="w-4 h-4" strokeWidth={1.75} />
                          ) : (
                            <PanelLeft className="w-4 h-4" strokeWidth={1.75} />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => setShowImportModal(true)}
                          className="leads-toolbar-btn"
                          title="Leads aus CSV oder Excel importieren"
                          aria-label="Leads importieren"
                        >
                          <Upload className="w-4 h-4" strokeWidth={1.75} />
                        </button>
                        <button
                          type="button"
                          onClick={() => setShowExportModal(true)}
                          disabled={checkedLeadIds.size === 0}
                          className="leads-toolbar-btn"
                          title={
                            checkedLeadIds.size > 0
                              ? `${checkedLeadIds.size} ausgewählte Leads exportieren`
                              : 'Leads auswählen zum Exportieren'
                          }
                          aria-label={
                            checkedLeadIds.size > 0
                              ? `${checkedLeadIds.size} ausgewählte Leads exportieren`
                              : 'Export — Leads auswählen'
                          }
                        >
                          <Download className="w-4 h-4" strokeWidth={1.75} />
                        </button>
                        {canDeleteLeads && <button
                          type="button"
                          onClick={() => void deleteSelectedLeads()}
                          disabled={checkedLeadIds.size === 0}
                          className="leads-toolbar-btn text-red-300/90 hover:text-red-200 disabled:opacity-40"
                          title={
                            checkedLeadIds.size > 0
                              ? `${checkedLeadIds.size} ausgewählte Leads löschen`
                              : 'Leads auswählen zum Löschen'
                          }
                          aria-label={
                            checkedLeadIds.size > 0
                              ? `${checkedLeadIds.size} ausgewählte Leads löschen`
                              : 'Löschen — Leads auswählen'
                          }
                        >
                          <Trash2 className="w-4 h-4" strokeWidth={1.75} />
                        </button>}
                        <button
                          type="button"
                          onClick={() => {
                            void loadData()
                            void loadStats()
                          }}
                          className="leads-toolbar-btn"
                          title="Aktualisieren"
                          aria-label="Leads aktualisieren"
                        >
                          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} strokeWidth={1.75} />
                        </button>
                      </div>
                    </div>
                  </div>

                  <LeadSelectionStatus
                    selectedCount={checkedLeadIds.size}
                    totalInScope={total}
                    scopeLabel={selectionScopeLabel}
                    isGroupScope={Boolean(activeGroupId)}
                    selectionCapped={selectionCapped}
                    onClearSelection={clearLeadSelection}
                  />

                  <div
                    className={`fancy-table-wrap transition-opacity duration-200 ${
                      leadsRefreshing ? 'opacity-55 pointer-events-none' : ''
                    }`}
                  >
                    {leadsRefreshing && leads.length > 0 && (
                      <div className="px-5 py-2 text-xs text-brand-300/90 flex items-center gap-2 border-b border-slate-800/60">
                        <RefreshCw className="w-3.5 h-3.5 animate-spin shrink-0" />
                        Liste wird aktualisiert…
                      </div>
                    )}
                    <div className="overflow-x-auto">
                      <table className="fancy-table w-full text-sm">
                        <thead>
                          <tr>
                            <th className="px-3 py-3.5 align-top">
                              <LeadTableSelectHeader
                                pageCount={leads.length}
                                totalInScope={total}
                                pageFullySelected={pageFullySelected}
                                pagePartiallySelected={pagePartiallySelected}
                                allInScopeSelected={allInScopeSelected}
                                selectAllLoading={selectAllLoading}
                                onTogglePage={toggleAllPageLeads}
                                onSelectAllInScope={selectAllInScope}
                              />
                            </th>
                            <th className="px-5 py-3.5 font-medium">Score</th>
                            <th className="px-5 py-3.5 font-medium">Unternehmen</th>
                            <th className="px-5 py-3.5 font-medium">Kontakt</th>
                            <th className="px-5 py-3.5 font-medium">Standort</th>
                            <th className="px-5 py-3.5 font-medium">Branche</th>
                            <th className="px-5 py-3.5 font-medium">Quelle</th>
                            <th className="px-5 py-3.5 font-medium">Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {leads.map(lead => (
                            <tr
                              key={lead.id}
                              onClick={() => setSelectedLead(lead)}
                              className={checkedLeadIds.has(lead.id) ? 'bg-brand-500/5' : undefined}
                            >
                              <td className="px-3 py-3.5" onClick={e => e.stopPropagation()}>
                                <input
                                  type="checkbox"
                                  className="rounded border-slate-600 bg-slate-800 text-brand-500"
                                  checked={checkedLeadIds.has(lead.id)}
                                  onChange={() => toggleLeadCheck(lead.id)}
                                />
                              </td>
                              <td className="px-5 py-3.5"><ScoreBadge score={lead.lead_score} /></td>
                              <td className="px-5 py-3.5">
                                <div className="font-medium text-slate-100">{lead.company_name}</div>
                                {lead.legal_form && <div className="text-xs text-slate-500">{lead.legal_form}</div>}
                                {lead.geschaeftsfuehrer && (
                                  <div className="text-xs text-slate-500">GF: {lead.geschaeftsfuehrer}</div>
                                )}
                              </td>
                              <td className="px-5 py-3.5">
                                <div className="space-y-1">
                                  {lead.email && (
                                    <div className="flex items-center gap-1.5 text-xs">
                                      <Mail className="w-3 h-3 text-slate-500" />
                                      <span className="text-brand-300">{lead.email}</span>
                                    </div>
                                  )}
                                  {lead.phone && (
                                    <div className="flex items-center gap-1.5 text-xs text-slate-400">
                                      <Phone className="w-3 h-3" /> {lead.phone}
                                    </div>
                                  )}
                                  {lead.linkedin_url && (
                                    <div className="flex items-center gap-1.5 text-xs text-brand-400">
                                      <Linkedin className="w-3 h-3" /> LinkedIn
                                    </div>
                                  )}
                                </div>
                              </td>
                              <td className="px-5 py-3.5 text-xs text-slate-400">
                                {[lead.postal_code, lead.city].filter(Boolean).join(' ')}
                                {lead.bundesland && <div className="text-slate-500">{lead.bundesland}</div>}
                              </td>
                              <td className="px-5 py-3.5 text-xs text-slate-400">{lead.industry || '–'}</td>
                              <td className="px-5 py-3.5">
                                <span className="badge bg-slate-800/80 text-slate-400 border border-slate-700/50">
                                  {leadSourceLabel(lead.source)}
                                </span>
                              </td>
                              <td className="px-5 py-3.5">
                                <span className={`badge ${STATUS_COLORS[lead.status] || ''}`}>
                                  {lead.status}
                                </span>
                              </td>
                            </tr>
                          ))}
                          {loading && leads.length === 0 && (
                            <tr>
                              <td colSpan={8} className="px-5 py-20 text-center text-slate-500">
                                <RefreshCw className="w-10 h-10 mx-auto mb-4 opacity-30 animate-spin" />
                                <p className="text-base">Leads werden geladen…</p>
                              </td>
                            </tr>
                          )}
                          {!loading && leads.length === 0 && (
                            <tr>
                              <td colSpan={8} className="px-5 py-20 text-center text-slate-500">
                                <Database className="w-12 h-12 mx-auto mb-4 opacity-20" />
                                <p className="text-base">Noch keine Leads vorhanden</p>
                                <p className="text-sm mt-1 text-slate-600">Starte einen Scan unter „Discover"</p>
                                <button onClick={() => setTab('collect')} className="btn-primary mt-4 inline-flex items-center gap-2 text-sm">
                                  <ScanSearch className="w-4 h-4" /> Jetzt Leads entdecken
                                </button>
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>

                    {totalPages > 1 && (
                      <div className="flex items-center justify-between px-5 py-4 border-t border-slate-800/80 bg-slate-900/30">
                        <button
                          disabled={filters.page === 1}
                          onClick={() => setFilters(p => ({ ...p, page: (p.page || 1) - 1 }))}
                          className="btn-secondary text-sm disabled:opacity-30"
                        >
                          Zurück
                        </button>
                        <span className="text-sm text-slate-400">
                          Seite <span className="text-white font-medium">{filters.page}</span> von {totalPages}
                        </span>
                        <button
                          disabled={filters.page === totalPages}
                          onClick={() => setFilters(p => ({ ...p, page: (p.page || 1) + 1 }))}
                          className="btn-secondary text-sm disabled:opacity-30"
                        >
                          Weiter
                        </button>
                      </div>
                    )}
                  </div>
                </main>
              </div>
            </div>
          </AppAbstractBackdrop>
        )}

        <TabPanel show={tab === 'collect'} mounted={visitedTabs.has('collect')} label="Discover wird geladen…">
          <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface discover-hub min-h-[calc(100vh-10rem)]">
          <div className="space-y-6 relative z-[1]">
            <div className="flex justify-center">
              <div className="glass-tabs inline-flex">
                {(['google_business', 'direct'] as const).map(mode => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setCollectMode(mode)}
                    className={`glass-tab ${collectMode === mode ? 'glass-tab-active' : 'glass-tab-inactive'}`}
                  >
                    {LEAD_CHANNEL_LABELS[mode]}
                  </button>
                ))}
              </div>
            </div>
            {collectMode === 'google_business' ? (
              <CollectWizard
                loading={collectLoading}
                onLaunch={handleCollectLaunch}
                onImportCsv={handleCsvUpload}
                jobs={jobs}
                onShowJobs={() => setTab('jobs')}
                onShowResults={job => {
                  if (discoverOpeningRef.current.has(job.id)) return
                  discoverOpeningRef.current.add(job.id)
                  void (async () => {
                    try {
                      const latestJob = await api.getJob(job.id)
                      const tags = Array.isArray(latestJob.config?.tags) ? latestJob.config.tags as string[] : []
                      const runTag = tags.find(tag => tag.startsWith('lf-discover-'))
                      const groups = await api.getLeadGroups()
                      let group = groups.find(g => g.saved_filter?._discover_job_id === job.id || (Array.isArray(g.saved_filter?.tags) && runTag && g.saved_filter.tags.includes(runTag)))
                      const resultIds = discoverResultIds(latestJob.config)
                      if (!group && resultIds !== null) {
                        group = await api.createLeadGroup({
                          name: `Suchlauf #${job.id}`,
                          lead_ids: resultIds,
                          saved_filter: { _discover_job_id: job.id, lead_ids: resultIds.length ? resultIds : [-1], exclude_archived: false, exclude_sales_pipeline: false, exclude_duplicates: false },
                        })
                      }
                      if (group) {
                        await linkDiscoverResults(api, group.id, latestJob.config)
                        await selectLeadGroup(group.id)
                        await loadLeadGroups()
                      } else {
                        setActiveGroupId(null)
                        setActiveGroupName(null)
                        const next = { ...baseListFilters(), ...(runTag ? { tags: [runTag] } : {}) }
                        setFilters(next)
                        setDraftFilters(next)
                        if (!runTag) setCollectMessage('Dieser ältere Suchlauf hat keinen eigenen Ergebnisordner. Gezeigt werden alle Leads im Workspace.')
                      }
                      setTab('leads')
                    } catch (error) {
                      setCollectMessage(`Ergebnisse konnten nicht geöffnet werden: ${error instanceof Error ? error.message : 'Bitte erneut versuchen.'}`)
                    } finally {
                      discoverOpeningRef.current.delete(job.id)
                    }
                  })()
                }}
              />
            ) : (
              <DirectCollect
                loading={collectLoading}
                onScanDomains={handleDirectScan}
                onImportCsv={handleCsvUpload}
              />
            )}
          </div>
          </AppAbstractBackdrop>
        </TabPanel>

        <TabPanel show={tab === 'campaigns'} mounted={visitedTabs.has('campaigns')} label="Outreach wird geladen…">
          <CampaignsHub />
        </TabPanel>

        <TabPanel show={tab === 'sales'} mounted={visitedTabs.has('sales')} label="Sales Hub wird geladen…">
          <SalesHub onSelectLead={setSelectedLead} />
        </TabPanel>

        {/* JOBS TAB */}
        {tab === 'jobs' && (
          <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface pulse-hub">
            <div>
              <PageHeader
                kicker="LeadFactory DE · Live Monitor"
                title={<>Dein <span className="keynote-accent">Pulse</span></>}
                subtitle="Verfolge Scraping-Läufe, Imports und E-Mail-Anreicherungen in Echtzeit"
              />

              <div className="fancy-table-wrap">
                <table className="fancy-table w-full text-sm">
                  <thead>
                    <tr>
                      <th className="px-5 py-3.5">ID</th>
                      <th className="px-5 py-3.5">Kampagne</th>
                      <th className="px-5 py-3.5">Status</th>
                      <th className="px-5 py-3.5">Fortschritt</th>
                      <th className="px-5 py-3.5">Ergebnisse</th>
                      <th className="px-5 py-3.5">Erstellt</th>
                      <th className="px-3 py-3.5 w-24" aria-label="Aktionen" />
                    </tr>
                  </thead>
                  <tbody>
                    {jobs.map(job => (
                      <tr key={job.id} className="hover:bg-brand-500/5">
                        <td className="px-5 py-3.5 font-mono text-slate-500">#{job.id}</td>
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2 min-w-0">
                            <Briefcase className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                            <div className="min-w-0">
                              <p className="font-medium text-slate-100 truncate" title={getJobDisplayName(job)}>
                                {getJobDisplayName(job)}
                              </p>
                              {getJobDisplaySubline(job) && (
                                <p className="text-xs text-slate-500 truncate mt-0.5">
                                  {getJobDisplaySubline(job)}
                                </p>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2">
                            <JobStatusIcon status={job.status} />
                            <span className="capitalize">{getJobStatusLabel(job)}</span>
                            {job.error_message && (
                              <span
                                className="text-xs text-amber-400/90 truncate max-w-[200px]"
                                title={job.error_message}
                              >
                                {job.error_message}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-5 py-3.5">
                          <JobProgress job={job} />
                        </td>
                        <td className="px-5 py-3.5 font-medium">
                          <span title={String(job.config?.message || job.config?.enrich_warning || '')}>
                            {getJobResultsLabel(job)}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-xs text-slate-500">
                          {new Date(job.created_at).toLocaleString('de-DE')}
                        </td>
                        <td className="px-3 py-3.5 text-right">
                          <div className="inline-flex items-center justify-end gap-0.5">
                            {canRestartJob(job) && (
                              <button
                                type="button"
                                onClick={() => handleRestartJob(job)}
                                disabled={restartingJobId === job.id}
                                className="p-1.5 rounded-lg text-slate-500 hover:text-brand-400 hover:bg-brand-500/10 transition-colors disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:text-slate-500 disabled:hover:bg-transparent"
                                title={job.status === 'pending' ? 'Ausstehenden Job abbrechen und neu starten' : getRestartJobTitle(job)}
                                aria-label={getRestartJobLabelForPending(job)}
                              >
                                <RotateCw className={`w-4 h-4 ${restartingJobId === job.id ? 'animate-spin' : ''}`} />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => handleDismissJob(job.id)}
                              disabled={job.status === 'running'}
                              className="p-1.5 rounded-lg text-slate-500 hover:text-red-400 hover:bg-red-500/10 transition-colors disabled:opacity-30 disabled:cursor-not-allowed disabled:hover:text-slate-500 disabled:hover:bg-transparent"
                              title={job.status === 'running' ? 'Laufender Job kann nicht entfernt werden' : 'Eintrag entfernen'}
                              aria-label="Eintrag entfernen"
                            >
                              <X className="w-4 h-4" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                    {jobs.length === 0 && (
                      <tr>
                        <td colSpan={7} className="px-5 py-20 text-center text-slate-500">
                          <RefreshCw className="w-12 h-12 mx-auto mb-4 opacity-20" />
                          <p className="text-base">Noch keine Aktivität</p>
                          <p className="text-sm mt-1 text-slate-600">Starte eine Datensammlung unter „Discover"</p>
                          <button onClick={() => setTab('collect')} className="btn-primary mt-4 inline-flex items-center gap-2 text-sm">
                            <ScanSearch className="w-4 h-4" /> Discover starten
                          </button>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </AppAbstractBackdrop>
        )}
      </div>

      {/* Lead Detail Modal */}
      {selectedLead && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-md z-50 flex items-center justify-center p-4"
          onClick={() => setSelectedLead(null)}>
          <div className="fancy-modal fancy-fade-in" onClick={e => e.stopPropagation()}>
            <div className="flex items-start justify-between mb-6">
              <div>
                <div className="keynote-kicker mb-1">
                  <Sparkles className="w-3.5 h-3.5" />
                  LeadFactory DE
                </div>
                <h2 className="text-2xl font-bold tracking-tight">{selectedLead.company_name}</h2>
                <div className="flex items-center gap-2 mt-2">
                  <ScoreBadge score={selectedLead.lead_score} />
                  <span className={`badge ${STATUS_COLORS[selectedLead.status]}`}>{selectedLead.status}</span>
                </div>
              </div>
              <button onClick={() => setSelectedLead(null)} className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500 hover:text-slate-300 transition-colors">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid md:grid-cols-2 gap-5">
              <div className="space-y-3">
                <p className="text-[10px] font-medium uppercase tracking-[0.14em] text-slate-500/90 px-0.5">Kontakt</p>
                <LeadMetaKeynote
                  lead={selectedLead}
                  leadId={selectedLead.id}
                  editable
                  extended
                  onLeadUpdated={updated => {
                    setSelectedLead(updated)
                    loadData()
                  }}
                />
                {selectedLead.linkedin_url && (
                  <a
                    href={selectedLead.linkedin_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 text-[13px] text-slate-400 hover:text-brand-200/90 px-1 transition-colors"
                  >
                    <Linkedin className="w-3.5 h-3.5 opacity-50" strokeWidth={1.75} />
                    LinkedIn-Profil
                  </a>
                )}
                {selectedLead.contact_name && (
                  <p className="text-[12px] text-slate-500/90 px-1">
                    <span className="text-slate-600">Ansprechpartner · </span>
                    {selectedLead.contact_name}
                    {selectedLead.contact_role ? ` (${selectedLead.contact_role})` : ''}
                  </p>
                )}
              </div>
              <div className="space-y-3">
                <p className="text-[10px] font-medium uppercase tracking-[0.14em] text-slate-500/90 px-0.5">Unternehmen</p>
                <div className="lead-meta-keynote">
                  {selectedLead.street && (
                    <div className="lead-meta-keynote-row">
                      <div className="lead-meta-keynote-label"><span>Adresse</span></div>
                      <div className="lead-meta-keynote-body">
                        <span className="lead-meta-keynote-value break-words">{selectedLead.street}</span>
                      </div>
                    </div>
                  )}
                  {(selectedLead.postal_code || selectedLead.city || selectedLead.bundesland) && (
                    <div className="lead-meta-keynote-row">
                      <div className="lead-meta-keynote-label"><span>Ort</span></div>
                      <div className="lead-meta-keynote-body">
                        <span className="lead-meta-keynote-value break-words">
                          {[selectedLead.postal_code, selectedLead.city, selectedLead.bundesland].filter(Boolean).join(' · ')}
                        </span>
                      </div>
                    </div>
                  )}
                  <LeadIndustryField
                    leadId={selectedLead.id}
                    industry={selectedLead.industry}
                    onLeadUpdated={updated => {
                      setSelectedLead(updated)
                      loadData()
                    }}
                  />
                  {selectedLead.handelsregister_number && (
                    <div className="lead-meta-keynote-row">
                      <div className="lead-meta-keynote-label"><span>HRB</span></div>
                      <div className="lead-meta-keynote-body">
                        <span className="lead-meta-keynote-value">{selectedLead.handelsregister_number}</span>
                      </div>
                    </div>
                  )}
                  {selectedLead.ust_id && (
                    <div className="lead-meta-keynote-row">
                      <div className="lead-meta-keynote-label"><span>USt-IdNr.</span></div>
                      <div className="lead-meta-keynote-body">
                        <span className="lead-meta-keynote-value">{selectedLead.ust_id}</span>
                      </div>
                    </div>
                  )}
                </div>
                {selectedLead.gdpr_legal_basis && (
                  <div className="text-xs text-slate-500 flex items-start gap-1.5 px-1 pt-1">
                    <Shield className="w-3.5 h-3.5 shrink-0 mt-0.5 text-brand-400/80" strokeWidth={1.75} />
                    {selectedLead.gdpr_legal_basis}
                  </div>
                )}
              </div>
            </div>

            <EmailPermissionEditor key={selectedLead.id} leadId={selectedLead.id} email={selectedLead.contact_email || selectedLead.email || ''} />
            <div className="fancy-card p-4 mt-6">
              <h4 className="text-xs font-semibold text-brand-400 uppercase tracking-wider mb-3">Historie</h4>
              <LeadTimeline leadId={selectedLead.id} refreshKey={timelineKey} />
            </div>

            <div className="flex flex-wrap gap-2 mt-6 pt-5 border-t border-slate-800/80">
              {(['qualified', 'contacted', 'do_not_contact'] as const).map(status => (
                <button
                  key={status}
                  onClick={async () => {
                    try {
                      const updated = await api.updateLead(selectedLead.id, { status })
                      const inSalesHub = ['qualified', 'contacted', 'waiting', 'converted'].includes(status)
                      if (inSalesHub) {
                        setSelectedLead(null)
                        setCollectMessage(
                          status === 'qualified'
                            ? 'Lead qualifiziert — jetzt im Sales-Hub (Pipeline).'
                            : 'Lead in Sales-Hub verschoben.',
                        )
                      } else {
                        setSelectedLead(updated)
                      }
                      setTimelineKey(k => k + 1)
                      loadData()
                    } catch (e: unknown) {
                      setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Status konnte nicht gespeichert werden'}`)
                    }
                  }}
                  className={`btn-secondary text-xs capitalize ${selectedLead.status === status ? 'ring-2 ring-brand-500 border-brand-500/50' : ''}`}
                >
                  {status.replace('_', ' ')}
                </button>
              ))}
              <button
                type="button"
                onClick={async () => {
                  try {
                    await api.updateLead(selectedLead.id, { status: 'rejected' })
                    setSelectedLead(null)
                    setTimelineKey(k => k + 1)
                    loadData()
                  } catch (e: unknown) {
                    setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Archivierung fehlgeschlagen'}`)
                  }
                }}
                className="btn-secondary text-xs text-red-300/90 hover:border-red-500/40"
              >
                Verloren (Archiv)
              </button>
              {canDeleteLeads && <button
                onClick={async () => {
                  if (!canDeleteLeads || !confirm('Lead endgültig löschen? Andere gespeicherte Dubletten bleiben erhalten und können danach sichtbar werden.')) return
                  try {
                    await api.deleteLead(selectedLead.id)
                    setSelectedLead(null)
                    loadData()
                  } catch (e: unknown) {
                    setCollectMessage(`Fehler: ${e instanceof Error ? e.message : 'Löschen fehlgeschlagen'}`)
                  }
                }}
                className="btn-secondary text-xs text-red-400 ml-auto hover:border-red-500/50"
              >
                Löschen
              </button>}
            </div>
          </div>
        </div>
      )}

      <LeadGroupDeleteModal
        group={groupToDelete}
        onClose={() => setGroupToDelete(null)}
        onConfirm={handleDeleteGroupConfirm}
      />

      <WorkspaceSettingsModal
        open={showSettings}
        onClose={() => setShowSettings(false)}
        onOwnerChange={owner => {
          setOwnerDisplayName(owner.display_name)
          setOwnerAvatarUrl(owner.avatar_url ?? null)
        }}
      />

      <LeadExportModal
        open={showExportModal}
        onClose={() => setShowExportModal(false)}
        selectedLeadIds={selectedLeadIdsArray}
        totalInScope={total}
        scopeLabel={selectionScopeLabel}
        isGroupScope={Boolean(activeGroupId)}
        selectionCapped={selectionCapped}
        selectedWithEmailOnPage={selectedWithEmailOnPage}
        onMessage={setCollectMessage}
      />

      <LeadImportModal
        open={showImportModal}
        onClose={() => setShowImportModal(false)}
        groups={leadGroups}
        postImportReview
        onJobStarted={() => void loadJobs()}
        onReview={ctx => {
          setImportReviewCtx(ctx)
          setImportReviewOpen(true)
        }}
        onMessage={setCollectMessage}
        onSuccess={() => {
          void loadData()
          void loadStats()
          void loadLeadGroups()
        }}
      />

      <LeadImportReviewModal
        open={importReviewOpen}
        context={importReviewCtx}
        onClose={() => {
          setImportReviewOpen(false)
          setImportReviewCtx(null)
        }}
        onDone={() => {
          void loadData()
          void loadStats()
          void loadLeadGroups()
        }}
      />
    </div>
  )
}
