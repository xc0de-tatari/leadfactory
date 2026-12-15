"""Verifizierte Versand-Domains pro Mandant."""

from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_domain import DomainVerificationStatus, EmailSendingDomain
from app.services.resend_client import (
    align_resend_domain_id,
    create_domain,
    refresh_domain_status,
    trigger_domain_verification,
)


def email_matches_verified_domain(email: str, domains: List[EmailSendingDomain]) -> bool:
    addr = email.strip().lower()
    if "@" not in addr:
        return False
    host = addr.split("@", 1)[1]
    verified = [
        d.domain.lower()
        for d in domains
        if d.status == DomainVerificationStatus.VERIFIED
    ]
    for domain in verified:
        if host == domain or host.endswith("." + domain):
            return True
    return False


async def list_domains(db: AsyncSession, tenant_id: uuid.UUID) -> List[EmailSendingDomain]:
    result = await db.execute(
        select(EmailSendingDomain)
        .where(EmailSendingDomain.tenant_id == tenant_id)
        .order_by(EmailSendingDomain.created_at.desc())
    )
    return list(result.scalars().all())


async def add_domain(
    db: AsyncSession, tenant_id: uuid.UUID, domain: str
) -> EmailSendingDomain:
    domain = domain.strip().lower().removeprefix("https://").removeprefix("http://")
    domain = domain.split("/")[0].strip()

    # Serialize claims of one domain across PostgreSQL workers before provider work.
    if db.bind.dialect.name == "postgresql":
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:domain))"), {"domain": "email-domain:" + domain})
    existing = await db.execute(
        select(EmailSendingDomain).where(func.lower(EmailSendingDomain.domain) == domain)
    )
    matches = list(existing.scalars().all())
    if any(row.tenant_id != tenant_id for row in matches) or len(matches) > 1:
        raise ValueError("Domain ist bereits zugeordnet und kann nicht für diesen Workspace übernommen werden")
    row = matches[0] if matches else None
    if row:
        if row.resend_domain_id and row.status != DomainVerificationStatus.VERIFIED:
            return await sync_domain(db, row.id, tenant_id) or row
        return row

    resend_id, records, status = await create_domain(domain)
    try:
        st = DomainVerificationStatus(status)
    except ValueError:
        st = DomainVerificationStatus.PENDING

    row = EmailSendingDomain(
        tenant_id=tenant_id,
        domain=domain,
        resend_domain_id=resend_id,
        status=st,
        dns_records=records,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    if row.resend_domain_id and row.status != DomainVerificationStatus.VERIFIED:
        try:
            await trigger_domain_verification(row.resend_domain_id)
            status, records = await refresh_domain_status(row.resend_domain_id)
            try:
                row.status = DomainVerificationStatus(status)
            except ValueError:
                row.status = DomainVerificationStatus.PENDING
            row.dns_records = records
            await db.commit()
            await db.refresh(row)
        except ValueError:
            pass

    return row


async def sync_domain(
    db: AsyncSession, domain_id: int, tenant_id: uuid.UUID
) -> Optional[EmailSendingDomain]:
    row = await db.get(EmailSendingDomain, domain_id)
    if not row or row.tenant_id != tenant_id or not row.resend_domain_id:
        return None

    resend_id, status, records = await align_resend_domain_id(row.domain, row.resend_domain_id)
    row.resend_domain_id = resend_id
    if status != "verified":
        await trigger_domain_verification(resend_id)
        status, records = await refresh_domain_status(resend_id)
    try:
        row.status = DomainVerificationStatus(status)
    except ValueError:
        row.status = DomainVerificationStatus.PENDING
    row.dns_records = records
    await db.commit()
    await db.refresh(row)
    return row
