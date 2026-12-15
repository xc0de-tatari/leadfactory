import { ArrowRight, Check, Gift, Sparkles } from 'lucide-react'
import { LANDING_PLANS, PRICING_COPY } from '../../landing/landingPricing'

function planCheckoutUrl(slug: string) {
  return `/app?plan=${encodeURIComponent(slug)}`
}

export default function LandingPricing() {
  return (
    <section id="preise" className="lp-section lp-pricing-section">
      <div className="lp-container">
        <div className="lp-section-head lp-pricing-head text-center mx-auto">
          <p className="lp-kicker justify-center">{PRICING_COPY.kicker}</p>
          <h2 className="lp-h2">
            {PRICING_COPY.title} <span className="keynote-accent">{PRICING_COPY.accent}</span>
          </h2>
          <p className="lp-lead mx-auto">{PRICING_COPY.lead}</p>
          <p className="text-sm text-slate-500 mt-4 max-w-lg mx-auto">{PRICING_COPY.compareNote}</p>
        </div>

        <ul className="lp-pricing-value-strip">
          {PRICING_COPY.valueProps.map(t => (
            <li key={t}>
              <Check className="w-4 h-4 text-brand-400 shrink-0" />
              {t}
            </li>
          ))}
        </ul>

        <div className="lp-pricing-grid">
          {LANDING_PLANS.map(plan => (
            <article
              key={plan.slug}
              className={`lp-price-card lp-price-card--tall fancy-card ${plan.featured ? 'lp-price-card--featured' : ''}`}
            >
              {plan.badge && <span className="lp-price-badge">{plan.badge}</span>}
              <p className="lp-price-tagline">{plan.tagline}</p>
              <h3 className="lp-price-name">{plan.label}</h3>
              <div className="lp-price-amount">
                <span className="lp-price-eur">{plan.priceEur}</span>
                <span className="lp-price-period">€ / Monat inkl. MwSt.</span>
              </div>
              <p className="lp-price-discover">
                <Sparkles className="w-4 h-4 inline-block mr-1 text-brand-400" />
                <strong>{plan.discover}</strong> Discover / Monat
              </p>
              <p className="lp-price-bonus">
                <Gift className="w-3.5 h-3.5 inline-block mr-1 text-amber-400/90" />
                +{plan.bonusDiscover} Bonus-Discover · +{plan.bonusMails.toLocaleString('de-DE')} Bonus-Mails bei Start
              </p>

              <div className="lp-price-pillars">
                <p className="lp-price-section-label">{PRICING_COPY.pillarsHeading}</p>
                {plan.pillars.map(p => (
                  <div key={p.title} className="lp-price-pillar">
                    <p className="lp-price-pillar-title">{p.title}</p>
                    <p className="lp-price-pillar-headline">{p.headline}</p>
                    <p className="lp-price-pillar-detail">{p.detail}</p>
                  </div>
                ))}
              </div>

              <div className="lp-price-platform">
                <p className="lp-price-section-label">{PRICING_COPY.platformHeading}</p>
                <ul className="lp-price-features">
                  {plan.platformFeatures.map(h => (
                    <li key={h}>
                      <Check className="w-3.5 h-3.5 text-brand-400 shrink-0 mt-0.5" />
                      {h}
                    </li>
                  ))}
                </ul>
              </div>

              <a
                href={planCheckoutUrl(plan.slug)}
                className={`w-full inline-flex items-center justify-center gap-2 text-sm mt-auto pt-6 font-medium ${
                  plan.featured ? 'btn-primary py-3' : 'btn-secondary py-2.5'
                }`}
              >
                {plan.cta}
                <ArrowRight className="w-4 h-4" />
              </a>
            </article>
          ))}
        </div>

        <p className="lp-pricing-footnote text-center">{PRICING_COPY.footnote}</p>
      </div>
    </section>
  )
}
