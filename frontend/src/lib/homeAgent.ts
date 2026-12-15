export type HomeTaskCategory = 'discovery' | 'outreach' | 'sales' | 'pulse' | 'leads'

export interface HomeTaskInfo {
  id: string
  title: string
  description: string
  icon: string
  category: HomeTaskCategory
  estimated_minutes: number
}

export interface HomeContext {
  leads_total: number
  leads_with_email: number
  open_tasks: number
  overdue_tasks: number
  pipeline_waiting: number
  running_jobs: number
  active_campaigns: number
  unmatched_inbound: number
}

export interface HomeUpcomingItem {
  id: number
  kind: 'campaign' | 'job'
  title: string
  scheduled_at: string
  status: string
}

export interface HomeWeather {
  city: string
  temperature_c: number | null
  weather_label: string
  weather_code: number | null
}

export interface AgentStepField {
  key: string
  label: string
  input_type: 'text' | 'textarea' | 'number' | 'choice' | 'datetime'
  placeholder?: string | null
  choices?: string[] | null
  required: boolean
}

export interface AgentStepUI {
  type: 'message' | 'ask' | 'choice' | 'confirm' | 'result'
  prompt: string
  fields: AgentStepField[]
  choices: string[]
  hint?: string | null
}

export interface AgentSession {
  session_id: string
  task_id: string
  task_title: string
  status: 'active' | 'completed' | 'cancelled'
  step_index: number
  step_total: number
  ui: AgentStepUI
  slots: Record<string, unknown>
  navigate_to?: string | null
  result?: Record<string, unknown> | null
}

export type AppTab = 'home' | 'leads' | 'collect' | 'jobs' | 'sales' | 'campaigns'
