"""Always-accessible cancellation declarations; no account lookup or Stripe mutation."""
import logging
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import get_db
from app.schemas.cancellation import CancellationSubmission
from app.services.cancellation_service import receive_cancellation, send_cancellation_receipt, public_receipt

router = APIRouter(prefix='/api/cancellations', tags=['cancellations'])
log = logging.getLogger('leadfactory.cancellations')


async def deliver_receipts(engine, record_id):
    # Independent sessions: receipt remains valid if the client disconnects or mail stalls.
    factory = async_sessionmaker(engine, expire_on_commit=False)
    for channel in ('customer', 'operator'):
        async with factory() as db:
            try:
                await send_cancellation_receipt(db, record_id, channel)
            except Exception:
                # Pending/interrupted records remain visible in the operator inbox.
                log.warning('Cancellation receipt delivery needs review reference=%s channel=%s', record_id, channel)



@router.post('')
async def submit_cancellation(body: CancellationSubmission, request: Request, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    record = await receive_cancellation(db, body, request.client.host if request.client else 'unknown')
    # Return the durable receipt immediately; notification latency never hides receipt.
    background_tasks.add_task(deliver_receipts, db.bind, record.id)
    return public_receipt(record)
