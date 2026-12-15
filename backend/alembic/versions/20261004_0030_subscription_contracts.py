"""Retain subscription contractual declarations and confirmation evidence."""
from alembic import op
import sqlalchemy as sa
revision = '20261004_0030'
down_revision = '20261004_0029'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('subscription_contracts',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('tenant_id', sa.Uuid(), sa.ForeignKey('tenants.id'), nullable=False),
        sa.Column('checkout_attempt_id', sa.String(36), nullable=False, unique=True),
        sa.Column('terms_version', sa.String(64), nullable=False),
        sa.Column('evidence_json', sa.JSON(), nullable=False),
        sa.Column('stripe_session_id', sa.String(128)),
        sa.Column('stripe_subscription_id', sa.String(128)),
        sa.Column('confirmation_email', sa.String(320)),
        sa.Column('confirmed_at', sa.DateTime()),
        sa.Column('confirmation_sent_at', sa.DateTime()),
        sa.Column('confirmation_status', sa.String(24), nullable=False, server_default='pending'),
        sa.Column('confirmation_claim', sa.String(36)),
        sa.Column('confirmation_attempt_started_at', sa.DateTime()),
        sa.Column('confirmation_attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('confirmation_error', sa.Text()),
        sa.Column('created_at', sa.DateTime(), nullable=False))
    op.create_index('ix_subscription_contracts_tenant_id', 'subscription_contracts', ['tenant_id'])


def downgrade():
    op.drop_table('subscription_contracts')
