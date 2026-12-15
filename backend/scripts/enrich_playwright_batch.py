#!/usr/bin/env python3
"""Sequentieller Playwright-Enrich – isolierter Subprocess pro Lead."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.lead import Lead
from app.scrapers.impressum import ImpressumData
from app.services.job_runner import ENRICH_FIELD_KEYS, _merge_impressum
from app.services.lead_service import calculate_lead_score

PYTHON = sys.executable
BACKEND = Path(__file__).resolve().parents[1]


def _scrape_subprocess(website: str, timeout_sec: int) -> ImpressumData | None:
    try:
        proc = subprocess.run(
            [PYTHON, "-m", "app.scrapers.enrich_worker_cli", website],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            cwd=str(BACKEND),
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        raw = json.loads(proc.stdout.strip())
        if raw.get("error"):
            return None
        return ImpressumData(
            email=raw.get("email"),
            phone=raw.get("phone"),
            company_name=raw.get("company_name"),
            legal_form=raw.get("legal_form"),
            street=raw.get("street"),
            postal_code=raw.get("postal_code"),
            city=raw.get("city"),
            bundesland=raw.get("bundesland"),
            handelsregister_number=raw.get("handelsregister_number"),
            ust_id=raw.get("ust_id"),
            geschaeftsfuehrer=raw.get("geschaeftsfuehrer"),
            impressum_url=raw.get("impressum_url"),
            scrape_method=raw.get("scrape_method", "playwright"),
        )
    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return None


async def enrich_all(timeout_sec: int = 45) -> None:
    limit = int(os.environ.get("ENRICH_LIMIT", "0") or "0")
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Lead)
            .where(Lead.email.is_(None), Lead.website.isnot(None))
            .order_by(Lead.id)
        )
        leads = list(result.scalars().all())
    if limit > 0:
        leads = leads[:limit]

    total = len(leads)
    found = 0
    print(f"Playwright-Batch: {total} Leads · {timeout_sec}s/Lead", flush=True)

    for i, lead in enumerate(leads, 1):
        name = (lead.company_name or "?")[:40]
        data = _scrape_subprocess(lead.website or "", timeout_sec)
        if data is None:
            print(f"[{i}/{total}] – {name}", flush=True)
            continue

        async with AsyncSessionLocal() as db:
            row = await db.get(Lead, lead.id)
            if not row or row.email:
                continue
            got_email = _merge_impressum(row, data, ENRICH_FIELD_KEYS)
            if got_email:
                found += 1
            tags = list(row.tags or [])
            if "enrich-attempted" not in tags:
                tags.append("enrich-attempted")
            if got_email:
                if "impressum-enriched" not in tags:
                    tags.append("impressum-enriched")
                if "enrich-no-email" in tags:
                    tags.remove("enrich-no-email")
            row.tags = tags
            custom = dict(row.custom_fields or {})
            custom["scrape_method"] = data.scrape_method
            custom["enrich_status"] = "found_email" if got_email else "no_email"
            custom["playwright_batch"] = datetime.utcnow().isoformat()
            row.custom_fields = custom
            row.lead_score = calculate_lead_score(row)
            row.last_enriched_at = datetime.utcnow()
            await db.commit()

        status = f"✓ {data.email}" if data.email else "–"
        print(f"[{i}/{total}] {status} {name}", flush=True)

    async with AsyncSessionLocal() as db:
        with_email = (await db.execute(select(func.count(Lead.id)).where(Lead.email.isnot(None)))).scalar()
    print(f"\nFertig: +{found} neue · gesamt mit E-Mail: {with_email}", flush=True)


if __name__ == "__main__":
    import traceback

    try:
        asyncio.run(enrich_all())
    except Exception as exc:
        print(f"FATAL: {exc}", flush=True)
        traceback.print_exc()
        sys.exit(1)
