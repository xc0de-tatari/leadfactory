"""Cancellation operator inbox. Read-only by default; never changes Stripe.

Run from backend: python -m scripts.cancellation_inbox
--show UUID displays the original declaration for contract/identity review.
--retry-pending sends only never-started receipts/notifications.
--reviewed-requeue UUID --channel customer|operator --operator NAME requires
provider reconciliation first; it may cause a repeated email.
Use --resolve UUID --effective-date YYYY-MM-DD --operator NAME
--subscription-action-completed only AFTER verifying and processing the request
in the actual subscription system. Recordkeeping does not cancel an account.
"""
import argparse
import asyncio
from datetime import date, datetime, timedelta
from uuid import UUID
from sqlalchemy import select, or_
from app.core.database import AsyncSessionLocal
from app.models.cancellation_request import CancellationRequest
from app.services.cancellation_service import send_cancellation_receipt


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--show', type=UUID)
    parser.add_argument('--retry-pending', action='store_true')
    parser.add_argument('--reviewed-requeue', type=UUID)
    parser.add_argument('--channel', choices=['customer', 'operator', 'resolution'])
    parser.add_argument('--resolve', type=UUID)
    parser.add_argument('--effective-date', type=date.fromisoformat)
    parser.add_argument('--operator')
    parser.add_argument('--verified-subscription-reference')
    parser.add_argument('--subscription-action-completed', action='store_true')
    args = parser.parse_args()
    if args.resolve and not (args.effective_date and args.operator and args.subscription_action_completed and args.verified_subscription_reference):
        parser.error('Resolution requires effective date, operator and completed subscription action attestation.')
    if args.reviewed_requeue and not (args.channel and args.operator):
        parser.error('Reviewed requeue requires channel and operator.')
    async with AsyncSessionLocal() as db:
        reference = args.show or args.resolve or args.reviewed_requeue
        if reference:
            record = await db.get(CancellationRequest, reference)
            if not record:
                parser.error('Cancellation reference not found.')
            if args.show:
                print(record.receipt_text)
                print(f'Handling: {record.handling_status}; customer email: {record.customer_email_status}; operator email: {record.operator_email_status}')
            if args.reviewed_requeue:
                field = args.channel+'_email_status'
                if getattr(record, field) not in ('unknown', 'sending'):
                    parser.error('Only unknown/interrupted outcomes can be requeued after review.')
                started = getattr(record, args.channel+'_email_started_at')
                if getattr(record, field) == 'sending' and started and datetime.utcnow()-started < timedelta(minutes=5):
                    parser.error('Email attempt is still active; wait and reconcile provider outcome first.')
                setattr(record, field, 'pending')
                setattr(record, args.channel+'_email_claim', None)
                evidence = dict(record.resolution_json or {})
                evidence.setdefault('email_reviews', []).append({'channel': args.channel, 'operator': args.operator, 'at': datetime.utcnow().isoformat()})
                record.resolution_json = evidence
                await db.commit()
                print('Reviewed receipt requeued. --retry-pending sends it.')
            if args.resolve:
                if record.handling_status == 'processed':
                    parser.error('Already processed; do not overwrite an existing resolution. Review its audit evidence.')
                record.handling_status = 'processed'
                record.resolution_json = {**(record.resolution_json or {}), 'operator': args.operator,
                    'effective_end_date': args.effective_date.isoformat(), 'processed_at': datetime.utcnow().isoformat(),
                    'subscription_action_completed': True,
                    'verified_subscription_reference': args.verified_subscription_reference}
                await db.commit()
                accepted = await send_cancellation_receipt(db, record.id, 'resolution')
                print(f'Processing recorded; final confirmation provider acceptance={accepted}. No Stripe action performed by this tool.')
            return
        rows = list((await db.execute(select(CancellationRequest).where(
            or_(CancellationRequest.handling_status == 'received',
                CancellationRequest.customer_email_status != 'accepted',
                CancellationRequest.operator_email_status != 'accepted',
                CancellationRequest.resolution_email_status != 'accepted')
        ).order_by(CancellationRequest.received_at).limit(100))).scalars())
        for row in rows:
            if args.retry_pending:
                await send_cancellation_receipt(db, row.id, 'customer')
                await send_cancellation_receipt(db, row.id, 'operator')
                if row.handling_status == 'processed':
                    await send_cancellation_receipt(db, row.id, 'resolution')
                await db.refresh(row)
            print(f'{row.id} received={row.received_at.isoformat()} customer={row.customer_email_status} operator={row.operator_email_status} resolution={row.resolution_email_status}')


if __name__ == '__main__':
    asyncio.run(main())
