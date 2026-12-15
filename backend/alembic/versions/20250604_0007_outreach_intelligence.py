"""Outreach: Suppressions, Open-Score, Signale.

Revision ID: 20250604_0007
Revises: 20250604_0006
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0007"
down_revision: Union[str, None] = "20250604_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    suppression_reason = postgresql.ENUM(
        "auto_reply",
        "bounce",
        "unsubscribe",
        "manual",
        name="emailsuppressionreason",
    )
    suppression_reason.create(op.get_bind(), checkfirst=True)
    reason_col = postgresql.ENUM(
        "auto_reply",
        "bounce",
        "unsubscribe",
        "manual",
        name="emailsuppressionreason",
        create_type=False,
    )

    op.create_table(
        "email_suppressions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=True),
        sa.Column("campaign_id", sa.Integer(), nullable=True),
        sa.Column("reason", reason_col, nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_suppression_tenant_email"),
    )
    op.create_index("ix_suppression_tenant", "email_suppressions", ["tenant_id"])

    op.add_column(
        "email_campaign_enrollments",
        sa.Column("open_score", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "email_campaign_enrollments",
        sa.Column("auto_reply_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "email_campaign_enrollments",
        sa.Column("blacklisted_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("email_campaign_enrollments", "blacklisted_at")
    op.drop_column("email_campaign_enrollments", "auto_reply_at")
    op.drop_column("email_campaign_enrollments", "open_score")
    op.drop_table("email_suppressions")
    postgresql.ENUM(name="emailsuppressionreason").drop(op.get_bind(), checkfirst=True)
