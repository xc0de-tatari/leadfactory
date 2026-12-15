"""Lead-Deduplizierung & E-Mail-Validierung (Import, Liste, Bereinigung)."""

from __future__ import annotations

import asyncio
import re
import uuid
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = str(value).strip().lower()
    if not v or v in ("nan", "none", "null", "-"):
        return None
    if not _EMAIL_RE.match(v):
        return None
    try:
        checked = validate_email(v, check_deliverability=False)
        return checked.normalized.lower()
    except EmailNotValidError:
        return None


def normalize_website_host(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    raw = str(value).strip().lower()
    if not raw:
        return None
    if "://" not in raw:
        raw = f"https://{raw}"
    try:
        host = urlparse(raw).netloc.lower().removeprefix("www.")
        return host or None
    except Exception:
        return None


def normalize_company_key(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    s = re.sub(r"\s+", " ", str(value).strip().lower())
    s = re.sub(r"[^a-z0-9äöüß ]", "", s.replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss"))
    return s[:200] if len(s) >= 2 else None


def lead_match_keys(
    *,
    email: Optional[str] = None,
    contact_email: Optional[str] = None,
    website: Optional[str] = None,
    company_name: Optional[str] = None,
    postal_code: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """(email_key, website_key, company_location_key)"""
    email_key = normalize_email(email) or normalize_email(contact_email)
    web_key = None if email_key else normalize_website_host(website)
    company_key = None
    if not email_key and not web_key:
        cn = normalize_company_key(company_name)
        plz = (postal_code or "").strip()
        if cn and plz:
            company_key = f"{cn}|{plz}"
        elif cn:
            company_key = cn
    return email_key, web_key, company_key


async def preload_tenant_dedup_cache(
    db: AsyncSession,
    tenant_id: uuid.UUID,
) -> Dict[str, int]:
    """Lädt alle Duplikat-Schlüssel des Mandanten einmalig (Import ohne N×DB-Queries)."""
    cache: Dict[str, int] = {}
    result = await db.execute(
        select(
            Lead.id,
            Lead.email,
            Lead.contact_email,
            Lead.website,
            Lead.company_name,
            Lead.postal_code,
        ).where(Lead.tenant_id == tenant_id)
    )
    rows = result.all()
    for i, (lid, em, cem, web, cn, plz) in enumerate(rows, start=1):
        email_key, web_key, company_key = lead_match_keys(
            email=em,
            contact_email=cem,
            website=web,
            company_name=cn,
            postal_code=plz,
        )
        for key in (email_key, web_key, company_key):
            if key and key not in cache:
                cache[key] = int(lid)
        if i % 2000 == 0:
            await asyncio.sleep(0)
    return cache


async def find_existing_lead_id(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    email: Optional[str] = None,
    contact_email: Optional[str] = None,
    website: Optional[str] = None,
    company_name: Optional[str] = None,
    postal_code: Optional[str] = None,
    cache: Optional[Dict[str, int]] = None,
    batch_seen: Optional[Set[str]] = None,
) -> Optional[int]:
    """Liefert bestehende Lead-ID wenn Duplikat (DB oder gleiche Import-Datei)."""
    email_key, web_key, company_key = lead_match_keys(
        email=email,
        contact_email=contact_email,
        website=website,
        company_name=company_name,
        postal_code=postal_code,
    )
    for key in (email_key, web_key, company_key):
        if not key:
            continue
        if batch_seen is not None:
            if key in batch_seen:
                return -1
        if cache is not None and key in cache:
            return cache[key]

    if email_key:
        result = await db.execute(
            select(Lead.id)
            .where(
                Lead.tenant_id == tenant_id,
                or_(
                    func.lower(Lead.email) == email_key,
                    func.lower(Lead.contact_email) == email_key,
                ),
            )
            .order_by(Lead.id.asc())
            .limit(1)
        )
        found = result.scalar_one_or_none()
        if found:
            return int(found)

    if web_key:
        pattern = f"%{web_key}%"
        result = await db.execute(
            select(Lead.id)
            .where(
                Lead.tenant_id == tenant_id,
                Lead.website.isnot(None),
                func.lower(Lead.website).like(pattern),
            )
            .order_by(Lead.id.asc())
            .limit(1)
        )
        found = result.scalar_one_or_none()
        if found:
            return int(found)

    if company_key and "|" in company_key:
        cn, plz = company_key.split("|", 1)
        result = await db.execute(
            select(Lead.id)
            .where(
                Lead.tenant_id == tenant_id,
                Lead.postal_code == plz,
                func.lower(Lead.company_name).like(f"%{cn[:40]}%"),
            )
            .order_by(Lead.id.asc())
            .limit(1)
        )
        found = result.scalar_one_or_none()
        if found:
            return int(found)

    return None


def register_batch_key(
    batch_seen: Set[str],
    cache: Dict[str, int],
    lead_id: int,
    *,
    email: Optional[str] = None,
    contact_email: Optional[str] = None,
    website: Optional[str] = None,
    company_name: Optional[str] = None,
    postal_code: Optional[str] = None,
) -> None:
    email_key, web_key, company_key = lead_match_keys(
        email=email,
        contact_email=contact_email,
        website=website,
        company_name=company_name,
        postal_code=postal_code,
    )
    for key in (email_key, web_key, company_key):
        if key:
            batch_seen.add(key)
            cache[key] = lead_id


async def purge_duplicate_leads(
    db: AsyncSession,
    tenant_id: uuid.UUID,
) -> Dict[str, int]:
    """
    Entfernt neuere Duplikate (gleiche E-Mail), behält jeweils den ältesten Lead.
    """
    result = await db.execute(
        select(Lead.id, Lead.email, Lead.contact_email)
        .where(Lead.tenant_id == tenant_id)
        .order_by(Lead.id.asc())
    )
    rows = result.all()
    seen: Dict[str, int] = {}
    to_delete: List[int] = []
    for lid, em, cem in rows:
        key = normalize_email(em) or normalize_email(cem)
        if not key:
            continue
        if key in seen:
            to_delete.append(int(lid))
        else:
            seen[key] = int(lid)

    if not to_delete:
        await db.commit()
        return {"removed": 0, "kept": len(seen)}

    await db.execute(delete(Lead).where(Lead.id.in_(to_delete), Lead.tenant_id == tenant_id))
    await db.commit()
    return {"removed": len(to_delete), "kept": len(seen)}


async def purge_duplicate_leads_in_ids(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_ids: List[int],
) -> Dict[str, int]:
    """Entfernt jüngere Duplikate (gleiche E-Mail) nur innerhalb der angegebenen Lead-IDs."""
    if not lead_ids:
        await db.commit()
        return {"removed": 0, "kept": 0}

    result = await db.execute(
        select(Lead.id, Lead.email, Lead.contact_email)
        .where(Lead.tenant_id == tenant_id, Lead.id.in_(lead_ids))
        .order_by(Lead.id.asc())
    )
    rows = result.all()
    seen: Dict[str, int] = {}
    to_delete: List[int] = []
    for lid, em, cem in rows:
        key = normalize_email(em) or normalize_email(cem)
        if not key:
            continue
        if key in seen:
            to_delete.append(int(lid))
        else:
            seen[key] = int(lid)

    if not to_delete:
        await db.commit()
        return {"removed": 0, "kept": len(seen)}

    await db.execute(
        delete(Lead).where(Lead.id.in_(to_delete), Lead.tenant_id == tenant_id)
    )
    await db.commit()
    return {"removed": len(to_delete), "kept": len(seen)}
