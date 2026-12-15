"""E-Mail-Versand: dry_run (Dev), Resend (empfohlen) oder Amazon SES."""

from __future__ import annotations

import logging
from typing import Optional

from app.core.config import settings

log = logging.getLogger("leadfactory.email")


async def send_email(
    *,
    to_email: str,
    from_email: str,
    from_name: str,
    subject: str,
    body_html: str,
    body_text: Optional[str] = None,
    delivery_metadata: Optional[dict] = None,
) -> tuple[bool, Optional[str]]:
    mode = settings.email_dispatch_mode.lower()
    source = f"{from_name} <{from_email}>" if from_name else from_email

    if mode == "dry_run":
        log.info(
            "DRY-RUN email to=%s from=%s subject=%s",
            to_email,
            source,
            subject[:80],
        )
        return True, None

    if mode == "resend":
        from app.services.resend_client import send_via_resend

        return await send_via_resend(
            to_email=to_email,
            from_email=from_email,
            from_name=from_name,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            delivery_metadata=delivery_metadata,
        )

    if mode == "ses":
        return await _send_ses(
            to_email=to_email,
            from_email=from_email,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
        )

    return False, f"Unknown EMAIL_DISPATCH_MODE: {mode}"


async def _send_ses(
    *,
    to_email: str,
    from_email: str,
    subject: str,
    body_html: str,
    body_text: Optional[str],
) -> tuple[bool, Optional[str]]:
    if not settings.aws_access_key_id or not settings.aws_secret_access_key:
        return False, "AWS credentials missing (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY)"

    try:
        import asyncio

        def _sync_send():
            import boto3

            client = boto3.client(
                "ses",
                region_name=settings.aws_ses_region,
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
            )
            body: dict = {"Html": {"Data": body_html, "Charset": "UTF-8"}}
            if body_text:
                body["Text"] = {"Data": body_text, "Charset": "UTF-8"}
            return client.send_email(
                Source=from_email,
                Destination={"ToAddresses": [to_email]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": body,
                },
            )

        await asyncio.to_thread(_sync_send)
        return True, None
    except Exception as exc:
        log.exception("SES send failed")
        return False, str(exc)[:500]
