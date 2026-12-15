"""Versioned consent evidence for immediate digital database delivery."""
from datetime import datetime, timezone
from pathlib import Path
from app.core.exceptions import AppError

TERMS_VERSION = "2026-10-04-v1"
CONSENT_TEXTS = {
    "terms_accepted": "Ich akzeptiere die Bedingungen für den Datenbankkauf und habe die Widerrufsbelehrung gelesen.",
    "immediate_delivery": "Ich stimme ausdrücklich zu, dass vor Ablauf der Widerrufsfrist mit der Bereitstellung der digitalen Datenbank begonnen wird.",
    "withdrawal_acknowledged": "Ich bestätige meine Kenntnis, dass ich durch diese Zustimmung mit Beginn der Vertragserfüllung mein Widerrufsrecht verliere, sofern mir die gesetzlich erforderliche Vertragsbestätigung zur Verfügung gestellt wurde.",
}

def acceptance_snapshot(*, terms_version, terms_accepted, immediate_delivery, withdrawal_acknowledged):
    if terms_version != TERMS_VERSION or any(value is not True for value in (terms_accepted, immediate_delivery, withdrawal_acknowledged)):
        raise AppError("Bitte bestätigen Sie die aktuellen Kaufbedingungen und die sofortige digitale Bereitstellung.", code="checkout_consent_required", status_code=422)
    return {"terms_version": TERMS_VERSION, "accepted_at": datetime.now(timezone.utc).isoformat(),
            "consents": {key: {"accepted": True, "text": text} for key, text in CONSENT_TEXTS.items()},
            "price_basis": "gross", "currency": "eur",
            "purchase_conditions": Path(__file__).with_name("consumer_terms.txt").read_text(encoding="utf-8")}

def acceptance_confirmation(order):
    evidence = (order.filters_json or {}).get("_checkout_acceptance")
    if not evidence:
        return ""
    statements = "\n".join(item["text"] for item in evidence["consents"].values())
    return evidence.get("purchase_conditions", "") + "\n\n" + f"Ihre ausdrücklichen Erklärungen vom {evidence['accepted_at']} (Fassung {evidence['terms_version']}):\n{statements}"
