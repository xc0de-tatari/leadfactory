"""Public cancellation receipt inbox; backend-only access, no automatic Stripe changes."""
from alembic import op
import sqlalchemy as sa
revision = '20261004_0033'
down_revision = '20261004_0032'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('cancellation_requests',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('payload_hash', sa.String(64), nullable=False),
        sa.Column('payload_json', sa.JSON(), nullable=False),
        sa.Column('email_hash', sa.String(64), nullable=False),
        sa.Column('network_hash', sa.String(64), nullable=False),
        sa.Column('received_at', sa.DateTime(), nullable=False),
        sa.Column('receipt_text', sa.Text(), nullable=False),
        sa.Column('handling_status', sa.String(24), nullable=False, server_default='received'),
        sa.Column('customer_email_status', sa.String(24), nullable=False, server_default='pending'),
        sa.Column('operator_email_status', sa.String(24), nullable=False, server_default='pending'),
        sa.Column('customer_email_started_at', sa.DateTime()),
        sa.Column('operator_email_started_at', sa.DateTime()),
        sa.Column('resolution_email_status', sa.String(24), nullable=False, server_default='pending'),
        sa.Column('resolution_email_started_at', sa.DateTime()),
        sa.Column('customer_email_claim', sa.String(36)),
        sa.Column('operator_email_claim', sa.String(36)),
        sa.Column('resolution_email_claim', sa.String(36)),
        sa.Column('resolution_json', sa.JSON()))
    for column in ('received_at', 'email_hash', 'network_hash'):
        op.create_index('ix_cancellation_requests_'+column, 'cancellation_requests', [column])
    if op.get_bind().dialect.name == 'postgresql':
        op.execute('ALTER TABLE cancellation_requests ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table('cancellation_requests')
