"""Worker für Subprocess-Playwright-Enrich (picklable)."""
from __future__ import annotations


def scrape_website_dict(website: str) -> dict:
    import asyncio

    from app.scrapers.impressum import scrape_website

    data = asyncio.run(scrape_website(website, playwright_only=True))
    return {
        "email": data.email,
        "phone": data.phone,
        "company_name": data.company_name,
        "legal_form": data.legal_form,
        "street": data.street,
        "postal_code": data.postal_code,
        "city": data.city,
        "bundesland": data.bundesland,
        "handelsregister_number": data.handelsregister_number,
        "ust_id": data.ust_id,
        "geschaeftsfuehrer": data.geschaeftsfuehrer,
        "impressum_url": data.impressum_url,
        "scrape_method": data.scrape_method,
    }
