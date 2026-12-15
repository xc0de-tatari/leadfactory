"""Kampagnen-Planung: Startdatum, Scheduler-Status scheduled.

Revision ID: 20250604_0017
Revises: 20250604_0016
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0017"
down_revision: Union[str, None] = "20250604_0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE campaignstatus ADD VALUE IF NOT EXISTS 'scheduled'")
    op.add_column(
        "email_campaigns",
        sa.Column("scheduled_start_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "email_campaigns",
        sa.Column("scheduled_end_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "email_campaigns",
        sa.Column("auto_activate", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column(
        "email_campaigns",
        sa.Column("planned_via", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_email_campaigns_scheduled_start",
        "email_campaigns",
        ["tenant_id", "scheduled_start_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_email_campaigns_scheduled_start", table_name="email_campaigns")
    op.drop_column("email_campaigns", "planned_via")
    op.drop_column("email_campaigns", "auto_activate")
    op.drop_column("email_campaigns", "scheduled_end_at")
    op.drop_column("email_campaigns", "scheduled_start_at")
