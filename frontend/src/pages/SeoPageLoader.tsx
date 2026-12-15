import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import SeoPage from './SeoPage'
import SeoLayout from '../components/seo/SeoLayout'
import { getSeoPage } from '../seo/seoPages'
import type { SeoPageData } from '../seo/types'

type Props = { slug: string }

export default function SeoPageLoader({ slug }: Props) {
  const [page, setPage] = useState<SeoPageData | null | undefined>(undefined)
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    setFailed(false)
    setPage(undefined)
    void getSeoPage(slug).then(p => {
      if (!cancelled) setPage(p ?? null)
    }).catch(() => { if (!cancelled) setFailed(true) })
    return () => {
      cancelled = true
    }
  }, [slug, attempt])

  if (failed) return <SeoLayout><div role="alert" className="py-20 text-center">
    <h1 className="lp-h2 text-xl mb-4">Die Seite konnte nicht geladen werden</h1>
    <p className="text-slate-400 mb-6">Bitte prüfe deine Verbindung und versuche es erneut.</p>
    <button className="btn-primary" onClick={() => setAttempt(n => n + 1)}>Erneut versuchen</button>
  </div></SeoLayout>

  if (page === undefined) {
    return (
      <SeoLayout>
        <div className="flex flex-col items-center gap-3 py-20 text-slate-500">
          <Loader2 className="w-8 h-8 animate-spin text-brand-400" />
          <span className="text-sm">Seite wird geladen…</span>
        </div>
      </SeoLayout>
    )
  }

  if (!page) {
    return (
      <SeoLayout>
        <div className="py-20 text-center">
          <h1 className="lp-h2 text-xl mb-4">Seite nicht gefunden</h1>
          <a href="/wissen" className="btn-secondary inline-flex">Zum Wissensbereich</a>
        </div>
      </SeoLayout>
    )
  }

  return <SeoPage page={page} />
}
