"""Persist shop confirmation attempts separately from download availability."""
from alembic import op
import sqlalchemy as sa
revision = '20261004_0031'
down_revision = '20261004_0030'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('database_orders', sa.Column('confirmation_status', sa.String(24), nullable=False, server_default='pending'))
    op.add_column('database_orders', sa.Column('confirmation_attempts', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('database_orders', sa.Column('confirmation_sent_at', sa.DateTime(), nullable=True))
    op.add_column('database_orders', sa.Column('confirmation_error', sa.Text(), nullable=True))
    op.add_column('database_orders', sa.Column('confirmation_claim', sa.String(64), nullable=True))
    op.add_column('database_orders', sa.Column('confirmation_lease_until', sa.DateTime(), nullable=True))
    # Historical ready orders may already have received mail; never resend blindly.
    op.execute("UPDATE database_orders SET confirmation_status='legacy_unverified' WHERE status='ready'")


def downgrade():
    for name in ['confirmation_lease_until', 'confirmation_claim', 'confirmation_error', 'confirmation_sent_at', 'confirmation_attempts', 'confirmation_status']:
        op.drop_column('database_orders', name)
