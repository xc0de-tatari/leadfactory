from __future__ import annotations

"""Geocoding with explicit provider failures for radius-bound Discover searches."""

import math
from typing import Dict, Optional, Tuple

import httpx

from app.core.config import settings
from app.core.exceptions import AppError

_geocode_cache: Dict[str, Tuple[float, float]] = {}


def _provider_error(code: str) -> AppError:
    messages = {
        'geocoding_not_authorized': 'Die Google-Ortssuche ist derzeit nicht freigeschaltet oder ihre Abrechnung ist nicht aktiv. Bitte den Support die Freischaltung und Abrechnung prüfen lassen.',
        'geocoding_quota_exceeded': 'Das Anfragekontingent der Google-Ortssuche ist derzeit ausgeschöpft. Bitte später erneut versuchen.',
        'geocoding_daily_limit': 'Die Google-Ortssuche ist wegen ihres Kontingents oder ihrer Abrechnung derzeit nicht verfügbar. Bitte den Support kontaktieren.',
        'geocoding_timeout': 'Die Google-Ortssuche antwortet derzeit nicht rechtzeitig. Bitte später erneut versuchen.',
        'geocoding_unavailable': 'Die Google-Ortssuche ist vorübergehend nicht erreichbar. Bitte später erneut versuchen.',
        'geocoding_invalid_response': 'Die Google-Ortssuche hat eine ungültige Antwort geliefert. Bitte später erneut versuchen.',
        'geocoding_not_configured': 'Die Google-Ortssuche ist derzeit nicht eingerichtet. Bitte den Support kontaktieren.',
    }
    return AppError(messages[code], code=code, status_code=503)


async def _geocode_location(location: str, api_key: Optional[str] = None) -> Tuple[float, float]:
    key = location.strip().lower()
    if not key:
        raise AppError('Bitte einen Ort oder eine Postleitzahl angeben.', code='geocoding_invalid_location', status_code=422)
    if key in _geocode_cache:
        return _geocode_cache[key]
    api_key = (api_key or settings.google_places_api_key).strip()
    if not api_key:
        raise _provider_error('geocoding_not_configured')
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                'https://maps.googleapis.com/maps/api/geocode/json',
                params={'address': f'{location.strip()}, Deutschland', 'region': 'de', 'key': api_key},
            )
    except httpx.TimeoutException as exc:
        raise _provider_error('geocoding_timeout') from exc
    except httpx.HTTPError as exc:
        raise _provider_error('geocoding_unavailable') from exc

    # Google can report REQUEST_DENIED/OVER_QUERY_LIMIT in an HTTP 200 body.
    # Never expose its raw error_message, which may include credentials/URLs.
    if response.status_code in (401, 403):
        raise _provider_error('geocoding_not_authorized')
    if response.status_code == 429:
        raise _provider_error('geocoding_quota_exceeded')
    if response.status_code in (408, 504):
        raise _provider_error('geocoding_timeout')
    if response.status_code >= 500:
        raise _provider_error('geocoding_unavailable')
    if response.status_code == 400:
        raise AppError('Die Google-Ortssuche konnte diese Ortsangabe nicht verarbeiten. Bitte Ort oder Postleitzahl präzisieren.',
                       code='geocoding_invalid_location', status_code=422)
    if response.status_code != 200:
        raise _provider_error('geocoding_unavailable')
    try:
        data = response.json()
        status = data.get('status')
        if status == 'REQUEST_DENIED':
            raise _provider_error('geocoding_not_authorized')
        if status == 'OVER_QUERY_LIMIT':
            raise _provider_error('geocoding_quota_exceeded')
        if status == 'OVER_DAILY_LIMIT':
            raise _provider_error('geocoding_daily_limit')
        if status == 'UNKNOWN_ERROR':
            raise _provider_error('geocoding_unavailable')
        if status == 'ZERO_RESULTS':
            raise AppError('Für diesen Ort wurden keine Koordinaten gefunden. Bitte Ort oder Postleitzahl präzisieren.',
                           code='geocoding_not_found', status_code=422)
        if status == 'INVALID_REQUEST':
            raise AppError('Die Google-Ortssuche konnte diese Ortsangabe nicht verarbeiten. Bitte Ort oder Postleitzahl präzisieren.',
                           code='geocoding_invalid_location', status_code=422)
        if status != 'OK':
            raise _provider_error('geocoding_invalid_response')
        loc = data['results'][0]['geometry']['location']
        coords = (float(loc['lat']), float(loc['lng']))
        if not all(math.isfinite(value) for value in coords) or not (-90 <= coords[0] <= 90 and -180 <= coords[1] <= 180):
            raise _provider_error('geocoding_invalid_response')
    except (ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
        raise _provider_error('geocoding_invalid_response') from exc
    _geocode_cache[key] = coords
    return coords


async def geocode_location(location: str, api_key: Optional[str] = None) -> Optional[Tuple[float, float]]:
    """Legacy optional behavior: failed geocoding returns None."""
    try:
        return await _geocode_location(location, api_key)
    except AppError:
        return None


async def geocode_location_required(location: str) -> Tuple[float, float]:
    """Discover preserves the precise reason and never silently drops the radius."""
    return await _geocode_location(location)
