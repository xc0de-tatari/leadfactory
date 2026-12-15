"""Atomic snapshot import. A purchase never grants marketing or resale permission."""
from fastapi import HTTPException
from sqlalchemy import select
from app.models.database_order import DatabaseOrder, DatabaseOrderStatus
from app.models.purchase_entitlement import PurchaseEntitlement
from app.models.lead import Lead, LeadStatus, DataSource
from app.models.lead_group import LeadGroup, LeadGroupMember
from app.models.tenant import Tenant, TenantMember
from app.services.lead_dedup_service import lead_match_keys, normalize_email
from app.services.shop_export_service import BASE_FIELDS


def result(entitlement, repeated=False):
    return {"group_id": entitlement.group_id, "imported": entitlement.imported_count,
            "duplicates": entitlement.duplicate_count, "already_imported": repeated}


async def import_purchase(db, token, ctx, user):
    if not user.email_confirmed or not user.email or ctx.user_id != user.id:
        raise HTTPException(403, "Bitte mit bestätigter Käufer-E-Mail anmelden.")
    # Explicit membership check also protects callers outside the HTTP dependency.
    member = (await db.execute(select(TenantMember.id).where(
        TenantMember.tenant_id == ctx.tenant_id, TenantMember.user_id == user.id))).scalar_one_or_none()
    if member is None:
        raise HTTPException(403, "Kein Zugriff auf diesen Workspace.")
    # Serialize purchases into this workspace and repeated claims of this order.
    await db.execute(select(Tenant.id).where(Tenant.id == ctx.tenant_id).with_for_update())
    order = (await db.execute(select(DatabaseOrder).where(
        DatabaseOrder.download_token == token).with_for_update())).scalar_one_or_none()
    if not order or order.customer_email.strip().casefold() != user.email.strip().casefold():
        raise HTTPException(404, "Keine Bestellung für diese Käufer-E-Mail gefunden.")
    if order.status != DatabaseOrderStatus.READY.value or not order.paid_at:
        raise HTTPException(409, "Die bezahlte Datenbank ist noch nicht bereit.")
    existing = await db.get(PurchaseEntitlement, order.id)
    if existing:
        if existing.tenant_id != ctx.tenant_id:
            raise HTTPException(409, "Diese Bestellung wurde bereits einem anderen Workspace zugeordnet.")
        return result(existing, True)
    rows = (order.filters_json or {}).get("_shop_snapshot")
    if not isinstance(rows, list) or not rows or len(rows) != order.deliver_quantity:
        raise HTTPException(409, "Der vollständige Kaufsnapshot fehlt. Bitte Support kontaktieren.")
    if any(not isinstance(row, dict) or not str(row.get("Firma") or "").strip() for row in rows):
        raise HTTPException(409, "Der Kaufsnapshot ist ungültig. Bitte Support kontaktieren.")
    # Exact canonical keys only; no fuzzy matching to unrelated companies.
    cache = {}
    for lead in (await db.execute(select(Lead).where(Lead.tenant_id == ctx.tenant_id))).scalars():
        for key in lead_match_keys(email=lead.email, contact_email=lead.contact_email,
                                  website=lead.website, company_name=lead.company_name, postal_code=lead.postal_code):
            if key:
                cache.setdefault(key, lead.id)
    group = LeadGroup(tenant_id=ctx.tenant_id, name=f"Kauf {order.order_number}"[:120])
    db.add(group)
    await db.flush()
    imported = duplicates = 0
    ids = set()
    lengths = {"company_name": 500, "phone": 50, "website": 500, "street": 300,
               "postal_code": 10, "city": 200, "bundesland": 100, "country": 100, "industry": 200}
    for row in rows:
        values = {attr: str(row.get(label) or "").strip()[:lengths[attr]] or None
                  for label, attr in BASE_FIELDS.items()}
        values["country"] = values["country"] or "Deutschland"
        values["email"] = normalize_email(row.get("E-Mail"))
        keys = lead_match_keys(email=values["email"], website=values["website"],
                               company_name=values["company_name"], postal_code=values["postal_code"])
        lead_id = next((cache[k] for k in keys if k and k in cache), None)
        if lead_id is not None:
            duplicates += 1
        else:
            lead = Lead(tenant_id=ctx.tenant_id, **values,
                        geschaeftsfuehrer=str(row.get("GF") or "")[:300] or None,
                        source=DataSource.CSV_IMPORT, status=LeadStatus.NEW,
                        gdpr_legal_basis=None, resale_approved=False,
                        custom_fields={"purchase_order": order.order_number}, tags=["Datenbankkauf"])
            db.add(lead)
            await db.flush()
            lead_id = lead.id
            for key in keys:
                if key:
                    cache[key] = lead_id
            imported += 1
        ids.add(lead_id)
    for lead_id in ids:
        db.add(LeadGroupMember(tenant_id=ctx.tenant_id, group_id=group.id, lead_id=lead_id))
    entitlement = PurchaseEntitlement(order_id=order.id, tenant_id=ctx.tenant_id,
        claimed_by=user.id, group_id=group.id, imported_count=imported, duplicate_count=duplicates)
    db.add(entitlement)
    await db.flush()
    response = result(entitlement)
    await db.commit()
    return response
