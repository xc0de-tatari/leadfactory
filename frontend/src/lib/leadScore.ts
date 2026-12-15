/** Spiegelt backend calculate_lead_score für Live-Vorschau im Formular. */
export function estimateLeadScore(input: {
  email?: string
  contact_email?: string
  phone?: string
  website?: string
  contact_name?: string
  geschaeftsfuehrer?: string
  street?: string
  postal_code?: string
  city?: string
  industry?: string
  employee_count?: number
}): number {
  let score = 0
  if (input.email) score += 25
  if (input.phone) score += 15
  if (input.website) score += 10
  if (input.contact_name) score += 10
  if (input.contact_email) score += 12
  if (input.geschaeftsfuehrer) score += 8
  if (input.street && input.postal_code && input.city) score += 10
  if (input.industry) score += 5
  const ec = input.employee_count
  if (ec != null) {
    if (ec >= 50) score += 10
    else if (ec >= 10) score += 7
    else if (ec >= 3) score += 4
  }
  return Math.min(score, 100)
}
