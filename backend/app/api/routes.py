import asyncio
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, Form
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import require_admin
from app.core.tenant import TenantContext, get_tenant_context, require_job, require_lead
from app.models.job import ScrapeJob
from app.models.lead import Lead, LeadStatus
from app.schemas.lead import (
    ArchiveBulkDeleteRequest,
    LeadBulkDeleteRequest,
    ExportCsvBody,
    ExportPrepareRequest,
    ExportPrepareResponse,
    GooglePlacesRequest,
    ImpressumScanRequest,
    EnrichEmailsRequest,
    JobResponse,
    LeadCreate,
    LeadFilter,
    LeadListResponse,
    LeadResponse,
    LeadUpdate,
    StatsResponse,
)
from app.schemas.lead_import import (
    LeadDuplicateCleanupResponse,
    LeadImportAnalyzeRequest,
    LeadImportAnalyzeResponse,
    LeadImportExecuteRequest,
    LeadImportExecuteResponse,
    LeadImportStartResponse,
    LeadImportStageResponse,
    LeadImportChunkRequest,
    LeadImportChunkResponse,
    LeadImportFinalizeRequest,
    LeadImportFinalizeResponse,
    LeadImportPreviewResponse,
    LeadImportReviewApplyRequest,
    LeadImportReviewApplyResponse,
)
from app.services.lead_dedup_service import find_existing_lead_id, normalize_email, purge_duplicate_leads
from app.services.lead_import_service import (
    MAX_IMPORT_FILE_BYTES,
    MAX_IMPORT_ROWS,
    build_preview,
    execute_import,
    execute_import_mapped_rows,
    finalize_import_destination,
    parse_file_for_execute,
)
from app.services.lead_import_session import (
    append_totals,
    batch_seen_set,
    create_session,
    delete_session,
    load_session,
    persist_batch_seen,
    save_session,
)
from app.services.lead_import_review_service import (
    analyze_import_batch,
    apply_review_action,
    finalize_import_group,
)
from app.services.lead_import_staging import (
    delete_staging_file,
    resolve_staging_token,
    stage_upload_file,
    write_staging_file,
)
from app.api.lead_helpers import lead_to_response
from app.api.lead_params import lead_filter_from_query
from app.services.job_runner import create_and_run_job
from app.services.lead_service import calculate_lead_score, get_filtered_leads, get_stats
from app.models.job import JobType

router = APIRouter(prefix="/api/leads", tags=["leads"])


@router.get("/meta/cities", response_model=List[str])
async def list_lead_cities(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Städte/Standorte aus der Datenbank (für Filter-Dropdown)."""
    result = await db.execute(
        select(Lead.city)
        .where(
            Lead.tenant_id == tenant.tenant_id,
            Lead.city.isnot(None),
            Lead.city != "",
        )
        .distinct()
        .order_by(Lead.city.asc())
    )
    return [row[0].strip() for row in result.all() if row[0] and row[0].strip()]


@router.get("/meta/tags", response_model=List[str])
async def list_lead_tags(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Distinct Lead-Tags (Ordner/Gruppen) für Kampagnen-Auswahl."""
    result = await db.execute(
        text(
            """
            SELECT DISTINCT elem AS tag
            FROM leads,
                 json_array_elements_text(COALESCE(tags::json, '[]'::json)) AS elem
            WHERE tenant_id = :tid
              AND elem IS NOT NULL
              AND trim(elem) <> ''
            ORDER BY tag
            """
        ),
        {"tid": str(tenant.tenant_id)},
    )
    return [row[0] for row in result.fetchall()]


@router.post("/import/stage", response_model=LeadImportStageResponse)
async def stage_lead_import(
    file: UploadFile = File(...),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Lädt Import-Datei einmal hoch und speichert sie temporär (Token für /import/start)."""
    del tenant
    filename = file.filename or "import.csv"
    token, size = await stage_upload_file(file, filename, max_bytes=MAX_IMPORT_FILE_BYTES)
    return LeadImportStageResponse(staging_token=token, filename=filename, size_bytes=size)


@router.post("/import/preview", response_model=LeadImportPreviewResponse)
async def preview_lead_import(
    file: UploadFile = File(...),
    tenant: TenantContext = Depends(get_tenant_context),
):
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Datei ist leer.")
    if len(raw) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(400, f"Datei ist zu groß (max. {MAX_IMPORT_FILE_BYTES // (1024 * 1024)} MB).")
    filename = file.filename or "import.csv"
    try:
        _, payload = await asyncio.to_thread(build_preview, raw, filename)
        _, staging_token = await asyncio.to_thread(write_staging_file, raw, filename)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return LeadImportPreviewResponse(**payload, staging_token=staging_token)


@router.post("/import/start", response_model=LeadImportStartResponse, status_code=202)
async def start_lead_import(
    payload: str = Form(...),
    file: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Startet Import als Background-Job — Ergebnis per GET /api/jobs/{job_id} abfragen."""
    try:
        body = LeadImportExecuteRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as e:
        raise HTTPException(400, "Ungültige Import-Konfiguration.") from e
    except Exception as e:
        raise HTTPException(422, "Ungültige Import-Konfiguration.") from e

    if not body.column_mapping.get("company_name"):
        raise HTTPException(400, "Unternehmensname muss einer Spalte zugeordnet sein.")

    staging_path: str
    filename: str
    row_count: int
    preview_filename: str

    if body.staging_token:
        try:
            staging_path = await asyncio.to_thread(resolve_staging_token, body.staging_token)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        if body.row_count is None:
            raise HTTPException(400, "Zeilenanzahl fehlt — bitte Vorschau erneut ausführen.")
        row_count = body.row_count
        filename = body.filename or "import.csv"
        preview_filename = filename
    elif file is not None:
        raw = await file.read()
        if not raw:
            raise HTTPException(400, "Datei ist leer.")
        if len(raw) > MAX_IMPORT_FILE_BYTES:
            raise HTTPException(400, f"Datei ist zu groß (max. {MAX_IMPORT_FILE_BYTES // (1024 * 1024)} MB).")
        filename = file.filename or "import.csv"
        if body.row_count is not None:
            row_count = body.row_count
            preview_filename = filename
        else:
            try:
                _, preview = await asyncio.to_thread(build_preview, raw, filename)
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            row_count = preview["row_count"]
            preview_filename = preview["filename"]
        staging_path, _ = await asyncio.to_thread(write_staging_file, raw, filename)
    else:
        raise HTTPException(400, "Import-Datei fehlt — bitte Vorschau erneut ausführen.")

    if row_count < 1:
        raise HTTPException(400, "Ungültige Zeilenanzahl.")
    if row_count > MAX_IMPORT_ROWS:
        raise HTTPException(400, f"Maximal {MAX_IMPORT_ROWS:,} Zeilen pro Import.")
    try:
        job = await create_and_run_job(
            db,
            JobType.LEAD_IMPORT,
            {
                "staging_path": staging_path,
                "filename": filename,
                "row_count": row_count,
                "column_mapping": body.column_mapping,
                "status": body.status.value if hasattr(body.status, "value") else str(body.status),
                "industry": body.industry,
                "destination": body.destination,
                "group_id": body.group_id,
                "group_name": body.group_name,
                "gdpr_legal_basis": body.gdpr_legal_basis,
                "defer_group_assignment": body.defer_group_assignment,
            },
            tenant.tenant_id,
        )
    except Exception:
        delete_staging_file(staging_path)
        raise
    return LeadImportStartResponse(
        job_id=job.id,
        status=job.status.value,
        row_count=row_count,
        filename=preview_filename,
    )


@router.post("/import/chunk", response_model=LeadImportChunkResponse)
async def import_lead_chunk(
    body: LeadImportChunkRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Chunk-Import ohne Datei-Upload — für große CSV-Listen aus dem Browser."""
    from app.models.lead import LeadStatus
    from app.services.lead_dedup_service import preload_tenant_dedup_cache

    if body.chunk_index >= body.total_chunks:
        raise HTTPException(400, "Ungültiger Chunk-Index.")

    if body.session_id:
        try:
            session = load_session(body.session_id, str(tenant.tenant_id))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        session_id = body.session_id
        meta = session.get("meta") or {}
    else:
        if not body.meta:
            raise HTTPException(400, "Import-Konfiguration fehlt.")
        if body.chunk_index != 0:
            raise HTTPException(400, "Erster Block braucht meta (ohne session_id).")
        if body.meta.row_count > MAX_IMPORT_ROWS:
            raise HTTPException(400, f"Maximal {MAX_IMPORT_ROWS:,} Zeilen pro Import.")
        meta = body.meta.model_dump(mode="json")
        session_id = create_session(str(tenant.tenant_id), meta)
        session = load_session(session_id, str(tenant.tenant_id))

    batch_seen = batch_seen_set(session)
    dedup_raw = session.get("dedup_cache")
    if isinstance(dedup_raw, dict):
        batch_cache = {str(k): int(v) for k, v in dedup_raw.items()}
    else:
        batch_cache = await preload_tenant_dedup_cache(db, tenant.tenant_id)

    status_raw = meta.get("status", "new")
    try:
        status = LeadStatus(status_raw)
    except ValueError:
        status = LeadStatus.NEW

    rows = [r.model_dump() for r in body.rows]
    imported, skipped, dup, invalid, new_ids = await execute_import_mapped_rows(
        db,
        tenant.tenant_id,
        rows,
        status=status,
        industry=meta.get("industry"),
        batch_cache=batch_cache,
        batch_seen=batch_seen,
    )

    persist_batch_seen(session, batch_seen)
    session["dedup_cache"] = batch_cache
    totals = append_totals(
        session,
        {
            "imported": imported,
            "skipped": skipped,
            "duplicates_skipped": dup,
            "invalid_email_skipped": invalid,
        },
        new_ids,
    )
    save_session(session_id, session)

    done = body.chunk_index + 1 >= body.total_chunks
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    group_deferred = False
    all_ids: List[int] = list(session.get("imported_lead_ids") or [])

    if done:
        destination = meta.get("destination", "all")
        defer = bool(meta.get("defer_group_assignment"))
        if defer and destination != "all":
            group_deferred = True
        else:
            try:
                group_id, group_name = await finalize_import_destination(
                    db,
                    tenant.tenant_id,
                    all_ids,
                    destination=destination,
                    group_id=meta.get("group_id"),
                    group_name=meta.get("group_name"),
                    defer_group_assignment=defer,
                )
            except ValueError as e:
                delete_session(session_id)
                raise HTTPException(400, str(e)) from e
        delete_session(session_id)

    return LeadImportChunkResponse(
        session_id=session_id,
        chunk_index=body.chunk_index,
        total_chunks=body.total_chunks,
        done=done,
        imported=int(totals.get("imported", 0)),
        skipped=int(totals.get("skipped", 0)),
        duplicates_skipped=int(totals.get("duplicates_skipped", 0)),
        invalid_email_skipped=int(totals.get("invalid_email_skipped", 0)),
        group_id=group_id,
        group_name=group_name,
        imported_lead_ids=all_ids if done else [],
        group_deferred=group_deferred,
    )


@router.post("/import/execute", response_model=LeadImportExecuteResponse)
async def execute_lead_import(
    file: UploadFile = File(...),
    payload: str = Form(...),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Datei ist leer.")
    if len(raw) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(400, f"Datei ist zu groß (max. {MAX_IMPORT_FILE_BYTES // (1024 * 1024)} MB).")
    try:
        body = LeadImportExecuteRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as e:
        raise HTTPException(400, "Ungültige Import-Konfiguration.") from e
    except Exception as e:
        raise HTTPException(422, "Ungültige Import-Konfiguration.") from e

    try:
        df = parse_file_for_execute(raw, file.filename or "import.csv")
        imported, skipped, dup_skip, invalid_email, gid, gname, lead_ids = await execute_import(
            db,
            tenant.tenant_id,
            df,
            column_mapping=body.column_mapping,
            status=body.status,
            industry=body.industry,
            destination=body.destination,
            group_id=body.group_id,
            group_name=body.group_name,
            gdpr_legal_basis=body.gdpr_legal_basis,
            defer_group_assignment=body.defer_group_assignment,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e

    deferred = body.defer_group_assignment and body.destination != "all"
    return LeadImportExecuteResponse(
        imported=imported,
        skipped=skipped,
        duplicates_skipped=dup_skip,
        invalid_email_skipped=invalid_email,
        group_id=gid,
        group_name=gname,
        imported_lead_ids=lead_ids,
        group_deferred=deferred,
    )


@router.post("/import/analyze-batch", response_model=LeadImportAnalyzeResponse)
async def analyze_lead_import_batch(
    body: LeadImportAnalyzeRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        payload = await analyze_import_batch(db, tenant.tenant_id, body.lead_ids)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return LeadImportAnalyzeResponse(**payload)


@router.post("/import/review/apply", response_model=LeadImportReviewApplyResponse)
async def apply_lead_import_review(
    body: LeadImportReviewApplyRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        result = await apply_review_action(
            db, tenant.tenant_id, body.lead_ids, body.action
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return LeadImportReviewApplyResponse(**result)


@router.post("/import/finalize", response_model=LeadImportFinalizeResponse)
async def finalize_lead_import(
    body: LeadImportFinalizeRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        gid, gname, count = await finalize_import_group(
            db,
            tenant.tenant_id,
            lead_ids=body.lead_ids,
            destination=body.destination,
            group_id=body.group_id,
            group_name=body.group_name,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return LeadImportFinalizeResponse(
        group_id=gid,
        group_name=gname,
        assigned_count=count,
    )


@router.post("/duplicates/cleanup", response_model=LeadDuplicateCleanupResponse)
async def cleanup_duplicate_leads(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Entfernt doppelte Leads (gleiche E-Mail) — behält jeweils den ältesten Datensatz."""
    result = await purge_duplicate_leads(db, tenant.tenant_id)
    return LeadDuplicateCleanupResponse(**result)


@router.get("", response_model=LeadListResponse)
async def list_leads(
    filters: LeadFilter = Depends(lead_filter_from_query),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    leads, total = await get_filtered_leads(db, filters, tenant.tenant_id)
    page_size = filters.page_size
    total_pages = (total + page_size - 1) // page_size if page_size else 0

    return LeadListResponse(
        items=[lead_to_response(l) for l in leads],
        total=total,
        page=filters.page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/stats", response_model=StatsResponse)
async def lead_stats(
    summary: bool = Query(
        False,
        description="Nur KPI-Karten (schnell) — ohne Branchen-/Bundesland-Aufschlüsselung",
    ),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.lead_service import get_stats, get_stats_summary

    if summary:
        stats = await get_stats_summary(db, tenant.tenant_id)
    else:
        stats = await get_stats(db, tenant.tenant_id)
    return StatsResponse(**stats)


@router.get("/archive", response_model=LeadListResponse)
async def list_archived_leads(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Verlorene Leads (Archiv) — nicht in der Haupt-Lead-Liste."""
    filters = LeadFilter(
        search=search,
        archive_only=True,
        exclude_archived=False,
        sort_by="archived_at",
        sort_order="desc",
        page=page,
        page_size=page_size,
    )
    leads, total = await get_filtered_leads(db, filters, tenant.tenant_id)
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return LeadListResponse(
        items=[lead_to_response(l) for l in leads],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/bulk-delete")
async def bulk_delete_leads(
    data: LeadBulkDeleteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    """Ausgewählte Leads endgültig löschen (max. 10.000 pro Anfrage)."""
    from app.services.audit_service import audit_from_request

    result = await db.execute(
        select(Lead).where(
            Lead.tenant_id == tenant.tenant_id,
            Lead.id.in_(data.lead_ids),
        )
    )
    rows = list(result.scalars().all())
    if not rows:
        raise HTTPException(404, "Keine Leads zum Löschen gefunden")
    deleted_ids = [r.id for r in rows]
    for lead in rows:
        await db.delete(lead)
    await audit_from_request(
        db,
        request,
        tenant,
        action="lead.bulk_delete",
        entity_type="lead",
        summary=f"{len(rows)} Lead(s) endgültig gelöscht",
        meta={"lead_ids": deleted_ids},
    )
    await db.commit()
    return {"deleted": len(rows)}


@router.post("/archive/delete")
async def delete_archived_leads(
    data: ArchiveBulkDeleteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    """Verlorene Leads endgültig löschen."""
    from app.services.audit_service import audit_from_request

    result = await db.execute(
        select(Lead).where(
            Lead.tenant_id == tenant.tenant_id,
            Lead.id.in_(data.lead_ids),
            Lead.status == LeadStatus.REJECTED,
        )
    )
    rows = list(result.scalars().all())
    if not rows:
        raise HTTPException(404, "Keine archivierten Leads gefunden")
    for lead in rows:
        await db.delete(lead)
    await audit_from_request(
        db,
        request,
        tenant,
        action="lead.archive_purge",
        entity_type="lead",
        summary=f"{len(rows)} archivierte Lead(s) endgültig gelöscht",
        meta={"lead_ids": [r.id for r in rows]},
    )
    await db.commit()
    return {"deleted": len(rows)}


@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, lead_id, tenant.tenant_id)
    return lead_to_response(lead)


@router.post("", response_model=LeadResponse, status_code=201)
async def create_lead(
    data: LeadCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    payload = data.model_dump()
    if "email_marketing_permission" in (payload.get("custom_fields") or {}):
        raise HTTPException(422, "E-Mail-Marketing-Nachweise bitte nach dem Anlegen über /api/email-permissions/{lead_id} dokumentieren")
    if payload.get("email"):
        payload["email"] = normalize_email(payload["email"])
    if payload.get("contact_email"):
        payload["contact_email"] = normalize_email(payload["contact_email"])
    dup = await find_existing_lead_id(
        db,
        tenant.tenant_id,
        email=payload.get("email"),
        contact_email=payload.get("contact_email"),
        website=payload.get("website"),
        company_name=payload.get("company_name"),
        postal_code=payload.get("postal_code"),
    )
    if dup and dup > 0:
        raise HTTPException(
            409,
            "Lead existiert bereits (gleiche E-Mail oder Domain).",
        )
    lead = Lead(**payload, tenant_id=tenant.tenant_id)
    lead.lead_score = calculate_lead_score(lead)
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    return lead_to_response(lead)


@router.get("/{lead_id}/timeline")
async def lead_timeline(
    lead_id: int,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.sales_activity import SalesActivity
    from app.schemas.sales_activity import SalesActivityResponse

    lead = await require_lead(db, lead_id, tenant.tenant_id)
    result = await db.execute(
        select(SalesActivity)
        .where(
            SalesActivity.lead_id == lead_id,
            SalesActivity.tenant_id == tenant.tenant_id,
        )
        .order_by(SalesActivity.occurred_at.desc())
        .limit(limit)
    )
    return [
        SalesActivityResponse(
            id=a.id,
            lead_id=a.lead_id,
            activity_type=a.activity_type.value,
            title=a.title,
            body=a.body,
            payload=a.payload or {},
            occurred_at=a.occurred_at,
            created_at=a.created_at,
            lead_company_name=lead.company_name,
        )
        for a in result.scalars().all()
    ]


@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: int,
    data: LeadUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.sales_activity import ActivityType
    from app.services.activity_service import log_activity

    lead = await require_lead(db, lead_id, tenant.tenant_id)
    old_status = lead.status.value if lead.status else None
    updates = data.model_dump(exclude_unset=True)
    if "custom_fields" in updates:
        # Serialize with the dedicated evidence endpoint before preserving its value.
        await db.refresh(lead, with_for_update=True)
        current_fields = dict(lead.custom_fields or {})
        incoming_fields = dict(updates["custom_fields"] or {})
        permission_key = "email_marketing_permission"
        if permission_key in incoming_fields and (
            permission_key not in current_fields
            or incoming_fields[permission_key] != current_fields[permission_key]
        ):
            raise HTTPException(422, "E-Mail-Marketing-Nachweise ausschließlich über /api/email-permissions/{lead_id} ändern oder widerrufen")
        if permission_key in current_fields:
            incoming_fields[permission_key] = current_fields[permission_key]
        updates["custom_fields"] = incoming_fields

    for key, value in updates.items():
        setattr(lead, key, value)

    if "status" in updates and updates["status"] is not None:
        from app.services.lead_archive_service import apply_status_archive_rules

        apply_status_archive_rules(lead, old_status)

    lead.lead_score = calculate_lead_score(lead)

    if "status" in updates and updates["status"] is not None:
        new_status = lead.status.value
        if new_status != old_status:
            await log_activity(
                db,
                tenant.tenant_id,
                lead_id,
                ActivityType.STAGE_CHANGED,
                f"Status: {old_status} → {new_status}",
                payload={"from": old_status, "to": new_status},
            )

    await db.commit()
    await db.refresh(lead)
    return lead_to_response(lead)


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(
    lead_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    from app.services.audit_service import audit_from_request

    lead = await require_lead(db, lead_id, tenant.tenant_id)
    name = lead.company_name
    await audit_from_request(
        db,
        request,
        tenant,
        action="lead.delete",
        entity_type="lead",
        entity_id=str(lead_id),
        summary=f"Lead gelöscht: {name}",
    )
    await db.delete(lead)
    await db.commit()


async def _csv_export_response(
    filters: LeadFilter,
    db: AsyncSession,
    tenant: TenantContext,
):
    from fastapi.responses import StreamingResponse

    from app.services.export_service import stream_csv, validate_export

    export_filters = filters.model_copy(update={"page": 1, "page_size": 500})
    max_rows = len(export_filters.lead_ids) if export_filters.lead_ids else None
    try:
        await validate_export(db, export_filters, tenant.tenant_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return StreamingResponse(
        stream_csv(db, export_filters, tenant.tenant_id, max_rows=max_rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=leadfactory_export.csv"},
    )


@router.post("/export/prepare", response_model=ExportPrepareResponse)
async def export_prepare(
    body: ExportPrepareRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.audit_service import audit_from_request
    from app.services.export_service import resolve_export_leads

    try:
        data = await resolve_export_leads(
            db,
            tenant.tenant_id,
            filters=body.filters,
            group_id=body.group_id,
            max_leads=body.max_leads,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    await audit_from_request(
        db,
        request,
        tenant,
        action="lead.export_prepare",
        entity_type="export",
        summary=f"Export vorbereitet: {data['export_count']} Lead(s)",
        meta={"total_matched": data["total_matched"], "group_id": body.group_id},
    )
    await db.commit()
    return ExportPrepareResponse(**data)


@router.get("/export/csv")
async def export_leads_csv_get(
    filters: LeadFilter = Depends(lead_filter_from_query),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return await _csv_export_response(filters, db, tenant)


@router.post("/export/csv")
async def export_leads_csv_post(
    body: ExportCsvBody,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return await _csv_export_response(body.filters, db, tenant)


@router.post("/export/xlsx")
async def export_leads_xlsx_post(
    body: ExportCsvBody,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from fastapi.responses import Response

    from app.services.export_service import build_xlsx

    if not body.filters.lead_ids:
        raise HTTPException(400, "Bitte Leads in der Tabelle auswählen.")
    export_filters = body.filters.model_copy(update={"page": 1, "page_size": 500})
    max_rows = len(export_filters.lead_ids)
    try:
        data = await build_xlsx(db, export_filters, tenant.tenant_id, max_rows=max_rows)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=leadfactory_export.xlsx"},
    )


jobs_router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@jobs_router.get("", response_model=list[JobResponse])
async def list_jobs(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.job_recovery import reconcile_pending_jobs, reconcile_stale_jobs

    await reconcile_stale_jobs(db, tenant.tenant_id)
    await reconcile_pending_jobs(db, tenant.tenant_id)
    result = await db.execute(
        select(ScrapeJob)
        .where(ScrapeJob.tenant_id == tenant.tenant_id)
        .order_by(ScrapeJob.created_at.desc())
        .limit(limit)
    )
    return [JobResponse.model_validate(j) for j in result.scalars().all()]


@jobs_router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    job = await require_job(db, job_id, tenant.tenant_id)
    return JobResponse.model_validate(job)


@jobs_router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.job import JobStatus

    job = await require_job(db, job_id, tenant.tenant_id)
    if job.status == JobStatus.RUNNING:
        raise HTTPException(409, "Laufende Jobs können nicht entfernt werden")
    await db.delete(job)
    await db.commit()


_RUNTIME_JOB_CONFIG_KEYS = frozenset({
    "discover", "discover_credit", "_worker_token", "error_code", "summary", "resume_enrich_only",
    "emails_found",
    "processed",
    "message",
    "enrich_warning",
    "playwright_hits",
    "pipeline",
    "pipeline_phase",
    "last_progress_at",
    "interrupted",
    "places_count",
    "places_found",
    "places_target",
    "websites_count",
    "enrich_total",
    "enrich_done",
    "max_results_requested",
    "resume_progress",
    "imported",
    "skipped",
    "duplicates_skipped",
    "invalid_email_skipped",
    "imported_lead_ids",
    "group_deferred",
    "import_result",
})


def _config_for_job_restart(job: ScrapeJob, *, retry: bool = False) -> dict:
    from app.models.job import JobStatus

    config = {
        k: v
        for k, v in (job.config or {}).items()
        if k not in _RUNTIME_JOB_CONFIG_KEYS
    }

    if job.job_type == JobType.BULK_ENRICH:
        if retry:
            config["retry"] = True
        elif job.status in (JobStatus.FAILED, JobStatus.CANCELLED) and job.progress < job.total:
            config["retry"] = False
        elif job.status == JobStatus.COMPLETED:
            message = str((job.config or {}).get("message", "")).lower()
            if "bereits durchsucht" in message or job.total == 0:
                config["retry"] = True

    if job.job_type == JobType.GOOGLE_PLACES and job.status in (
        JobStatus.FAILED,
        JobStatus.CANCELLED,
    ):
        if job.progress > 0 and job.progress < job.total:
            cfg = job.config or {}
            config["resume_enrich_only"] = True
            config["resume_progress"] = job.progress
            if cfg.get("places_count") is not None:
                config["places_count"] = cfg["places_count"]

    return config


@jobs_router.post("/{job_id}/restart", response_model=JobResponse, status_code=202)
async def restart_job(
    job_id: int,
    retry: bool = False,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.job import JobStatus

    job = await require_job(db, job_id, tenant.tenant_id)
    if job.status == JobStatus.RUNNING:
        raise HTTPException(409, "Laufender Job kann nicht neu gestartet werden")
    if job.job_type == JobType.CSV_IMPORT and not (job.config or {}).get("csv_content"):
        raise HTTPException(
            400,
            "CSV-Inhalt nicht mehr verfügbar – bitte Datei erneut hochladen",
        )

    if job.job_type == JobType.LEAD_IMPORT and not (job.config or {}).get("file_content_b64"):
        raise HTTPException(
            400,
            "Import-Datei nicht mehr verfügbar – bitte Datei erneut hochladen",
        )

    if job.job_type == JobType.BULK_ENRICH:
        running = await db.execute(
            select(ScrapeJob).where(
                ScrapeJob.tenant_id == tenant.tenant_id,
                ScrapeJob.job_type == JobType.BULK_ENRICH,
                ScrapeJob.status == JobStatus.RUNNING,
            )
        )
        if running.scalars().first():
            raise HTTPException(
                409,
                "Ein E-Mail-Nachlade-Job läuft bereits. Bitte warten oder Backend neu starten.",
            )

    if job.job_type == JobType.GOOGLE_PLACES and job.status in (JobStatus.FAILED, JobStatus.CANCELLED) and (job.config or {}).get('discover') and not ((job.config or {}).get('discover_credit') or {}).get('refunded'):
        from app.services.discover_service import resume_discover_job
        resumed = await resume_discover_job(db, job.id, tenant.tenant_id)
        return JobResponse.model_validate(resumed)

    config = _config_for_job_restart(job, retry=retry)
    if job.status == JobStatus.PENDING:
        # Persist interruption with the replacement job and credit reservation;
        # rejected billing must not destroy the customer's existing scheduled run.
        from datetime import datetime
        job.status = JobStatus.FAILED
        job.error_message = "Manuell neu gestartet — vorheriger Start war ausstehend."
        job.completed_at = datetime.utcnow()
        job.config = {**(job.config or {}), "interrupted": True}
    new_job = await create_and_run_job(db, job.job_type, config, tenant.tenant_id)
    return JobResponse.model_validate(new_job)


@jobs_router.post("/impressum-scan", response_model=JobResponse, status_code=202)
async def start_impressum_scan(
    data: ImpressumScanRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    job = await create_and_run_job(
        db,
        JobType.IMPRESSUM_SCAN,
        data.model_dump(),
        tenant.tenant_id,
    )
    return JobResponse.model_validate(job)


@jobs_router.get("/google-places/capabilities")
async def discover_capabilities(tenant: TenantContext = Depends(get_tenant_context)):
    from app.services.discover_service import DISCOVER_REQUEST_LIMIT, DISCOVER_PAGE_SIZE
    return {"configured": bool(settings.google_places_api_key.strip()), "max_industries": 10,
            "maximum_target": 60_000, "provider_request_limit": DISCOVER_REQUEST_LIMIT,
            "maximum_raw_results": DISCOVER_REQUEST_LIMIT * DISCOVER_PAGE_SIZE,
            "credit_cost": 1, "results_guaranteed": False}


@jobs_router.post("/google-places", response_model=JobResponse, status_code=202)
async def start_google_places(
    data: GooglePlacesRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    job = await create_and_run_job(
        db,
        JobType.GOOGLE_PLACES,
        data.model_dump(),
        tenant.tenant_id,
    )
    return JobResponse.model_validate(job)


@jobs_router.post("/enrich-emails", response_model=JobResponse, status_code=202)
async def start_enrich_emails(
    data: EnrichEmailsRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """E-Mails für bestehende Leads automatisch aus Impressum/Kontaktseiten nachladen."""
    from app.models.job import JobStatus

    running = await db.execute(
        select(ScrapeJob).where(
            ScrapeJob.tenant_id == tenant.tenant_id,
            ScrapeJob.job_type == JobType.BULK_ENRICH,
            ScrapeJob.status == JobStatus.RUNNING,
        )
    )
    if running.scalars().first():
        raise HTTPException(
            409,
            "Ein E-Mail-Nachlade-Job läuft bereits. Bitte warten oder Backend neu starten.",
        )

    job = await create_and_run_job(
        db,
        JobType.BULK_ENRICH,
        data.model_dump(),
        tenant.tenant_id,
    )
    return JobResponse.model_validate(job)


@jobs_router.post("/csv-import", response_model=JobResponse, status_code=202)
async def start_csv_import(
    file: UploadFile = File(...),
    source_type: str = Form("csv_import"),
    tags: str = Form(""),
    gdpr_legal_basis: str = Form("Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt"),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    raw = await file.read()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            400,
            "CSV konnte nicht gelesen werden — bitte UTF-8 speichern.",
        )
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    job = await create_and_run_job(
        db,
        JobType.CSV_IMPORT,
        {
            "csv_content": content,
            "source_type": source_type,
            "tags": tag_list,
            "gdpr_legal_basis": gdpr_legal_basis,
        },
        tenant.tenant_id,
    )
    return JobResponse.model_validate(job)
