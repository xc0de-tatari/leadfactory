from __future__ import annotations

"""Google Places API (New) Integration."""

import asyncio
import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import httpx

from app.core.config import settings
from app.scrapers.geocoding import geocode_location

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = (
    "places.displayName,places.formattedAddress,places.addressComponents,"
    "places.nationalPhoneNumber,places.internationalPhoneNumber,places.websiteUri,"
    "places.googleMapsUri,places.id,places.rating,places.userRatingCount,"
    "places.businessStatus,places.types,places.location,nextPageToken"
)

MAX_BIAS_RADIUS_M = 50_000  # Google Places API Limit

BUNDESLAND_BY_PLZ_PREFIX = {
    "01": "Sachsen", "02": "Sachsen", "03": "Brandenburg", "04": "Sachsen",
    "06": "Sachsen-Anhalt", "07": "Thüringen", "08": "Sachsen", "09": "Sachsen",
    "10": "Berlin", "11": "Berlin", "12": "Brandenburg", "13": "Berlin",
    "14": "Brandenburg", "15": "Brandenburg", "16": "Brandenburg",
    "17": "Mecklenburg-Vorpommern", "18": "Mecklenburg-Vorpommern",
    "19": "Mecklenburg-Vorpommern", "20": "Hamburg", "21": "Niedersachsen",
    "22": "Hamburg", "23": "Schleswig-Holstein", "24": "Schleswig-Holstein",
    "25": "Schleswig-Holstein", "26": "Niedersachsen", "27": "Niedersachsen",
    "28": "Bremen", "29": "Niedersachsen", "30": "Niedersachsen",
    "31": "Niedersachsen", "32": "Nordrhein-Westfalen", "33": "Nordrhein-Westfalen",
    "34": "Hessen", "35": "Hessen", "36": "Hessen", "37": "Niedersachsen",
    "38": "Niedersachsen", "39": "Sachsen-Anhalt", "40": "Nordrhein-Westfalen",
    "41": "Nordrhein-Westfalen", "42": "Nordrhein-Westfalen", "43": "Nordrhein-Westfalen",
    "44": "Nordrhein-Westfalen", "45": "Nordrhein-Westfalen", "46": "Nordrhein-Westfalen",
    "47": "Nordrhein-Westfalen", "48": "Nordrhein-Westfalen", "49": "Niedersachsen",
    "50": "Nordrhein-Westfalen", "51": "Nordrhein-Westfalen", "52": "Nordrhein-Westfalen",
    "53": "Nordrhein-Westfalen", "54": "Rheinland-Pfalz", "55": "Rheinland-Pfalz",
    "56": "Rheinland-Pfalz", "57": "Nordrhein-Westfalen", "58": "Nordrhein-Westfalen",
    "59": "Nordrhein-Westfalen", "60": "Hessen", "61": "Hessen", "63": "Hessen",
    "64": "Hessen", "65": "Hessen", "66": "Saarland", "67": "Rheinland-Pfalz",
    "68": "Baden-Württemberg", "69": "Baden-Württemberg", "70": "Baden-Württemberg",
    "71": "Baden-Württemberg", "72": "Baden-Württemberg", "73": "Baden-Württemberg",
    "74": "Baden-Württemberg", "75": "Baden-Württemberg", "76": "Baden-Württemberg",
    "77": "Baden-Württemberg", "78": "Baden-Württemberg", "79": "Baden-Württemberg",
    "80": "Bayern", "81": "Bayern", "82": "Bayern", "83": "Bayern",
    "84": "Bayern", "85": "Bayern", "86": "Bayern", "87": "Bayern",
    "88": "Baden-Württemberg", "89": "Baden-Württemberg", "90": "Bayern",
    "91": "Bayern", "92": "Bayern", "93": "Bayern", "94": "Bayern",
    "95": "Bayern", "96": "Bayern", "97": "Bayern", "98": "Thüringen", "99": "Thüringen",
}


@dataclass
class PlaceResult:
    company_name: str
    address: Optional[str] = None
    street: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    bundesland: Optional[str] = None
    country_code: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    place_id: Optional[str] = None
    rating: Optional[float] = None
    user_ratings_total: Optional[int] = None
    business_status: Optional[str] = None
    types: List[str] = field(default_factory=list)
    google_maps_url: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    errors: List[str] = field(default_factory=list)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distanz in Metern zwischen zwei Koordinaten."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _within_radius(
    place: PlaceResult,
    center: Tuple[float, float],
    radius_m: float,
) -> bool:
    if place.latitude is None or place.longitude is None:
        return True  # ohne Koordinaten nicht aussortieren
    return haversine_m(center[0], center[1], place.latitude, place.longitude) <= radius_m


def plz_to_bundesland(plz: Optional[str]) -> Optional[str]:
    if not plz or len(plz) < 2:
        return None
    return BUNDESLAND_BY_PLZ_PREFIX.get(plz[:2])


def parse_new_address_components(components: list) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    street_number = route = plz = city = bundesland_name = None
    for comp in components:
        types = comp.get("types", [])
        text = comp.get("longText") or comp.get("shortText")
        if "street_number" in types:
            street_number = text
        elif "route" in types:
            route = text
        elif "postal_code" in types:
            plz = text
        elif "locality" in types:
            city = text
        elif "administrative_area_level_1" in types:
            bundesland_name = text

    street = f"{route} {street_number}".strip() if route else None
    # Postal prefixes cross state borders; prefer the returned administrative area.
    bundesland = bundesland_name or plz_to_bundesland(plz)
    return street, plz, city, bundesland


def _place_to_result(place: dict) -> PlaceResult:
    street, plz, city, bundesland = parse_new_address_components(place.get("addressComponents", []))
    display_name = place.get("displayName", {})
    name = display_name.get("text") if isinstance(display_name, dict) else str(display_name)
    loc = place.get("location") or {}
    country_code = next((c.get("shortText", "").upper() for c in place.get("addressComponents", [])
                         if "country" in c.get("types", [])), None)

    return PlaceResult(
        company_name=name or "Unbekannt",
        address=place.get("formattedAddress"),
        street=street,
        postal_code=plz,
        city=city,
        bundesland=bundesland,
        country_code=country_code,
        phone=place.get("nationalPhoneNumber") or place.get("internationalPhoneNumber"),
        website=place.get("websiteUri"),
        place_id=place.get("id"),
        rating=place.get("rating"),
        user_ratings_total=place.get("userRatingCount"),
        business_status=place.get("businessStatus"),
        types=place.get("types", []),
        google_maps_url=place.get("googleMapsUri"),
        latitude=loc.get("latitude"),
        longitude=loc.get("longitude"),
    )


async def search_places(
    query: str,
    location: str = "Deutschland",
    max_results: int = 60,
    radius_km: Optional[int] = None,
    center_coords: Optional[Tuple[float, float]] = None,
    api_key: Optional[str] = None,
) -> List[PlaceResult]:
    api_key = api_key or settings.google_places_api_key
    if not api_key:
        return [PlaceResult(company_name="", errors=["Google Places API Key fehlt. Bitte in .env setzen."])]

    search_query = f"{query} in {location}, Deutschland"
    results: List[PlaceResult] = []
    page_token: Optional[str] = None
    seen_tokens: set[str] = set()
    seen_places: set[str] = set()

    coords = center_coords
    if radius_km and not coords:
        coords = await geocode_location(location, api_key)

    radius_m = (radius_km * 1000) if radius_km else None

    async with httpx.AsyncClient(timeout=30.0) as client:
        while len(results) < max_results:
            page_size = min(20, max_results - len(results))
            body: dict = {
                "textQuery": search_query,
                "languageCode": "de",
                "regionCode": "DE",
                "pageSize": page_size,
            }
            if coords and radius_m:
                bias_radius = min(radius_m, MAX_BIAS_RADIUS_M)
                body["locationBias"] = {
                    "circle": {
                        "center": {"latitude": coords[0], "longitude": coords[1]},
                        "radius": bias_radius,
                    }
                }
            if page_token:
                body["pageToken"] = page_token

            response = await client.post(
                PLACES_SEARCH_URL,
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": api_key,
                    "X-Goog-FieldMask": FIELD_MASK,
                },
                json=body,
            )

            if response.status_code != 200:
                error_detail = response.text[:300]
                try:
                    err_json = response.json()
                    error_detail = err_json.get("error", {}).get("message", error_detail)
                except Exception:
                    pass
                hint = ""
                if response.status_code == 403:
                    hint = " → In Google Cloud 'Places API (New)' aktivieren."
                return [PlaceResult(company_name="", errors=[f"Google API Fehler ({response.status_code}): {error_detail}{hint}"])]

            data = response.json()
            places = data.get("places", [])

            if not places and not results:
                return results

            for place in places:
                if len(results) >= max_results:
                    break
                result = _place_to_result(place)
                # regionCode is a ranking hint, not a country restriction.
                if result.country_code != "DE" or result.business_status == "CLOSED_PERMANENTLY":
                    continue
                if result.place_id and result.place_id in seen_places:
                    continue
                if coords and radius_m and not _within_radius(result, coords, radius_m):
                    continue
                results.append(result)
                if result.place_id:
                    seen_places.add(result.place_id)

            page_token = data.get("nextPageToken")
            if not page_token or page_token in seen_tokens:
                break
            seen_tokens.add(page_token)

            await asyncio.sleep(0.5)

    return results


# Branchen-Synonyme für Tiefensuche (mehr als 60 Ergebnisse pro Stadt)
INDUSTRY_SYNONYMS: dict[str, list[str]] = {
    "transport": ["Transport", "Spedition", "Logistik", "LKW Transport", "Fuhrunternehmen", "Fracht", "Kurier", "Transportunternehmen"],
    "logistik": ["Logistik", "Spedition", "Transport", "Lager", "Fulfillment", "Supply Chain"],
    "software": ["Software", "IT Unternehmen", "Softwareentwicklung", "SaaS", "EDV", "Digitalagentur"],
    "handwerk": ["Handwerk", "Handwerksbetrieb", "Meisterbetrieb", "Bauunternehmen", "Installateur", "Elektriker"],
    "bau": ["Bauunternehmen", "Baufirma", "Generalunternehmer", "Tiefbau", "Hochbau", "Handwerk Bau"],
    "gastro": ["Restaurant", "Gastronomie", "Catering", "Hotel", "Imbiss", "Cafe"],
    "arzt": ["Arzt", "Praxis", "Zahnarzt", "Medizin", "Klinik", "Gesundheit"],
    "anwalt": ["Anwalt", "Rechtsanwalt", "Kanzlei", "Notar", "Steuerberater", "Wirtschaftsprüfer"],
    "immobilien": ["Immobilien", "Makler", "Immobilienmakler", "Hausverwaltung", "Bauträger"],
    "marketing": ["Marketing", "Werbeagentur", "Marketingagentur", "PR Agentur", "Designagentur"],
    "produktion": ["Produktion", "Fertigung", "Industrie", "Maschinenbau", "Hersteller", "Fabrik"],
    "einzelhandel": ["Einzelhandel", "Laden", "Geschäft", "Handel", "Fachgeschäft", "Retail"],
    "auto": ["Autohaus", "Kfz", "Autowerkstatt", "Fahrzeug", "Automotive"],
    "pflege": ["Pflege", "Pflegedienst", "Altenpflege", "Sozialdienst", "Ambulanter Pflegedienst"],
}


def expand_queries(base_query: str) -> List[str]:
    """Erweitert eine Suchanfrage mit Branchen-Synonymen."""
    queries = [base_query.strip()]
    q_lower = base_query.lower()

    for key, synonyms in INDUSTRY_SYNONYMS.items():
        if key in q_lower or any(s.lower() in q_lower for s in synonyms):
            queries.extend(synonyms)
            break

    first_word = base_query.split()[0] if base_query.split() else base_query
    queries.extend([
        f"{first_word}unternehmen",
        f"{first_word} firma",
        f"{first_word} betrieb",
    ])

    seen: set[str] = set()
    unique: List[str] = []
    for q in queries:
        q_clean = q.strip()
        key = q_clean.lower()
        if q_clean and key not in seen:
            seen.add(key)
            unique.append(q_clean)
    return unique


def _dedupe_key(place: PlaceResult) -> str:
    if place.place_id:
        return f"id:{place.place_id}"
    if place.website:
        from urllib.parse import urlparse
        domain = urlparse(place.website).netloc.lower().removeprefix("www.")
        if domain:
            return f"domain:{domain}"
    return f"name:{place.company_name.lower()}"


async def search_places_deep(
    query: str,
    location: str = "Deutschland",
    max_results: int = 300,
    deep_search: bool = True,
    radius_km: Optional[int] = None,
    api_key: Optional[str] = None,
) -> List[PlaceResult]:
    """Mehrere Suchanfragen mit Synonymen – bis zu max_results unique Treffer."""
    queries = expand_queries(query) if deep_search else [query]
    seen: set[str] = set()
    combined: List[PlaceResult] = []
    per_query_max = 60

    center_coords = None
    if radius_km:
        center_coords = await geocode_location(location, api_key or settings.google_places_api_key)

    for q in queries:
        if len(combined) >= max_results:
            break

        batch = await search_places(
            query=q,
            location=location,
            max_results=per_query_max,
            radius_km=radius_km,
            center_coords=center_coords,
            api_key=api_key,
        )

        if batch and batch[0].errors:
            if not combined:
                return batch
            continue

        for place in batch:
            key = _dedupe_key(place)
            if key not in seen:
                seen.add(key)
                combined.append(place)
                if len(combined) >= max_results:
                    break

        await asyncio.sleep(0.3)

    return combined


@dataclass
class PlacesPage:
    places: List[PlaceResult]
    next_page_token: Optional[str]


async def fetch_discover_page(
    query: str, location: str, *, page_token: Optional[str] = None,
    page_size: int = 20, center_coords: Optional[Tuple[float, float]] = None,
    radius_km: Optional[int] = None,
) -> PlacesPage:
    """One bounded, retryable page. Never discard a previous persisted page."""
    from app.core.exceptions import AppError
    key = settings.google_places_api_key.strip()
    if not key:
        raise AppError("Die Unternehmenssuche ist derzeit nicht eingerichtet.", code="places_not_configured", status_code=503)
    body = {"textQuery": f"{query} in {location}, Deutschland", "languageCode": "de", "regionCode": "DE", "pageSize": page_size}
    if page_token:
        body["pageToken"] = page_token
    if radius_km:
        if not center_coords:
            raise AppError("Der Suchort konnte nicht aufgelöst werden. Bitte Ort oder Postleitzahl präzisieren.", code="geocoding_failed", status_code=422)
        body["locationBias"] = {"circle": {"center": {"latitude": center_coords[0], "longitude": center_coords[1]},
                                              "radius": min(radius_km * 1000, MAX_BIAS_RADIUS_M)}}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(PLACES_SEARCH_URL, headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK}, json=body)
    except httpx.HTTPError as exc:
        raise AppError("Die Datenquelle ist vorübergehend nicht erreichbar. Bereits gespeicherte Treffer bleiben erhalten.", code="places_unavailable", status_code=503) from exc
    if response.status_code != 200:
        codes = {400: ("places_invalid_request", "Die Datenquelle konnte die Suche nicht verarbeiten. Bitte Suche prüfen oder erneut starten."),
                 401: ("places_not_authorized", "Die Datenquelle ist derzeit nicht freigeschaltet."),
                 403: ("places_not_authorized", "Die Datenquelle ist derzeit nicht freigeschaltet."),
                 429: ("places_quota_exceeded", "Das Kontingent der Datenquelle ist vorübergehend erreicht. Bitte später fortsetzen.")}
        code, message = codes.get(response.status_code, ("places_unavailable", "Die Datenquelle ist vorübergehend nicht erreichbar. Bitte später fortsetzen."))
        raise AppError(message, code=code, status_code=503)
    try:
        data = response.json()
        raw_places = data.get("places", [])
        if not isinstance(raw_places, list):
            raise ValueError("invalid places")
        places = [_place_to_result(raw) for raw in raw_places]
        places = [p for p in places if p.place_id and p.country_code == "DE" and p.business_status != "CLOSED_PERMANENTLY"
                  and (not radius_km or (p.latitude is not None and p.longitude is not None
                                        and _within_radius(p, center_coords, radius_km * 1000)))]
        return PlacesPage(places, data.get("nextPageToken") or None)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise AppError("Die Datenquelle hat eine ungültige Antwort geliefert. Bitte später fortsetzen.", code="places_invalid_response", status_code=503) from exc
