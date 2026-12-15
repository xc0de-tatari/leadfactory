"""Wetter via Open-Meteo (kein API-Key)."""

from __future__ import annotations

from typing import Optional, Tuple

import httpx

WMO_LABELS = {
    0: "Klar",
    1: "Überwiegend klar",
    2: "Teilweise bewölkt",
    3: "Bewölkt",
    45: "Nebel",
    48: "Nebel",
    51: "Nieselregen",
    61: "Regen",
    63: "Regen",
    65: "Starkregen",
    71: "Schnee",
    80: "Schauer",
    95: "Gewitter",
}


async def _geocode(city: str) -> Optional[Tuple[float, float, str]]:
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city, "count": 1, "language": "de", "format": "json"},
            )
    except Exception:
        return None
    if r.status_code != 200:
        return None
    results = r.json().get("results") or []
    if not results:
        return None
    row = results[0]
    return float(row["latitude"]), float(row["longitude"]), str(row.get("name") or city)


async def fetch_weather(city: str = "Frankfurt am Main") -> dict:
    geo = await _geocode(city.strip() or "Frankfurt am Main")
    if not geo:
        return {
            "city": city,
            "temperature_c": None,
            "weather_label": "Wetter nicht verfügbar",
            "weather_code": None,
        }
    lat, lon, label = geo
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,weather_code",
                    "timezone": "Europe/Berlin",
                },
            )
    except Exception:
        return {
            "city": label,
            "temperature_c": None,
            "weather_label": "Wetter-Dienst nicht erreichbar",
            "weather_code": None,
        }
    if r.status_code != 200:
        return {
            "city": label,
            "temperature_c": None,
            "weather_label": "Wetter nicht verfügbar",
            "weather_code": None,
        }
    cur = r.json().get("current") or {}
    code = int(cur.get("weather_code") or 0)
    return {
        "city": label,
        "temperature_c": float(cur["temperature_2m"]) if cur.get("temperature_2m") is not None else None,
        "weather_label": WMO_LABELS.get(code, "Wechselhaft"),
        "weather_code": code,
    }
