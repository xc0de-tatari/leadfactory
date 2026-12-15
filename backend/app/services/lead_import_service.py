"""Intelligenter Lead-Import aus CSV/Excel mit Spalten-Mapping."""

from __future__ import annotations

import asyncio
import re
import uuid
from io import BytesIO, StringIO
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import DataSource, Lead, LeadStatus
from app.services.lead_dedup_service import (
    find_existing_lead_id,
    normalize_email,
    preload_tenant_dedup_cache,
    register_batch_key,
)
from app.services.lead_group_service import add_members, create_group
from app.services.lead_service import calculate_lead_score

MAX_IMPORT_ROWS = 50_000
MAX_IMPORT_FILE_BYTES = 50 * 1024 * 1024
IMPORT_BATCH_COMMIT = 500
SAMPLE_ROWS = 5

IMPORT_TARGETS = (
    "company_name",
    "contact_name",
    "phone",
    "email",
    "street",
    "city",
    "postal_code",
)

TARGET_ALIASES: Dict[str, List[str]] = {
    "company_name": [
        "company",
        "company_name",
        "unternehmen",
        "firma",
        "firmenname",
        "organization",
        "organisation",
        "business",
        "kunde",
        "account",
        "name",
    ],
    "contact_name": [
        "contact",
        "contact_name",
        "ansprechpartner",
        "kontakt",
        "kontaktperson",
        "person",
        "fullname",
        "full_name",
        "vorname_nachname",
    ],
    "phone": [
        "phone",
        "telefon",
        "tel",
        "mobile",
        "handy",
        "telefonnummer",
        "phone_number",
    ],
    "email": [
        "email",
        "e_mail",
        "e-mail",
        "mail",
        "email_address",
        "e_mail_adresse",
    ],
    "street": [
        "street",
        "straße",
        "strasse",
        "address",
        "adresse",
        "street_address",
        "anschrift",
    ],
    "city": [
        "city",
        "stadt",
        "ort",
        "location",
        "standort",
        "gemeinde",
    ],
    "postal_code": [
        "postal_code",
        "plz",
        "zip",
        "zipcode",
        "postcode",
        "postleitzahl",
    ],
}

def _norm_header(name: str) -> str:
    s = str(name).strip().lower()
    s = s.replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")
    s = re.sub(r"[^\w]+", "_", s)
    return s.strip("_")


def _read_dataframe(raw: bytes, filename: str) -> pd.DataFrame:
    lower = (filename or "").lower()
    if lower.endswith((".xlsx", ".xls")):
        df = pd.read_excel(BytesIO(raw), engine="openpyxl", dtype=str)
    else:
        for encoding in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                text = None
        if text is None:
            raise ValueError("Datei konnte nicht gelesen werden — bitte UTF-8 oder Excel (.xlsx).")
        sep = ";" if text.count(";") > text.count(",") else ","
        df = pd.read_csv(StringIO(text), sep=sep, dtype=str, on_bad_lines="skip")

    df = df.dropna(how="all")
    if df.empty:
        raise ValueError("Die Datei enthält keine Datenzeilen.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def suggest_column_mapping(columns: List[str]) -> Dict[str, Optional[str]]:
    """Heuristisches Mapping: Zielfeld -> Original-Spaltenname."""
    used: set[str] = set()
    result: Dict[str, Optional[str]] = {t: None for t in IMPORT_TARGETS}

    norm_to_col: Dict[str, str] = {}
    for col in columns:
        norm_to_col[_norm_header(col)] = col

    for target, aliases in TARGET_ALIASES.items():
        for alias in aliases:
            if alias in norm_to_col:
                col = norm_to_col[alias]
                if col not in used:
                    result[target] = col
                    used.add(col)
                break
        if result[target]:
            continue
        for norm, col in norm_to_col.items():
            if col in used:
                continue
            if any(a in norm or norm in a for a in aliases):
                result[target] = col
                used.add(col)
                break

    # "name" only for company if no contact column claimed it
    if not result["company_name"]:
        for key in ("name", "firma", "unternehmen"):
            if key in norm_to_col and norm_to_col[key] not in used:
                result["company_name"] = norm_to_col[key]
                used.add(norm_to_col[key])
                break

    # Vorname + Nachname → contact_name (virtual merge handled at row level)
    first = norm_to_col.get("first_name") or norm_to_col.get("vorname")
    last = norm_to_col.get("last_name") or norm_to_col.get("nachname")
    if first and last and not result["contact_name"]:
        result["contact_name"] = f"{first}|{last}"  # special composite marker

    return result


def build_preview(raw: bytes, filename: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    df = _read_dataframe(raw, filename)
    if len(df) > MAX_IMPORT_ROWS:
        raise ValueError(
            f"Maximal {MAX_IMPORT_ROWS:,} Zeilen pro Import — Datei hat {len(df):,}."
        )

    columns = list(df.columns)
    suggested = suggest_column_mapping(columns)

    sample: List[Dict[str, Optional[str]]] = []
    for _, row in df.head(SAMPLE_ROWS).iterrows():
        sample.append(
            {
                col: _cell_str(row[col])
                for col in columns
            }
        )

    return df, {
        "filename": filename or "import",
        "row_count": len(df),
        "columns": columns,
        "sample_rows": sample,
        "suggested_mapping": suggested,
    }


def _cell_str(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return None
    if s.endswith(".0") and s[:-2].isdigit():
        return s[:-2]
    return s


def _row_value(row: pd.Series, column: Optional[str]) -> Optional[str]:
    if not column:
        return None
    if "|" in column:
        parts = column.split("|")
        vals = []
        for part in parts:
            part = part.strip()
            if part in row.index:
                v = _cell_str(row[part])
                if v:
                    vals.append(v)
        return " ".join(vals).strip() or None
    if column not in row.index:
        return None
    return _cell_str(row[column])


def _extract_row(
    row: pd.Series,
    mapping: Dict[str, Optional[str]],
) -> Dict[str, Optional[str]]:
    data = {field: _row_value(row, mapping.get(field)) for field in IMPORT_TARGETS}
    if not data["company_name"]:
        fn = _row_value(row, mapping.get("first_name"))
        ln = _row_value(row, mapping.get("last_name"))
        if not fn and not ln:
            for col in row.index:
                n = _norm_header(col)
                if n in ("vorname", "first_name"):
                    fn = _cell_str(row[col])
                if n in ("nachname", "last_name"):
                    ln = _cell_str(row[col])
        if fn or ln:
            data["contact_name"] = data["contact_name"] or f"{fn or ''} {ln or ''}".strip()
    return data


ImportProgressHook = Callable[[int, int, Dict[str, int]], Awaitable[None]]


async def execute_import(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    df: pd.DataFrame,
    *,
    column_mapping: Dict[str, Optional[str]],
    status: LeadStatus,
    industry: Optional[str],
    destination: str,
    group_id: Optional[int],
    group_name: Optional[str],
    gdpr_legal_basis: str,
    defer_group_assignment: bool = False,
    progress_hook: Optional[ImportProgressHook] = None,
    progress_every: int = 25,
) -> Tuple[int, int, int, int, Optional[int], Optional[str], List[int]]:
    if not column_mapping.get("company_name"):
        raise ValueError("Unternehmensname muss einer Spalte zugeordnet sein.")

    industry_val = (industry or "").strip() or None
    imported = 0
    skipped = 0
    duplicates_skipped = 0
    invalid_email_skipped = 0
    new_lead_ids: List[int] = []
    batch_seen: set[str] = set()
    total_rows = len(df)
    row_index = 0
    pending_since_commit = 0

    async def _emit_progress(force: bool = False) -> None:
        if not progress_hook:
            return
        if not force and row_index % progress_every != 0 and row_index != total_rows:
            return
        await progress_hook(
            row_index,
            total_rows,
            {
                "imported": imported,
                "skipped": skipped,
                "duplicates_skipped": duplicates_skipped,
                "invalid_email_skipped": invalid_email_skipped,
            },
        )

    await _emit_progress(force=True)

    batch_cache: Dict[str, int] = await preload_tenant_dedup_cache(db, tenant_id)
    await _emit_progress(force=True)

    for _, row in df.iterrows():
        row_index += 1
        if row_index % 10 == 0:
            await asyncio.sleep(0)
        data = _extract_row(row, column_mapping)
        company = data.get("company_name")
        if not company:
            skipped += 1
            continue

        raw_email = data.get("email")
        if raw_email and not normalize_email(raw_email):
            invalid_email_skipped += 1
            data["email"] = None

        dup_id = await find_existing_lead_id(
            db,
            tenant_id,
            email=data.get("email"),
            website=data.get("website"),
            company_name=company,
            postal_code=data.get("postal_code"),
            cache=batch_cache,
            batch_seen=batch_seen,
        )
        if dup_id is not None:
            duplicates_skipped += 1
            continue

        lead = Lead(
            tenant_id=tenant_id,
            company_name=company[:500],
            contact_name=data.get("contact_name"),
            phone=data.get("phone"),
            email=normalize_email(data.get("email")),
            street=data.get("street"),
            city=data.get("city"),
            postal_code=(data.get("postal_code") or "")[:10] or None,
            industry=industry_val,
            source=DataSource.CSV_IMPORT,
            status=status,
            gdpr_legal_basis=gdpr_legal_basis,
            tags=[],
        )
        lead.lead_score = calculate_lead_score(lead)
        db.add(lead)
        await db.flush()
        register_batch_key(
            batch_seen,
            batch_cache,
            lead.id,
            email=lead.email,
            website=lead.website,
            company_name=lead.company_name,
            postal_code=lead.postal_code,
        )
        new_lead_ids.append(lead.id)
        imported += 1
        pending_since_commit += 1
        if pending_since_commit >= IMPORT_BATCH_COMMIT:
            await db.commit()
            pending_since_commit = 0

        await _emit_progress()

    await _emit_progress(force=True)

    out_group_id: Optional[int] = None
    out_group_name: Optional[str] = None

    if defer_group_assignment and destination != "all":
        await db.commit()
        return (
            imported,
            skipped,
            duplicates_skipped,
            invalid_email_skipped,
            None,
            None,
            new_lead_ids,
        )

    if destination == "new_group":
        name = (group_name or "").strip()
        if not name:
            raise ValueError("Bitte einen Namen für die neue Gruppe angeben.")
        group = await create_group(
            db,
            tenant_id,
            name=name,
            lead_ids=new_lead_ids,
        )
        out_group_id = group.id
        out_group_name = group.name
    elif destination == "existing_group":
        if not group_id:
            raise ValueError("Bitte eine Gruppe auswählen.")
        from app.services.lead_group_service import get_group

        grp = await get_group(db, group_id, tenant_id)
        if not grp:
            raise ValueError("Gruppe nicht gefunden.")
        await add_members(db, tenant_id, group_id, new_lead_ids)
        out_group_id = group_id
        out_group_name = grp.name
    else:
        await db.commit()

    return (
        imported,
        skipped,
        duplicates_skipped,
        invalid_email_skipped,
        out_group_id,
        out_group_name,
        new_lead_ids,
    )


async def execute_import_mapped_rows(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    rows: List[Dict[str, Optional[str]]],
    *,
    status: LeadStatus,
    industry: Optional[str],
    batch_cache: Dict[str, int],
    batch_seen: set[str],
) -> Tuple[int, int, int, int, List[int]]:
    """Chunk-Import: vorgeparste Zeilen (kein Datei-Upload)."""
    industry_val = (industry or "").strip() or None
    imported = 0
    skipped = 0
    duplicates_skipped = 0
    invalid_email_skipped = 0
    new_lead_ids: List[int] = []
    pending_since_commit = 0

    for i, data in enumerate(rows):
        if i % 10 == 0:
            await asyncio.sleep(0)
        company = (data.get("company_name") or "").strip()
        if not company:
            skipped += 1
            continue

        raw_email = data.get("email")
        if raw_email and not normalize_email(raw_email):
            invalid_email_skipped += 1
            data = {**data, "email": None}

        dup_id = await find_existing_lead_id(
            db,
            tenant_id,
            email=data.get("email"),
            website=data.get("website"),
            company_name=company,
            postal_code=data.get("postal_code"),
            cache=batch_cache,
            batch_seen=batch_seen,
        )
        if dup_id is not None:
            duplicates_skipped += 1
            continue

        lead = Lead(
            tenant_id=tenant_id,
            company_name=company[:500],
            contact_name=data.get("contact_name"),
            phone=data.get("phone"),
            email=normalize_email(data.get("email")),
            street=data.get("street"),
            city=data.get("city"),
            postal_code=(data.get("postal_code") or "")[:10] or None,
            industry=industry_val,
            source=DataSource.CSV_IMPORT,
            status=status,
            gdpr_legal_basis=(
                "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"
            ),
            tags=[],
        )
        lead.lead_score = calculate_lead_score(lead)
        db.add(lead)
        await db.flush()
        register_batch_key(
            batch_seen,
            batch_cache,
            lead.id,
            email=lead.email,
            website=lead.website,
            company_name=lead.company_name,
            postal_code=lead.postal_code,
        )
        new_lead_ids.append(lead.id)
        imported += 1
        pending_since_commit += 1
        if pending_since_commit >= IMPORT_BATCH_COMMIT:
            await db.commit()
            pending_since_commit = 0

    if pending_since_commit:
        await db.commit()

    return imported, skipped, duplicates_skipped, invalid_email_skipped, new_lead_ids


async def finalize_import_destination(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    new_lead_ids: List[int],
    *,
    destination: str,
    group_id: Optional[int],
    group_name: Optional[str],
    defer_group_assignment: bool,
) -> Tuple[Optional[int], Optional[str]]:
    if defer_group_assignment and destination != "all":
        return None, None

    if destination == "new_group":
        name = (group_name or "").strip()
        if not name:
            raise ValueError("Bitte einen Namen für die neue Gruppe angeben.")
        group = await create_group(db, tenant_id, name=name, lead_ids=new_lead_ids)
        return group.id, group.name

    if destination == "existing_group":
        if not group_id:
            raise ValueError("Bitte eine Gruppe auswählen.")
        from app.services.lead_group_service import get_group

        grp = await get_group(db, group_id, tenant_id)
        if not grp:
            raise ValueError("Gruppe nicht gefunden.")
        await add_members(db, tenant_id, group_id, new_lead_ids)
        return group_id, grp.name

    return None, None


def parse_file_for_execute(raw: bytes, filename: str) -> pd.DataFrame:
    df, _ = build_preview(raw, filename)
    return df
