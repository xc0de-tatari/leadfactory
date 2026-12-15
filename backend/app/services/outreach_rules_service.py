"""Tenant-spezifische Outreach-Regeln: kompilieren & anwenden."""

from __future__ import annotations

import re
import uuid
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outreach_rule import OutreachDetectionRule, OutreachRuleKind

# Fallback wenn keine DB-Regeln
_DEFAULT_AUTO_REPLY = re.compile(
    r"(out\s*of\s*office|automatic\s+reply|auto[-\s]?reply|abwesenheit|"
    r"automatische\s+antwort|vacation\s+reply|away\s+from\s+the\s+office|"
    r"nicht\s+im\s+büro|nicht\s+erreichbar)",
    re.I,
)
_DEFAULT_BOUNCE = re.compile(
    r"(bounce|undeliver|mailbox\s+full|user\s+unknown|550\s|553\s|"
    r"rejected|delivery\s+failed|mailer-daemon)",
    re.I,
)

DEFAULT_RULE_SEEDS = [
    (
        OutreachRuleKind.AUTO_REPLY,
        "Auto-Reply (EN)",
        r"out\s*of\s*office|automatic\s+reply|auto[-\s]?reply|vacation\s+reply",
        10,
    ),
    (
        OutreachRuleKind.AUTO_REPLY,
        "Abwesenheit (DE)",
        r"abwesenheit|automatische\s+antwort|nicht\s+im\s+büro|nicht\s+erreichbar",
        20,
    ),
    (
        OutreachRuleKind.BOUNCE,
        "Bounce / Zustellfehler",
        r"bounce|undeliver|mailbox\s+full|user\s+unknown|550\s|553\s|delivery\s+failed|mailer-daemon",
        10,
    ),
    (
        OutreachRuleKind.BLACKLIST_DOMAIN,
        "Keine Werbung (DE)",
        r"keine\s+werbung|no\s+advertising|newsletter\s+abmelden",
        30,
    ),
]


def _compile_patterns(parts: List[str]) -> Optional[re.Pattern]:
    if not parts:
        return None
    try:
        combined = "|".join(f"(?:{p})" for p in parts)
        return re.compile(combined, re.I)
    except re.error:
        return None


async def get_tenant_rules(
    db: AsyncSession, tenant_id: uuid.UUID
) -> List[OutreachDetectionRule]:
    result = await db.execute(
        select(OutreachDetectionRule)
        .where(OutreachDetectionRule.tenant_id == tenant_id)
        .order_by(OutreachDetectionRule.priority.asc(), OutreachDetectionRule.id.asc())
    )
    return list(result.scalars().all())


async def ensure_default_rules(db: AsyncSession, tenant_id: uuid.UUID) -> List[OutreachDetectionRule]:
    existing = await get_tenant_rules(db, tenant_id)
    if existing:
        return existing
    for kind, label, pattern, priority in DEFAULT_RULE_SEEDS:
        db.add(
            OutreachDetectionRule(
                tenant_id=tenant_id,
                rule_kind=kind,
                label=label,
                pattern=pattern,
                enabled=True,
                priority=priority,
            )
        )
    await db.flush()
    return await get_tenant_rules(db, tenant_id)


def build_classifiers(
    rules: List[OutreachDetectionRule],
) -> Tuple[re.Pattern, re.Pattern, List[re.Pattern], List[re.Pattern]]:
    auto_parts: List[str] = []
    bounce_parts: List[str] = []
    bl_email: List[re.Pattern] = []
    bl_domain: List[re.Pattern] = []

    for rule in rules:
        if not rule.enabled:
            continue
        if rule.rule_kind == OutreachRuleKind.AUTO_REPLY:
            auto_parts.append(rule.pattern)
        elif rule.rule_kind == OutreachRuleKind.BOUNCE:
            bounce_parts.append(rule.pattern)
        elif rule.rule_kind == OutreachRuleKind.BLACKLIST_EMAIL:
            compiled = _compile_patterns([rule.pattern])
            if compiled:
                bl_email.append(compiled)
        elif rule.rule_kind == OutreachRuleKind.BLACKLIST_DOMAIN:
            compiled = _compile_patterns([rule.pattern])
            if compiled:
                bl_domain.append(compiled)

    auto_re = _compile_patterns(auto_parts) or _DEFAULT_AUTO_REPLY
    bounce_re = _compile_patterns(bounce_parts) or _DEFAULT_BOUNCE
    return auto_re, bounce_re, bl_email, bl_domain


async def get_classifiers_for_tenant(
    db: AsyncSession, tenant_id: uuid.UUID
) -> Tuple[re.Pattern, re.Pattern, List[re.Pattern], List[re.Pattern]]:
    rules = await ensure_default_rules(db, tenant_id)
    return build_classifiers(rules)


def classify_message(
    msg: Optional[str],
    *,
    auto_re: re.Pattern,
    bounce_re: re.Pattern,
    bl_email: List[re.Pattern],
    bl_domain: List[re.Pattern],
) -> Optional[str]:
    if not msg:
        return None
    for pat in bl_email:
        if pat.search(msg):
            return "blacklist_email"
    for pat in bl_domain:
        if pat.search(msg):
            return "blacklist_domain"
    if auto_re.search(msg):
        return "auto_reply"
    if bounce_re.search(msg):
        return "bounce"
    return None


def email_matches_blacklist_rules(
    email: str,
    *,
    bl_email: List[re.Pattern],
    bl_domain: List[re.Pattern],
) -> bool:
    norm = email.strip().lower()
    for pat in bl_email:
        if pat.search(norm):
            return True
    domain = norm.split("@")[-1] if "@" in norm else norm
    for pat in bl_domain:
        if pat.search(domain):
            return True
    return False
