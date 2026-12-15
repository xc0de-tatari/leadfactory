"""Tenant-Billing: Plan, Monatskontingente Discover & Outreach.

Revision ID: 20250604_0020
Revises: 20250604_0019
"""

from alembic import op
import sqlalchemy as sa

revision = "20250604_0020"
down_revision = "20250604_0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("plan_slug", sa.String(length=32), nullable=False, server_default="growth"))
    op.add_column("tenants", sa.Column("billing_period_start", sa.Date(), nullable=True))
    op.add_column("tenants", sa.Column("discover_used", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tenants", sa.Column("mails_sent_period", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tenants", sa.Column("trial_ends_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("tenants", "trial_ends_at")
    op.drop_column("tenants", "mails_sent_period")
    op.drop_column("tenants", "discover_used")
    op.drop_column("tenants", "billing_period_start")
    op.drop_column("tenants", "plan_slug")
