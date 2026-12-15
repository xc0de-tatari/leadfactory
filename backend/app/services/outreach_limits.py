"""Plattform-Obergrenzen für Resend/Versand — schützt den API-Account."""

from app.core.config import settings


def clamp_sender_daily_limit(value: int) -> int:
    cap = max(1, settings.outreach_max_sender_daily_limit)
    floor = 1
    return max(floor, min(int(value), cap))


def clamp_campaign_max_per_day(value: int) -> int:
    cap = max(1, settings.outreach_max_campaign_per_day)
    return max(1, min(int(value), cap))


def default_sender_daily_limit() -> int:
    return clamp_sender_daily_limit(settings.outreach_default_sender_daily_limit)
