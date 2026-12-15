"""Template-Variablen für Outreach-E-Mails."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

from app.services.salutation import SalutationResult, salutation_for_lead

MERGE_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

TEMPLATE_VARIABLES = [
    {"key": "anrede", "label": "Anrede", "example": "Sehr geehrter Herr Müller", "required": True},
    {"key": "anrede_komma", "label": "Anrede mit Komma", "example": "Sehr geehrter Herr Müller,", "required": True},
    {"key": "vorname", "label": "Vorname", "example": "Max"},
    {"key": "nachname", "label": "Nachname", "example": "Müller"},
    {"key": "firma", "label": "Firmenname", "example": "Muster GmbH"},
    {"key": "stadt", "label": "Stadt", "example": "München"},
    {"key": "bundesland", "label": "Bundesland", "example": "Bayern"},
    {"key": "email", "label": "E-Mail", "example": "info@firma.de"},
    {"key": "website", "label": "Website", "example": "https://firma.de"},
    {"key": "geschaeftsfuehrer", "label": "Geschäftsführer (Roh)", "example": "Max Müller"},
    {"key": "telefon", "label": "Telefon", "example": "+49 89 …"},
    {"key": "absender_name", "label": "Absender-Name", "example": "Hans Meier"},
    {"key": "absender_email", "label": "Absender-E-Mail", "example": "hans@firma.de"},
]


def sender_merge_dict(sender) -> Dict[str, str]:
    if sender is None:
        return {"absender_name": "", "absender_email": ""}
    return {
        "absender_name": getattr(sender, "from_name", None) or "",
        "absender_email": getattr(sender, "from_email", None) or "",
    }


def build_merge_context(
    lead,
    salutation: Optional[SalutationResult] = None,
    sender=None,
) -> Dict[str, str]:
    sal = salutation or salutation_for_lead(lead)
    ctx = {
        "firma": getattr(lead, "company_name", None) or "",
        "stadt": getattr(lead, "city", None) or "",
        "bundesland": getattr(lead, "bundesland", None) or "",
        "email": getattr(lead, "contact_email", None) or getattr(lead, "email", None) or "",
        "website": getattr(lead, "website", None) or "",
        "geschaeftsfuehrer": getattr(lead, "geschaeftsfuehrer", None) or "",
        "telefon": getattr(lead, "phone", None) or "",
        **sal.to_merge_dict(),
        **sender_merge_dict(sender),
    }
    return ctx


def merge_template(text: str, context: Dict[str, Any]) -> str:
    def repl(match: re.Match) -> str:
        key = match.group(1).lower()
        val = context.get(key)
        if val is None or val == "":
            return match.group(0)
        return str(val)

    return MERGE_PATTERN.sub(repl, text)


def merge_email_parts(
    subject: str,
    body_html: str,
    body_text: Optional[str],
    lead,
    *,
    sender=None,
) -> tuple[str, str, Optional[str], Dict[str, str], SalutationResult]:
    sal = salutation_for_lead(lead)
    ctx = build_merge_context(lead, sal, sender=sender)
    subj = merge_template(subject, ctx)
    html = merge_template(body_html, ctx)
    text = merge_template(body_text or "", ctx) if body_text else None
    if not text and html:
        text = re.sub(r"<[^>]+>", "", html)
    return subj, html, text or None, ctx, sal
