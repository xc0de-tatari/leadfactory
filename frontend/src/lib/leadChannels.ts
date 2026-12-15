export type LeadChannel = 'google_business' | 'direct'

export const LEAD_CHANNEL_LABELS: Record<LeadChannel, string> = {
  google_business: 'Google Business',
  direct: 'Direct',
}

export const GOOGLE_SOURCES = ['google_places']
export const DIRECT_SOURCES = ['impressum', 'csv_import', 'manual', 'linkedin_export']

export function channelForSource(source: string): LeadChannel {
  return GOOGLE_SOURCES.includes(source) ? 'google_business' : 'direct'
}
