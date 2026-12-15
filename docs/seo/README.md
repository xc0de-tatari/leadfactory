# Content-Seiten — LeadFactory (intern)

## Öffentlich

| Asset | Pfad | Beschreibung |
|-------|------|--------------|
| **Wissensbereich** | `/wissen` | Übersicht mit 4 Kategorien |
| **Branchen** | `/wissen/branchen` | Kuratierte Branchenübersicht |
| **Regionen** | `/wissen/regionen` | Bundesländer & Metropolen |
| **Lösungen** | `/wissen/loesungen` | Datenbank, E-Mail, Discover, Vertrieb |
| **Ratgeber** | `/wissen/ratgeber` | Neukundengewinnung in der Praxis |
| **700 Detailseiten** | `/leads/{slug}` | Informationsseiten mit FAQ, CTAs |
| **Sitemap** | `/seo/sitemap-leads.xml` | URLs für Google Search Console |

`/themen` leitet auf `/wissen` weiter (Legacy-URL).

## Intern (nicht öffentlich verlinkt)

| Asset | Pfad |
|-------|------|
| Alle Keywords | `docs/seo/keywords.csv` |
| Top 5.000 | `docs/seo/keywords-top5000.csv` |

## Neu generieren

```bash
cd backend
source venv/bin/activate
python scripts/generate_seo_keywords.py
```

Erzeugt:
- `docs/seo/keywords.csv` (~48k, intern)
- `docs/seo/keywords-top5000.csv` (intern)
- `frontend/public/seo/pages-top700.json`
- `frontend/public/seo/hubs.json`
- `frontend/public/seo/sitemap-leads.xml`

## Architektur

- **Landing Page** bleibt schlank — Inhalte über Wissensbereich und Detailseiten
- **Keine Keyword-Listen** auf der Website — nur redaktionelle Texte
- Jede Detailseite: Hero, 4 Informations-Karten, FAQ (JSON-LD), verwandte Links, CTA
- Google Search Console: `https://leadfactory.example/seo/sitemap-leads.xml`
