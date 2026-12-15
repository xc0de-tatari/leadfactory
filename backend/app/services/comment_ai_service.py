"""KI-Hilfe für Sales-Kommentare (regelbasiert, ohne externe API)."""

from __future__ import annotations

import re
from typing import Optional


def polish_sales_comment(text: str, *, context: Optional[str] = None) -> str:
    raw = (text or "").strip()
    if not raw:
        return raw

    t = re.sub(r"\s+", " ", raw)
    if t and t[0].islower():
        t = t[0].upper() + t[1:]

    if not re.search(r"[.!?]$", t):
        t = f"{t}."

    lead_hint = ""
    if context:
        lead_hint = f" Bezug: {context.strip()}."

    if len(t) < 120 and "freundliche Grüße" not in t.lower():
        t = f"{t}{lead_hint} Freundliche Grüße"

    return t.strip()
