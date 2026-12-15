"""Datum/Uhrzeit aus Kalender-UI (datetime-local, ISO, DE-Format) → UTC-naiv für DB."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

DEFAULT_TZ = "Europe/Berlin"


def parse_scheduled_at(
    value: str,
    *,
    time_fallback: str = "09:00",
    timezone: str = DEFAULT_TZ,
) -> Optional[datetime]:
    """Parst Eingabe aus Kalender-Dropdown; speichert als UTC (naiv)."""
    raw = (value or "").strip()
    if not raw:
        return None
    tz = ZoneInfo(timezone)

    if "T" in raw:
        try:
            local = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if local.tzinfo is None:
                local = local.replace(tzinfo=tz)
            return local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
        except ValueError:
            pass

    time_s = time_fallback
    date_s = raw
    if " " in raw and "T" not in raw:
        parts = raw.split(None, 1)
        date_s = parts[0]
        time_s = parts[1] if len(parts) > 1 else time_fallback

    d = None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            d = datetime.strptime(date_s.strip(), fmt).date()
            break
        except ValueError:
            continue
    if d is None:
        return None

    try:
        if ":" in time_s:
            h, m = time_s.split(":", 1)
            t = datetime.strptime(f"{int(h):02d}:{int(m):02d}", "%H:%M").time()
        else:
            t = datetime.strptime("09:00", "%H:%M").time()
    except ValueError:
        t = datetime.strptime("09:00", "%H:%M").time()

    local = datetime.combine(d, t, tzinfo=tz)
    return local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def format_scheduled_de(dt: Optional[datetime], *, timezone: str = DEFAULT_TZ) -> str:
    if not dt:
        return "—"
    utc = dt.replace(tzinfo=ZoneInfo("UTC"))
    local = utc.astimezone(ZoneInfo(timezone))
    return local.strftime("%d.%m.%Y %H:%M")
