from __future__ import annotations

"""Impressum-Extraktor für deutsche Unternehmenswebsites."""

import re
from dataclasses import dataclass, field
from typing import Awaitable, Callable, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.scrapers.public_web import UnsafeWebTarget, fetch_public_html

PageFetcher = Callable[[str], Awaitable[Tuple[Optional[str], str]]]

IMPRESSUM_PATHS = [
    "/impressum", "/impressum/", "/impressum.html",
    "/de/impressum", "/de-de/impressum",
    "/legal/impressum", "/legal-notice", "/legal/imprint",
    "/kontakt/impressum", "/about/impressum", "/unternehmen/impressum",
    "/de-de/ueber-dsv/impressum",  # wird via Link-Suche gefunden
]

KONTAKT_PATHS = [
    "/kontakt", "/kontakt/", "/de/kontakt", "/de-de/kontakt",
    "/contact", "/contact/", "/de/contact",
]

LOCALE_PATHS = ["/de", "/de-de", "/de/", "/de-de/", "/germany", "/deutschland"]

LEGAL_FORMS = [
    "GmbH & Co. KG", "GmbH & Co.KG", "UG (haftungsbeschränkt)", "UG (haftungsbeschraenkt)",
    "e.K.", "e. K.", "GbR", "OHG", "KG", "AG", "SE", "GmbH", "UG", "PartG", "PartGmbB", "eG", "Stiftung",
]

BUNDESLAENDER = {
    "baden-württemberg": "Baden-Württemberg", "baden-wuerttemberg": "Baden-Württemberg",
    "bayern": "Bayern", "berlin": "Berlin", "brandenburg": "Brandenburg", "bremen": "Bremen",
    "hamburg": "Hamburg", "hessen": "Hessen", "mecklenburg-vorpommern": "Mecklenburg-Vorpommern",
    "niedersachsen": "Niedersachsen", "nordrhein-westfalen": "Nordrhein-Westfalen", "nrw": "Nordrhein-Westfalen",
    "rheinland-pfalz": "Rheinland-Pfalz", "saarland": "Saarland", "sachsen": "Sachsen",
    "sachsen-anhalt": "Sachsen-Anhalt", "schleswig-holstein": "Schleswig-Holstein",
    "thüringen": "Thüringen", "thueringen": "Thüringen",
}

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
IMPRESSUM_LINK_PATTERN = re.compile(r'href=["\']([^"\']*(?:impressum|imprint|legal-notice)[^"\']*)["\']', re.I)
PHONE_PATTERN = re.compile(r"(?:\+49|0049|0)\s*[\d\s\-/().]{6,20}\d")
PLZ_PATTERN = re.compile(r"\b(\d{5})\b")
HRB_PATTERN = re.compile(r"(HRB|HRA|GnR|PR|VR)\s*(\d+)", re.IGNORECASE)
UST_ID_PATTERN = re.compile(r"DE\s?\d{9}", re.IGNORECASE)
GF_PATTERN = re.compile(
    r"(?:Geschäftsführer(?:in)?|Geschaeftsfuehrer(?:in)?|Vertretungsberechtig(?:ter|te)|"
    r"Inhaber(?:in)?|Vorstand|CEO|Managing Director)[:\s]+([^\n\r,;]+)",
    re.IGNORECASE,
)

JUNK_EMAIL_DOMAINS = {"example.com", "sentry.io", "wixpress.com", "domain.com", "email.com"}


@dataclass
class ImpressumData:
    company_name: Optional[str] = None
    legal_form: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    bundesland: Optional[str] = None
    handelsregister_number: Optional[str] = None
    ust_id: Optional[str] = None
    geschaeftsfuehrer: Optional[str] = None
    impressum_url: Optional[str] = None
    raw_text: str = ""
    scrape_method: str = "httpx"
    errors: List[str] = field(default_factory=list)


def normalize_domain(domain: str) -> str:
    domain = domain.strip().lower()
    if domain.startswith("http"):
        domain = urlparse(domain).netloc
    return domain.removeprefix("www.")


def build_base_url(domain: str) -> str:
    return f"https://{normalize_domain(domain)}"


def _candidate_start_urls(website_or_domain: str) -> List[str]:
    """Generiert Start-URLs inkl. /de-de Pfade für internationale Firmenwebsites."""
    if website_or_domain.startswith("http"):
        parsed = urlparse(website_or_domain)
        host = parsed.netloc
        scheme = parsed.scheme or "https"
        path = parsed.path.rstrip("/") or ""
        urls = [
            website_or_domain.rstrip("/"),
            f"{scheme}://{host}",
            f"{scheme}://www.{host.replace('www.', '')}",
        ]
        if path and path not in ("", "/"):
            urls.append(f"{scheme}://{host}{path}")
        for locale in LOCALE_PATHS:
            urls.append(f"{scheme}://{host}{locale}".rstrip("/"))
            urls.append(f"{scheme}://www.{host.replace('www.', '')}{locale}".rstrip("/"))
    else:
        domain = normalize_domain(website_or_domain)
        urls = [
            f"https://{domain}",
            f"https://www.{domain}",
        ]
        for locale in LOCALE_PATHS:
            urls.append(f"https://{domain}{locale}".rstrip("/"))
            urls.append(f"https://www.{domain}{locale}".rstrip("/"))

    seen: set[str] = set()
    unique: List[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    return unique


async def fetch_page(client: httpx.AsyncClient, url: str) -> Tuple[Optional[str], str]:
    """Returns (html, final_url)."""
    try:
        return await fetch_public_html(
            client,
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; LeadFactory-DE/1.0; +https://leadfactory.de/bot)",
                "Accept-Language": "de-DE,de;q=0.9,en;q=0.5",
                "Accept": "text/html,application/xhtml+xml",
            },
        )
    except (httpx.HTTPError, UnsafeWebTarget):
        pass
    return None, url


def _find_impressum_links_in_html(html: str, base_url: str) -> List[str]:
    links: List[str] = []
    soup = BeautifulSoup(html, "lxml")
    for link in soup.find_all("a", href=True):
        href = link["href"]
        text = link.get_text(strip=True).lower()
        if any(kw in href.lower() for kw in ["impressum", "imprint", "legal-notice"]) or "impressum" in text:
            links.append(urljoin(base_url, href))

    for match in IMPRESSUM_LINK_PATTERN.findall(html):
        links.append(urljoin(base_url, match))

    seen: set[str] = set()
    unique: List[str] = []
    for link in links:
        if link not in seen:
            seen.add(link)
            unique.append(link)
    return unique


async def _try_impressum_at_base(client: httpx.AsyncClient, start_url: str) -> ImpressumData:
    async def fetch(url: str) -> Tuple[Optional[str], str]:
        return await fetch_page(client, url)

    data = await _try_impressum_with_fetch(fetch, start_url)
    data.scrape_method = "httpx"
    return data


async def _try_impressum_with_fetch(
    fetch: PageFetcher,
    start_url: str,
    *,
    max_impressum_links: int = 5,
    max_impressum_paths: int = len(IMPRESSUM_PATHS),
    max_kontakt_paths: int = len(KONTAKT_PATHS),
) -> ImpressumData:
    data = ImpressumData()
    homepage, final_url = await fetch(start_url)
    if not homepage:
        return data

    # mailto auf Homepage
    mailtos = _extract_mailto_emails(homepage)
    raw_emails = _extract_emails_from_html(homepage)
    all_emails = mailtos + raw_emails
    if all_emails:
        data.email = _pick_best_email(all_emails)

    # Impressum-Links suchen
    impressum_links = _find_impressum_links_in_html(homepage, final_url)
    for imp_link in impressum_links[:max_impressum_links]:
        imp_html, _ = await fetch(imp_link)
        if imp_html and _looks_like_impressum(imp_html):
            parsed = parse_impressum(imp_html, imp_link)
            data = _merge_data(data, parsed)
            if data.email:
                return data

    # Direkte Pfade probieren
    for path in IMPRESSUM_PATHS[:max_impressum_paths]:
        url = urljoin(final_url.rstrip("/") + "/", path.lstrip("/"))
        imp_html, _ = await fetch(url)
        if imp_html and _looks_like_impressum(imp_html):
            parsed = parse_impressum(imp_html, url)
            data = _merge_data(data, parsed)
            if data.email:
                return data

    # Kontaktseite
    if not data.email:
        for path in KONTAKT_PATHS[:max_kontakt_paths]:
            url = urljoin(final_url.rstrip("/") + "/", path.lstrip("/"))
            k_html, _ = await fetch(url)
            if k_html:
                parsed = parse_impressum(k_html, url)
                data = _merge_data(data, parsed)
                if data.email:
                    return data

    if data.email or data.phone or data.handelsregister_number:
        if not data.impressum_url:
            data.impressum_url = final_url
        return data

    return data


def _extract_emails_from_html(html: str) -> List[str]:
    emails = EMAIL_PATTERN.findall(html)
    return [
        e.lower() for e in emails
        if not any(j in e.lower() for j in JUNK_EMAIL_DOMAINS)
        and not e.endswith((".png", ".jpg", ".gif", ".webp", ".svg"))
    ]


def _extract_mailto_emails(html: str) -> List[str]:
    emails: List[str] = []
    for match in re.findall(r'mailto:([^"\'>\s?]+)', html, re.I):
        if EMAIL_PATTERN.match(match):
            emails.append(match.lower())
    return emails


def _merge_data(base: ImpressumData, extra: ImpressumData) -> ImpressumData:
    if extra.email and not base.email:
        base.email = extra.email
    if extra.phone and not base.phone:
        base.phone = extra.phone
    if extra.company_name and not base.company_name:
        base.company_name = extra.company_name
    if extra.legal_form and not base.legal_form:
        base.legal_form = extra.legal_form
    if extra.street and not base.street:
        base.street = extra.street
    if extra.postal_code and not base.postal_code:
        base.postal_code = extra.postal_code
    if extra.city and not base.city:
        base.city = extra.city
    if extra.bundesland and not base.bundesland:
        base.bundesland = extra.bundesland
    if extra.handelsregister_number and not base.handelsregister_number:
        base.handelsregister_number = extra.handelsregister_number
    if extra.ust_id and not base.ust_id:
        base.ust_id = extra.ust_id
    if extra.geschaeftsfuehrer and not base.geschaeftsfuehrer:
        base.geschaeftsfuehrer = extra.geschaeftsfuehrer
    if extra.impressum_url and not base.impressum_url:
        base.impressum_url = extra.impressum_url
    return base


def _looks_like_impressum(html: str) -> bool:
    text = BeautifulSoup(html, "lxml").get_text(" ", strip=True).lower()
    keywords = ["impressum", "angaben gemäß", "angaben gemaess", "verantwortlich", "handelsregister", "legal notice"]
    return sum(1 for kw in keywords if kw in text) >= 1


def parse_impressum(html: str, impressum_url: str) -> ImpressumData:
    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text("\n", strip=True)
    data = ImpressumData(impressum_url=impressum_url, raw_text=text[:5000])

    emails = _extract_emails_from_html(html)
    if emails:
        data.email = _pick_best_email(emails)

    phones = PHONE_PATTERN.findall(text)
    if phones:
        data.phone = _clean_phone(phones[0])

    plz_matches = PLZ_PATTERN.findall(text)
    if plz_matches:
        data.postal_code = plz_matches[0]

    hr_match = HRB_PATTERN.search(text)
    if hr_match:
        data.handelsregister_number = f"{hr_match.group(1).upper()} {hr_match.group(2)}"

    ust_match = UST_ID_PATTERN.search(text)
    if ust_match:
        data.ust_id = ust_match.group(0).upper().replace(" ", "")

    gf_match = GF_PATTERN.search(text)
    if gf_match:
        data.geschaeftsfuehrer = gf_match.group(1).strip()[:200]

    data.company_name, data.legal_form = _extract_company_name(text)
    data.street, data.city, data.bundesland = _extract_address(text, data.postal_code)
    return data


def _pick_best_email(emails: List[str]) -> str:
    priority = ["info@", "kontakt@", "contact@", "office@", "mail@", "hello@", "service@"]
    lower_emails = [e.lower() for e in emails]
    for prefix in priority:
        for email in lower_emails:
            if email.startswith(prefix):
                return email
    filtered = [
        e for e in lower_emails
        if not any(x in e for x in ["noreply", "datenschutz", "privacy", "example", "sentry"])
    ]
    return filtered[0] if filtered else lower_emails[0]


def _clean_phone(phone: str) -> str:
    return re.sub(r"\s+", " ", phone.strip())[:50]


def _extract_company_name(text: str) -> Tuple[Optional[str], Optional[str]]:
    for form in LEGAL_FORMS:
        pattern = rf"([^\n\r]{{3,80}}{re.escape(form)})"
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip(), form
    return None, None


def _extract_address(text: str, plz: Optional[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    street = city = bundesland = None
    if plz:
        plz_pattern = rf"([^\n\r]{{5,80}})\s*{plz}\s+([A-ZÄÖÜa-zäöüß\-]+(?:\s+[A-ZÄÖÜa-zäöüß\-]+)*)"
        match = re.search(plz_pattern, text)
        if match:
            street = match.group(1).strip()[-80:]
            city = match.group(2).strip().split("\n")[0][:100]
    text_lower = text.lower()
    for key, name in BUNDESLAENDER.items():
        if key in text_lower:
            bundesland = name
            break
    return street, city, bundesland


async def scrape_impressum(domain: str, client: httpx.AsyncClient | None = None) -> ImpressumData:
    return await scrape_website(build_base_url(domain), client)


async def scrape_website(
    website: str,
    client: httpx.AsyncClient | None = None,
    use_playwright_fallback: bool = True,
    playwright_only: bool = False,
) -> ImpressumData:
    """Kontakt-Extraktion: httpx zuerst, Playwright-Fallback für JS-Seiten."""
    if playwright_only and settings.playwright_enabled:
        result = await _scrape_with_playwright(website)
        result.scrape_method = "playwright"
        return result

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(follow_redirects=False, trust_env=False)

    try:
        best = ImpressumData(scrape_method="httpx")
        for start_url in _candidate_start_urls(website):
            result = await _try_impressum_at_base(client, start_url)
            if result.email:
                return result
            best = _merge_data(best, result)

        needs_browser = use_playwright_fallback and settings.playwright_enabled and not best.email
        if needs_browser:
            browser_result = await _scrape_with_playwright(website)
            merged = _merge_data(best, browser_result)
            merged.scrape_method = "playwright" if (browser_result.email or browser_result.phone) else "httpx+playwright"
            if merged.email or merged.phone:
                return merged
            best = merged

        if not best.email and not best.phone:
            domain = normalize_domain(website)
            if not best.errors:
                best.errors.append(f"Keine Kontaktdaten gefunden für {domain}")
        return best
    finally:
        if own_client:
            await client.aclose()


def _playwright_priority_urls(website: str) -> List[str]:
    """Wenige Start-URLs für schnellen Playwright-Scan."""
    if website.startswith("http"):
        parsed = urlparse(website)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        candidates = [website.rstrip("/"), origin]
        if parsed.path and parsed.path not in ("", "/"):
            candidates.insert(0, website.rstrip("/"))
        for locale in ("/de-de", "/de"):
            candidates.append(f"{origin}{locale}")
    else:
        domain = normalize_domain(website)
        candidates = [f"https://www.{domain}", f"https://{domain}", f"https://{domain}/de-de"]

    seen: set[str] = set()
    unique: List[str] = []
    for u in candidates:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    return unique[:4]


async def _scrape_with_playwright(website: str) -> ImpressumData:
    from app.scrapers.playwright_fetch import fetch_page_playwright

    async def fetch(url: str) -> Tuple[Optional[str], str]:
        return await fetch_page_playwright(url)

    best = ImpressumData(scrape_method="playwright")
    parsed = urlparse(website if website.startswith("http") else f"https://{website}")
    origin = f"{parsed.scheme}://{parsed.netloc}"

    for start_url in _playwright_priority_urls(website):
        result = await _try_impressum_with_fetch(
            fetch, start_url,
            max_impressum_links=2,
            max_impressum_paths=3,
            max_kontakt_paths=2,
        )
        result.scrape_method = "playwright"
        if result.email:
            return result
        best = _merge_data(best, result)

    if not best.email:
        for path in ("/impressum", "/de/impressum", "/kontakt"):
            url = urljoin(origin + "/", path.lstrip("/"))
            imp_html, final = await fetch(url)
            if imp_html and _looks_like_impressum(imp_html):
                parsed_page = parse_impressum(imp_html, final)
                best = _merge_data(best, parsed_page)
                if best.email:
                    best.scrape_method = "playwright"
                    return best

    return best
