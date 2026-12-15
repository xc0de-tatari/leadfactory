"""Deutsche B2B-Anrede — korrekt: Herr / Frau / Damen und Herren (nie falsch raten)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

# Häufige deutsche Vornamen (Erweiterung jederzeit möglich)
_FEMALE_FIRST = frozenset({
    "anna", "maria", "julia", "sarah", "laura", "lisa", "sandra", "petra", "monika",
    "sabine", "andrea", "claudia", "nicole", "stefanie", "stephanie", "katharina",
    "christina", "melanie", "jessica", "jennifer", "susanne", "birgit", "gabriele",
    "helga", "ingrid", "ursula", "renate", "barbara", "elke", "karin", "heike",
    "silke", "tanja", "yvonne", "nadine", "carina", "sophie", "emma", "mia", "hannah",
    "leonie", "lina", "marie", "luisa", "theresa", "franziska", "alexandra", "eva",
    "martina", "sonja", "beate", "dagmar", "kerstin", "manuela", "regina", "ute",
    "antje", "britta", "daniela", "diana", "esther", "heidi", "ilse", "jutta",
    "katrin", "margit", "maren", "nina", "ramona", "silvia", "svenja", "vanessa",
    "verena", "waltraud", "bettina", "corinna", "anke", "astrid", "brigitte",
})

_MALE_FIRST = frozenset({
    "max", "peter", "klaus", "thomas", "michael", "andreas", "stefan", "martin",
    "christian", "daniel", "markus", "alexander", "florian", "tobias", "sebastian",
    "matthias", "jürgen", "juergen", "hans", "werner", "wolfgang", "helmut", "horst",
    "gerhard", "günter", "guenter", "dieter", "manfred", "bernd", "frank", "uwe",
    "ralf", "jens", "oliver", "patrick", "philipp", "simon", "tim", "jan", "paul",
    "felix", "leon", "lukas", "jonas", "david", "benjamin", "niklas", "fabian",
    "marco", "mario", "rene", "rené", "torsten", "carsten", "dennis", "sven",
    "holger", "jörg", "joerg", "rainer", "heinz", "karl", "otto", "friedrich",
    "georg", "herbert", "joachim", "kurt", "lothar", "norbert", "rudolf", "ulrich",
    "volker", "achim", "armin", "bjoern", "björn", "clemens", "dominik", "erik",
    "gregor", "hendrik", "ingo", "jochen", "kevin", "lars", "nils", "robert",
})

_LEGAL_SUFFIXES = re.compile(
    r"\b(GmbH|UG|AG|KG|OHG|GbR|e\.?\s?K\.?|SE|PartG|mbH|&\s*Co\.?\s*KG)\b",
    re.I,
)
_MULTI_PERSON = re.compile(
    r"\b(und|sowie|sowie auch|,|/|&)\b",
    re.I,
)
_TITLE_PREFIX = re.compile(
    r"^(?:(?:sehr\s+)?geehrte(?:r|s)?\s+)?(?:(?:herr|frau|hr\.|fr\.)\s+)?"
    r"(?:(?:dr\.?|prof\.?|dipl\.?-?\s*\w+|ing\.?)\s+)*",
    re.I,
)
_HERR_FRAU_PREFIX = re.compile(r"^(?:herr|frau|hr\.|fr\.)\s+", re.I)


class SalutationStyle(str, Enum):
    FORMAL = "formal"  # Sehr geehrter Herr Müller
    NEUTRAL = "neutral"  # bei unbekanntem Geschlecht: Damen und Herren


@dataclass(frozen=True)
class SalutationResult:
    anrede: str
    anrede_komma: str
    geschlecht: str  # male | female | unknown | plural
    vorname: Optional[str]
    nachname: Optional[str]
    kontakt_raw: Optional[str]
    reason: str  # für UI / Debug

    def to_merge_dict(self) -> dict[str, str]:
        return {
            "anrede": self.anrede,
            "anrede_komma": self.anrede_komma,
            "geschlecht": self.geschlecht,
            "vorname": self.vorname or "",
            "nachname": self.nachname or "",
        }


def _normalize_whitespace(s: str) -> str:
    return " ".join(s.split()).strip()


def _strip_legal(s: str) -> str:
    return _LEGAL_SUFFIXES.sub("", s).strip(" ,;-")


def _detect_gender(first: str) -> str:
    key = first.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    if key in _FEMALE_FIRST:
        return "female"
    if key in _MALE_FIRST:
        return "male"
    if key.endswith(("a", "e")) and key not in _MALE_FIRST:
        return "female"  # schwache Heuristik nur als Hint
    return "unknown"


def _parse_single_person(raw: str) -> tuple[Optional[str], Optional[str], str]:
    """(vorname, nachname, geschlecht) — ein Ansprechpartner."""
    s = _normalize_whitespace(_strip_legal(raw))
    if not s:
        return None, None, "unknown"

    s = _TITLE_PREFIX.sub("", s).strip()
    s = _HERR_FRAU_PREFIX.sub("", s).strip()

    if "," in s:
        parts = [p.strip() for p in s.split(",", 1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            left, right = parts[0], parts[1]
            if len(left.split()) == 1 and len(right.split()) == 1:
                nachname, vorname = left, right
                gender = _detect_gender(vorname)
                return vorname, nachname, gender
            return None, None, "unknown"

    tokens = s.split()
    if len(tokens) < 2:
        return None, None, "unknown"

    vorname = tokens[0]
    nachname = tokens[-1]
    if nachname.lower() in ("von", "van", "de", "zu", "der") and len(tokens) >= 3:
        nachname = tokens[-2] + " " + tokens[-1]

    gender = _detect_gender(vorname)
    return vorname, nachname, gender


def _plural_fallback(raw: Optional[str], reason: str) -> SalutationResult:
    anrede = "Sehr geehrte Damen und Herren"
    return SalutationResult(
        anrede=anrede,
        anrede_komma=f"{anrede},",
        geschlecht="plural",
        vorname=None,
        nachname=None,
        kontakt_raw=raw,
        reason=reason,
    )


def build_salutation(
    *,
    geschaeftsfuehrer: Optional[str] = None,
    contact_name: Optional[str] = None,
    contact_role: Optional[str] = None,
    company_name: Optional[str] = None,
    style: SalutationStyle = SalutationStyle.FORMAL,
) -> SalutationResult:
    """
    Priorität: contact_name (wenn GF-Rolle) → geschaeftsfuehrer → Firma → DHH.

    Nie „Sehr geehrter“ bei Frau oder umgekehrt.
    Bei Mehrpersonen, unbekanntem Geschlecht ohne Namen: Damen und Herren.
    """
    raw = _normalize_whitespace(contact_name or "") or _normalize_whitespace(
        geschaeftsfuehrer or ""
    )
    if not raw and company_name:
        return _plural_fallback(
            company_name,
            "kein Ansprechpartner — Fallback auf Firmenansprache (DHH)",
        )
    if not raw:
        return _plural_fallback(None, "kein Name verfügbar")

    if _MULTI_PERSON.search(raw):
        return _plural_fallback(raw, "mehrere Ansprechpartner erkannt")

    if "," in raw:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if len(parts) >= 2 and all(len(p.split()) >= 2 for p in parts[:2]):
            return _plural_fallback(raw, "komma-getrennte Namensliste")

    vorname, nachname, gender = _parse_single_person(raw)

    if not nachname:
        return _plural_fallback(raw, "Nachname nicht ermittelbar")

    if gender == "female":
        anrede = f"Sehr geehrte Frau {nachname}"
        return SalutationResult(
            anrede=anrede,
            anrede_komma=f"{anrede},",
            geschlecht="female",
            vorname=vorname,
            nachname=nachname,
            kontakt_raw=raw,
            reason="weiblicher Vorname erkannt",
        )

    if gender == "male":
        anrede = f"Sehr geehrter Herr {nachname}"
        return SalutationResult(
            anrede=anrede,
            anrede_komma=f"{anrede},",
            geschlecht="male",
            vorname=vorname,
            nachname=nachname,
            kontakt_raw=raw,
            reason="männlicher Vorname erkannt",
        )

    if style == SalutationStyle.NEUTRAL:
        anrede = f"Guten Tag, {vorname or nachname}"
        return SalutationResult(
            anrede=anrede,
            anrede_komma=f"{anrede},",
            geschlecht="unknown",
            vorname=vorname,
            nachname=nachname,
            kontakt_raw=raw,
            reason="Geschlecht unbekannt — neutrale Anrede",
        )

    return _plural_fallback(
        raw,
        "Geschlecht nicht sicher — sicherer Fallback Damen und Herren",
    )


def salutation_for_lead(lead) -> SalutationResult:
    """Lead-ORM-Objekt oder dict-ähnlich."""
    role = (getattr(lead, "contact_role", None) or "").lower()
    contact = getattr(lead, "contact_name", None)
    gf = getattr(lead, "geschaeftsfuehrer", None)
    company = getattr(lead, "company_name", None)

    use_contact = contact and any(
        k in role for k in ("gf", "geschäftsführer", "geschaeftsfuehrer", "inhaber", "ceo", "vorstand")
    )
    if use_contact:
        return build_salutation(
            contact_name=contact,
            geschaeftsfuehrer=gf,
            company_name=company,
        )
    return build_salutation(
        geschaeftsfuehrer=gf,
        contact_name=contact,
        company_name=company,
    )
