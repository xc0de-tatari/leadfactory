"""Kampagnen-Antworten + Pipeline-Status „waiting“ (Gewartet).

Revision ID: 20250604_0014
Revises: 20250604_0013
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0014"
down_revision: Union[str, None] = "20250604_0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE leadstatus ADD VALUE IF NOT EXISTS 'waiting'")
    op.execute("ALTER TYPE notificationkind ADD VALUE IF NOT EXISTS 'campaign_reply'")

    op.add_column(
        "email_campaign_enrollments",
        sa.Column("replied_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_email_campaign_enrollments_replied_at",
        "email_campaign_enrollments",
        ["tenant_id", "replied_at"],
    )

    op.create_table(
        "campaign_lead_replies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=True),
        sa.Column("enrollment_id", sa.Integer(), nullable=True),
        sa.Column("from_email", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("body_html", sa.Text(), nullable=True),
        sa.Column("is_auto_reply", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["email_campaign_enrollments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_campaign_lead_replies_lead", "campaign_lead_replies", ["lead_id"])
    op.create_index("ix_campaign_lead_replies_tenant", "campaign_lead_replies", ["tenant_id", "received_at"])


def downgrade() -> None:
    op.drop_index("ix_campaign_lead_replies_tenant", table_name="campaign_lead_replies")
    op.drop_index("ix_campaign_lead_replies_lead", table_name="campaign_lead_replies")
    op.drop_table("campaign_lead_replies")
    op.drop_index("ix_email_campaign_enrollments_replied_at", table_name="email_campaign_enrollments")
    op.drop_column("email_campaign_enrollments", "replied_at")
