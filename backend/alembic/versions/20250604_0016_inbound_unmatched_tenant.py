"""Unmatched Inbound: Mandant + voller Mail-Inhalt.

Revision ID: 20250604_0016
Revises: 20250604_0015
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0016"
down_revision: Union[str, None] = "20250604_0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "campaign_inbound_unmatched",
        sa.Column("tenant_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "campaign_inbound_unmatched",
        sa.Column("body_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "campaign_inbound_unmatched",
        sa.Column("body_html", sa.Text(), nullable=True),
    )
    op.add_column(
        "campaign_inbound_unmatched",
        sa.Column("received_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_campaign_inbound_unmatched_tenant",
        "campaign_inbound_unmatched",
        ["tenant_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_campaign_inbound_unmatched_tenant", table_name="campaign_inbound_unmatched")
    op.drop_column("campaign_inbound_unmatched", "received_at")
    op.drop_column("campaign_inbound_unmatched", "body_html")
    op.drop_column("campaign_inbound_unmatched", "body_text")
    op.drop_column("campaign_inbound_unmatched", "tenant_id")
