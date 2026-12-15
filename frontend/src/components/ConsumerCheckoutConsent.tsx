export const CONSUMER_TERMS_VERSION = '2026-10-04-v1'
export type ConsumerConsent = {
  terms_accepted: boolean
  immediate_delivery: boolean
  withdrawal_acknowledged: boolean
}
export const EMPTY_CONSUMER_CONSENT: ConsumerConsent = {
  terms_accepted: false, immediate_delivery: false, withdrawal_acknowledged: false,
}
export default function ConsumerCheckoutConsent({ value, onChange }: {
  value: ConsumerConsent; onChange: (next: ConsumerConsent) => void
}) {
  return <fieldset className="space-y-3 text-sm text-slate-300">
    <legend className="mb-2 font-semibold">Digitale Bereitstellung</legend>
    <label className="flex items-start gap-2"><input type="checkbox" checked={value.terms_accepted}
      onChange={e => onChange({ ...value, terms_accepted: e.target.checked })} />
      <span>Ich akzeptiere die <a href="/agb" target="_blank" rel="noreferrer" className="underline">Bedingungen für den Datenbankkauf</a> und habe die dortige Widerrufsbelehrung gelesen.</span></label>
    <label className="flex items-start gap-2"><input type="checkbox" checked={value.immediate_delivery}
      onChange={e => onChange({ ...value, immediate_delivery: e.target.checked })} />
      <span>Ich stimme ausdrücklich zu, dass vor Ablauf der Widerrufsfrist mit der Bereitstellung der digitalen Datenbank begonnen wird.</span></label>
    <label className="flex items-start gap-2"><input type="checkbox" checked={value.withdrawal_acknowledged}
      onChange={e => onChange({ ...value, withdrawal_acknowledged: e.target.checked })} />
      <span>Ich bestätige meine Kenntnis, dass ich durch diese Zustimmung mit Beginn der Vertragserfüllung mein Widerrufsrecht verliere, sofern mir die gesetzlich erforderliche Vertragsbestätigung zur Verfügung gestellt wurde.</span></label>
  </fieldset>
}
