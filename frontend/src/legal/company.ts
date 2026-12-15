/**
 * Unternehmensangaben — Muster GmbH
 * ⚠️ Vorlage: Vor dem Betrieb eigene Unternehmensangaben (Impressum) eintragen.
 */
export const COMPANY = {
  legalName: 'Muster GmbH',
  brandShort: 'Muster GmbH',
  productName: 'LeadFactory',
  address: {
    building: 'Musterhaus',
    street: 'Musterstraße 1',
    zip: '12345',
    city: 'Musterstadt',
    country: 'Deutschland',
  },
  phone: '+49 000 0000000',
  email: 'hello@example.com',
  managingDirector: 'Max Mustermann',
  hrb: 'HRB 000000',
  registerCourt: 'Frankfurt am Main',
  taxOffice: 'Musterstadt',
  corporateSite: 'https://example.com',
  appSite: 'https://leadfactory.example',
} as const

export function companyAddressBlock(): string {
  const { building, street, zip, city, country } = COMPANY.address
  return `${COMPANY.legalName}\n${building}\n${street}\n${zip} ${city}\n${country}`
}

export function companyFooterLine(): string {
  const { street, zip, city } = COMPANY.address
  return `${COMPANY.legalName} · ${street}, ${zip} ${city} · ${COMPANY.email}`
}
