"""Evidence entry requires tenant access; public unsubscribe requires a signed token."""
import html
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.models.lead import Lead
from app.services.email_permission_service import record_permission, decode_unsubscribe_token, apply_unsubscribe
from app.services.email_eligibility_service import recipient_send_error

router = APIRouter(prefix="/api/email-permissions", tags=["email-permissions"])


class PermissionInput(BaseModel):
    status: Literal["granted", "revoked"]
    evidence_reference: str = Field(min_length=3, max_length=1000)
    granted_at: datetime | None = None
    confirmed: bool = False


async def _lead(db, tenant, lead_id):
    lead = (await db.execute(select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant.tenant_id))).scalar_one_or_none()
    if not lead:
        raise HTTPException(404, "Lead nicht gefunden")
    return lead


@router.get("/unsubscribe", response_class=HTMLResponse)
async def unsubscribe_confirmation(token: str):
    try:
        decode_unsubscribe_token(token)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    # GET is deliberately read-only: mail link scanners must not unsubscribe recipients.
    safe_token = html.escape(token, quote=True)
    return HTMLResponse(f'''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>E-Mail abmelden</title><body style="font:18px system-ui;max-width:600px;margin:80px auto;padding:24px"><h1>Marketing-E-Mails abmelden</h1><p>Bestätigen Sie die Abmeldung für diesen Absender.</p><form method="post" action="?token={safe_token}"><button style="padding:12px 24px">Jetzt abmelden</button></form></body></html>''', headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.post("/unsubscribe", response_class=HTMLResponse)
async def unsubscribe(token: str, db: AsyncSession = Depends(get_db)):
    try:
        await apply_unsubscribe(db, token)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return HTMLResponse('<!doctype html><html lang="de"><meta charset="utf-8"><title>Abgemeldet</title><body><h1>Sie sind abgemeldet.</h1><p>Weitere Marketing-E-Mails an diese Adresse wurden gesperrt.</p></body></html>', headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/{lead_id}")
async def get_permission(lead_id: int, db: AsyncSession = Depends(get_db), tenant: TenantContext = Depends(get_tenant_context)):
    lead = await _lead(db, tenant, lead_id)
    error = await recipient_send_error(db, lead, tenant.tenant_id, lead.contact_email or lead.email)
    return {"permission": (lead.custom_fields or {}).get("email_marketing_permission"), "eligible": error is None, "blocked_reason": error}


@router.put("/{lead_id}")
async def save_permission(lead_id: int, data: PermissionInput, db: AsyncSession = Depends(get_db), tenant: TenantContext = Depends(get_tenant_context)):
    if not data.confirmed or not data.evidence_reference.strip():
        raise HTTPException(422, "Nachweis und ausdrückliche Bestätigung erforderlich")
    lead = await _lead(db, tenant, lead_id)
    try:
        result = await record_permission(db, lead, status=data.status, evidence_reference=data.evidence_reference,
                                         granted_at=data.granted_at, actor_id=tenant.user_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    await db.commit()
    return {"permission": result}
