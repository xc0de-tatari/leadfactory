"""Resend API — Domains & Versand."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import settings

RESEND_API = "https://api.resend.com"


def _headers() -> Dict[str, str]:
    if not settings.resend_api_key:
        raise ValueError("RESEND_API_KEY fehlt in der Umgebung")
    return {
        "Authorization": f"Bearer {settings.resend_api_key}",
        "Content-Type": "application/json",
    }


def _map_status(resend_status: str) -> str:
    s = (resend_status or "").lower()
    if s in ("verified", "success", "partially_verified"):
        return "verified"
    if s in ("failed", "failure", "partially_failed"):
        return "failed"
    return "pending"


async def list_resend_domains() -> List[Dict[str, Any]]:
    """Alle Domains im Resend-Account (paginiert)."""
    items: List[Dict[str, Any]] = []
    after: Optional[str] = None
    async with httpx.AsyncClient(timeout=30.0) as client:
        while True:
            params: Dict[str, str] = {}
            if after:
                params["after"] = after
            response = await client.get(
                f"{RESEND_API}/domains",
                headers=_headers(),
                params=params or None,
            )
            if response.status_code >= 400:
                raise ValueError(f"Resend list domains failed: {response.status_code}")
            payload = response.json()
            batch = payload.get("data") or []
            items.extend(batch)
            if not payload.get("has_more") or not batch:
                break
            after = batch[-1].get("id")
    return items


async def find_best_resend_domain(domain_name: str) -> Optional[Dict[str, Any]]:
    """Gleicher Domain-Name in Resend — bevorzugt bereits verifizierten Eintrag."""
    name = domain_name.strip().lower()
    matches = [
        d for d in await list_resend_domains()
        if (d.get("name") or "").strip().lower() == name
    ]
    if not matches:
        return None
    for item in matches:
        if _map_status(item.get("status", "")) == "verified":
            return item
    return matches[0]


async def _pack_domain(resend_id: str) -> Tuple[str, List[dict], str]:
    data = await get_domain(resend_id)
    records = data.get("records") or []
    status = _map_status(data.get("status", "pending"))
    return resend_id, records, status


async def create_domain(domain: str) -> Tuple[str, List[dict], str]:
    """Registriert Domain bei Resend oder verknüpft bestehenden Eintrag."""
    domain = domain.strip().lower()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{RESEND_API}/domains",
            headers=_headers(),
            json={"name": domain},
        )
        if response.status_code >= 400:
            detail = response.text[:500]
            try:
                detail = response.json().get("message", detail)
            except Exception:
                pass
            # A shared provider account is not proof of this tenant's ownership.
            # Never attach an already verified provider domain to a new tenant.
            raise ValueError(f"Resend: {detail}. Bestehende Domains benötigen eine geprüfte administrative Zuordnung.")
        data = response.json()

    resend_id = data.get("id") or data.get("domain_id") or ""
    records = data.get("records") or []
    status = _map_status(data.get("status", "pending"))

    return resend_id, records, status


async def get_domain(resend_domain_id: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{RESEND_API}/domains/{resend_domain_id}",
            headers=_headers(),
        )
        if response.status_code >= 400:
            raise ValueError(f"Resend domain lookup failed: {response.status_code}")
        return response.json()


async def trigger_domain_verification(resend_domain_id: str) -> None:
    """Startet bei Resend die DNS-Prüfung (asynchron)."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{RESEND_API}/domains/{resend_domain_id}/verify",
            headers=_headers(),
        )
        if response.status_code >= 400:
            detail = response.text[:500]
            try:
                detail = response.json().get("message", detail)
            except Exception:
                pass
            raise ValueError(f"Resend verify: {detail}")


async def refresh_domain_status(resend_domain_id: str) -> Tuple[str, List[dict]]:
    _id, records, status = await _pack_domain(resend_domain_id)
    return status, records


async def align_resend_domain_id(domain_name: str, current_id: str) -> Tuple[str, str, List[dict]]:
    """Nutzt verifizierte Resend-Domain (z. B. via GoDaddy), falls ID in der App veraltet ist."""
    best = await find_best_resend_domain(domain_name)
    resend_id = current_id
    if best and best.get("id"):
        resend_id = best["id"]
    status, records = await refresh_domain_status(resend_id)
    return resend_id, status, records


async def send_via_resend(
    *,
    to_email: str,
    from_email: str,
    from_name: str,
    subject: str,
    body_html: str,
    body_text: Optional[str] = None,
    delivery_metadata: Optional[dict] = None,
) -> Tuple[bool, Optional[str]]:
    from_line = f"{from_name} <{from_email}>" if from_name else from_email
    payload: Dict[str, Any] = {
        "from": from_line,
        "to": [to_email],
        "subject": subject,
        "html": body_html,
    }
    if body_text:
        payload["text"] = body_text

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{RESEND_API}/emails",
            headers=_headers(),
            json=payload,
        )
        if response.status_code >= 400:
            try:
                msg = response.json().get("message", response.text)
            except Exception:
                msg = response.text[:500]
            return False, str(msg)[:500]
        if delivery_metadata is not None:
            provider_id = response.json().get("id")
            if isinstance(provider_id, str) and provider_id:
                delivery_metadata.update(provider="resend", provider_message_id=provider_id)
    return True, None


def parse_from_header(raw: str) -> str:
    """'Name <a@b.de>' → a@b.de"""
    import re

    s = (raw or "").strip()
    m = re.search(r"<([^>]+)>", s)
    if m:
        return m.group(1).strip().lower()
    m = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", s)
    return m.group(0).lower() if m else s.lower()


async def get_received_email(email_id: str) -> Dict[str, Any]:
    """Vollständiger Inbound-Body (Webhook liefert nur Metadaten)."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{RESEND_API}/emails/receiving/{email_id}",
            headers=_headers(),
        )
        if response.status_code >= 400:
            try:
                detail = response.json().get("message", response.text)
            except Exception:
                detail = response.text[:300]
            raise ValueError(f"Resend receiving get failed: {detail}")
        return response.json()


def verify_webhook_signature(
    payload: bytes,
    *,
    svix_id: str,
    svix_timestamp: str,
    svix_signature: str,
    secret: str,
) -> bool:
    """Svix signature with freshness check; no unsigned fallback in any environment."""
    import base64
    import hmac
    import hashlib

    import time

    if not secret or not svix_id:
        return False
    try:
        if abs(time.time() - int(svix_timestamp)) > 300:
            return False
    except (ValueError, TypeError):
        return False
    key = secret[6:] if secret.startswith("whsec_") else secret
    try:
        secret_bytes = base64.b64decode(key, validate=True)
        if not secret_bytes:
            return False
    except Exception:
        return False
    signed = f"{svix_id}.{svix_timestamp}.".encode("utf-8") + payload
    for part in (svix_signature or "").split():
        if not part.startswith("v1,"):
            continue
        try:
            expected = base64.b64decode(part[3:])
        except Exception:
            continue
        digest = hmac.new(secret_bytes, signed, hashlib.sha256).digest()
        if hmac.compare_digest(expected, digest):
            return True
    return False
