"""Willkommens-Mail nach Workspace-Registrierung (Resend)."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

from app.core.config import settings
from app.services.resend_client import send_via_resend

log = logging.getLogger("leadfactory.welcome")

_TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates" / "email"


def _first_name(display_name: Optional[str], email: Optional[str]) -> str:
    if display_name and display_name.strip():
        part = display_name.strip().split()[0]
        if part:
            return part
    if email and "@" in email:
        local = email.split("@", 1)[0]
        chunk = re.split(r"[._+-]", local)[0]
        if chunk:
            return chunk[:1].upper() + chunk[1:].lower()
    return "du"


def _app_url() -> str:
    return (settings.app_public_url or "https://leadfactory.example").rstrip("/")


def _render(template_name: str, *, first_name: str, company_name: str) -> tuple[str, str]:
    html_path = _TEMPLATE_DIR / f"{template_name}.html"
    txt_path = _TEMPLATE_DIR / f"{template_name}.txt"
    repl = {
        "{{first_name}}": first_name,
        "{{company_name}}": company_name,
        "{{app_url}}": _app_url(),
    }
    html = html_path.read_text(encoding="utf-8")
    text = txt_path.read_text(encoding="utf-8") if txt_path.exists() else ""
    for key, val in repl.items():
        html = html.replace(key, val)
        text = text.replace(key, val)
    return html, text


async def send_welcome_subscriber_email(
    *,
    to_email: str,
    display_name: Optional[str],
    company_name: str,
) -> None:
    if not settings.welcome_email_enabled:
        return
    if not settings.resend_api_key or not settings.welcome_email_from.strip():
        log.debug("Welcome email skipped (RESEND or WELCOME_EMAIL_FROM missing)")
        return
    first = _first_name(display_name, to_email)
    html, text = _render("welcome_subscriber", first_name=first, company_name=company_name.strip() or "dein Workspace")
    from_addr = settings.welcome_email_from.strip()
    # from_addr format: "LeadFactory <hello@domain.de>" or plain email
    m = re.match(r"^(.+?)\s*<([^>]+)>$", from_addr)
    if m:
        from_name, from_email = m.group(1).strip(), m.group(2).strip()
    else:
        from_name, from_email = "LeadFactory", from_addr

    ok, err = await send_via_resend(
        to_email=to_email.strip(),
        from_email=from_email,
        from_name=from_name,
        subject=f"{first}, willkommen bei LeadFactory — dein Workspace ist bereit",
        body_html=html,
        body_text=text or None,
    )
    if ok:
        log.info("Welcome email sent to %s", to_email)
    else:
        log.warning("Welcome email failed for %s: %s", to_email, err)
