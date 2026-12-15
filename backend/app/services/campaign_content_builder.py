"""E-Mail-HTML wie im Outreach-Editor (Anrede, Snippets, Logo, Signatur)."""

from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional

BODY_MARKERS_INHALT = "<!-- inhalt -->"
BODY_MARKERS_SIGNATUR = "<!-- signatur -->"

DEFAULT_ANREDE = "<p>{{anrede_komma}}</p>"
DEFAULT_INHALT = "<p>Ich melde mich kurz bei Ihnen — hier Ihr Angebot / Ihre Idee in 2–3 Sätzen.</p>"
DEFAULT_SIGNATUR = (
    "<p>Mit freundlichen Grüßen</p>\n"
    "<p><strong>Ihr Name</strong><br/>Ihre Firma · {{stadt}}</p>"
)

SNIPPETS: Dict[str, Dict[str, str]] = {
    "hook-value": {
        "label": "Nutzen-Hook",
        "section": "inhalt",
        "html": "<p>Wir unterstützen Unternehmen wie <strong>{{firma}}</strong> dabei, qualifizierte B2B-Kontakte schneller zu identifizieren — ohne Streuverluste.</p>",
    },
    "soft-cta": {
        "label": "Soft CTA",
        "section": "inhalt",
        "html": "<p>Hätten Sie in den nächsten Tagen <strong>15 Minuten</strong> für einen kurzen Austausch? Ich richte mich gern nach Ihrem Kalender.</p>",
    },
    "follow-up": {
        "label": "Follow-up",
        "section": "inhalt",
        "html": "<p>Ich melde mich einmalig nach — falls das Thema für Sie gerade nicht passt, geben Sie mir gern kurz Bescheid.</p>",
    },
    "social-proof": {
        "label": "Vertrauen",
        "section": "inhalt",
        "html": "<p>Ähnliche Teams im Mittelstand setzen uns ein, um Outreach und Pipeline in <strong>einem System</strong> zu bündeln.</p>",
    },
    "signature-divider": {
        "label": "Signatur-Trenner",
        "section": "signatur",
        "html": '<p style="margin-top:20px;border-top:1px solid #e2e8f0;padding-top:14px;font-size:13px;color:#64748b;">Mit freundlichen Grüßen</p>',
    },
    "signature-contact": {
        "label": "Kontaktblock",
        "section": "signatur",
        "html": '<p style="margin:0;font-size:14px;line-height:1.5;"><strong>Ihr Name</strong><br/><span style="color:#64748b;">Position · Ihre Firma</span><br/><a href="mailto:" style="color:#0d9488;text-decoration:none;">E-Mail</a> · <span style="color:#64748b;">Telefon</span></p>',
    },
}

SNIPPET_PACKS: Dict[str, List[str]] = {
    "Keine Snippets": [],
    "Paket: Nutzen + CTA": ["hook-value", "soft-cta"],
    "Paket: Follow-up + Vertrauen": ["follow-up", "social-proof"],
    "Paket: Signatur (Trenner + Kontakt)": ["signature-divider", "signature-contact"],
    "Paket: Vollständig (alle Snippets)": list(SNIPPETS.keys()),
}


def _plain_to_html(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    if "<p" in t.lower() or "<br" in t.lower():
        return t
    parts = [f"<p>{html.escape(line)}</p>" for line in t.split("\n") if line.strip()]
    return "\n".join(parts) if parts else ""


def _normalize_logo_html(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if s.lower().startswith("<img"):
        return s
    if s.startswith("http"):
        return f'<p><img src="{html.escape(s, quote=True)}" alt="Logo" style="max-height:48px;" /></p>'
    return f"<p>{html.escape(s)}</p>"


def build_step_body_html(
    *,
    body_text: str = "",
    snippet_pack: str = "",
    logo_html: str = "",
) -> str:
    anrede = DEFAULT_ANREDE
    inhalt = _plain_to_html(body_text) or DEFAULT_INHALT
    signatur = DEFAULT_SIGNATUR

    pack = SNIPPET_PACKS.get(snippet_pack, [])
    for sid in pack:
        sn = SNIPPETS.get(sid)
        if not sn:
            continue
        if sn["section"] == "inhalt":
            inhalt += "\n" + sn["html"]
        else:
            signatur += "\n" + sn["html"]

    logo = _normalize_logo_html(logo_html)
    if logo:
        signatur = logo + "\n" + signatur

    return "\n".join(
        [
            anrede,
            BODY_MARKERS_INHALT,
            inhalt,
            BODY_MARKERS_SIGNATUR,
            signatur,
        ]
    )


def build_campaign_preview_summary(slots: Dict[str, Any]) -> str:
    """Kurz-Vorschau für den Joystick vor Bestätigung."""
    name = slots.get("campaign_name") or "—"
    start = slots.get("start_mode") or "—"
    if "Geplant" in str(start):
        start += f" → {slots.get('scheduled_at') or '—'}"
    audience = slots.get("audience") or "—"
    city = slots.get("filter_city") or ""
    steps_n = slots.get("step_count") or "1 Schritt"
    s1 = slots.get("subject") or slots.get("subject_step1") or "—"
    lines = [
        f"Kampagne: {name}",
        f"Start: {start}",
        f"Zielgruppe: {audience}" + (f" ({city})" if city else ""),
        f"Sequenz: {steps_n}",
        f"Schritt 1 Betreff: {s1}",
    ]
    if "2" in str(steps_n) or "3" in str(steps_n):
        lines.append(f"Schritt 2 Betreff: {slots.get('subject_step2') or '—'}")
    if "3" in str(steps_n):
        lines.append(f"Schritt 3 Betreff: {slots.get('subject_step3') or '—'}")
    pack = slots.get("snippet_pack") or "Keine"
    lines.append(f"Snippets: {pack}")
    logo = slots.get("logo_choice") or ""
    lines.append(f"Logo: {logo}")
    if slots.get("logo_url"):
        lines.append(f"Logo-URL: {str(slots.get('logo_url'))[:80]}…")
    return "\n".join(lines)


def parse_step_count(choice: str) -> int:
    c = str(choice or "")
    if "3" in c:
        return 3
    if "2" in c:
        return 2
    return 1
