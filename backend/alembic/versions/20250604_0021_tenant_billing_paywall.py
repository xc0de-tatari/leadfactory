"""Billing: Paywall, Bonus-Credits, keine Trial-Nutzung mehr.

Revision ID: 20250604_0021
Revises: 20250604_0020
"""

from alembic import op
import sqlalchemy as sa

revision = "20250604_0021"
down_revision = "20250604_0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("billing_active", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "tenants",
        sa.Column("bonus_discover_credits", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "tenants",
        sa.Column("bonus_mail_credits", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "tenants",
        sa.Column("welcome_credits_granted", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # Bestehende Mandanten: bereits nutzbar (kein Paywall-Block)
    op.execute(
        "UPDATE tenants SET billing_active = true, welcome_credits_granted = true "
        "WHERE plan_slug IS NOT NULL AND plan_slug != 'pending'"
    )


def downgrade() -> None:
    op.drop_column("tenants", "welcome_credits_granted")
    op.drop_column("tenants", "bonus_mail_credits")
    op.drop_column("tenants", "bonus_discover_credits")
    op.drop_column("tenants", "billing_active")
