"""Antwort-Deduplizierung (Resend) + unmatched Inbound-Log.

Revision ID: 20250604_0015
Revises: 20250604_0014
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0015"
down_revision: Union[str, None] = "20250604_0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "campaign_lead_replies",
        sa.Column("source_key", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "campaign_lead_replies",
        sa.Column("message_id", sa.String(length=500), nullable=True),
    )
    op.create_index(
        "uq_campaign_lead_replies_source",
        "campaign_lead_replies",
        ["tenant_id", "source_key"],
        unique=True,
        postgresql_where=sa.text("source_key IS NOT NULL"),
    )

    op.create_table(
        "campaign_inbound_unmatched",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_key", sa.String(length=200), nullable=False),
        sa.Column("from_email", sa.String(length=320), nullable=False),
        sa.Column("to_emails", sa.JSON(), nullable=True),
        sa.Column("subject", sa.String(length=500), nullable=True),
        sa.Column("body_preview", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_campaign_inbound_unmatched_source",
        "campaign_inbound_unmatched",
        ["source_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_campaign_inbound_unmatched_source", table_name="campaign_inbound_unmatched")
    op.drop_table("campaign_inbound_unmatched")
    op.drop_index("uq_campaign_lead_replies_source", table_name="campaign_lead_replies")
    op.drop_column("campaign_lead_replies", "message_id")
    op.drop_column("campaign_lead_replies", "source_key")
