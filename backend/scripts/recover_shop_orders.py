"""From backend: python -m scripts.recover_shop_orders [--notify] [--include-failed].
Apply migrations first. Recovers PAID and expired FULFILLING orders. Never charges.
FAILED orders require --include-failed after operator review/correction.
Email failure never revokes the download. No emails sent unless --notify is set.
"""
import argparse
import asyncio
from datetime import datetime
from sqlalchemy import or_, and_, update
from app.core.database import AsyncSessionLocal
from app.models.database_order import DatabaseOrder
from app.services.database_shop_service import recover_database_orders, retry_order_confirmations


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notify", action="store_true", help="Send delivery/failure emails")
    parser.add_argument("--include-failed", action="store_true", help="Retry reviewed paid failures")
    parser.add_argument("--retry-confirmations", action="store_true", help="Send pending/rejected confirmations for READY paid orders; unknown outcomes require review")
    parser.add_argument("--reviewed-retry-confirmation", metavar="ORDER_NUMBER", help="After provider reconciliation only: requeue one unknown/historical confirmation; may resend a message")
    args = parser.parse_args()
    async with AsyncSessionLocal() as db:
        if args.reviewed_retry_confirmation:
            result = await db.execute(update(DatabaseOrder).where(
                DatabaseOrder.order_number == args.reviewed_retry_confirmation,
                DatabaseOrder.status == 'ready', DatabaseOrder.paid_at.is_not(None),
                or_(DatabaseOrder.confirmation_status.in_(['unknown', 'legacy_unverified']),
                    and_(DatabaseOrder.confirmation_status == 'sending',
                         DatabaseOrder.confirmation_lease_until < datetime.utcnow())),
            ).values(confirmation_status='pending', confirmation_claim=None, confirmation_lease_until=None))
            await db.commit()
            print(f"Requeued {result.rowcount} reviewed confirmation(s). Use --retry-confirmations to send.")
        count = await recover_database_orders(db, notify=args.notify, include_failed=args.include_failed)
        print(f"Recovered {count} orders (maximum 100 per run).")
        if args.retry_confirmations:
            sent = await retry_order_confirmations(db)
            print(f"Provider accepted {sent} confirmations (maximum 100 per run).")


if __name__ == "__main__":
    asyncio.run(main())
