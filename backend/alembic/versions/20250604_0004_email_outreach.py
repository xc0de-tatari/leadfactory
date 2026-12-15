"""Outreach queue: enrollments, outbox, sender_ids on campaigns.

Revision ID: 20250604_0004
Revises: 20250604_0003
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0004"
down_revision: Union[str, None] = "20250604_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    enrollment_status = postgresql.ENUM(
        "active", "paused", "completed", "bounced", "unsubscribed", "skipped",
        name="enrollmentstatus",
    )
    enrollment_status.create(op.get_bind(), checkfirst=True)
    outbox_status = postgresql.ENUM(
        "pending", "sending", "sent", "failed", "cancelled", name="outboxstatus"
    )
    outbox_status.create(op.get_bind(), checkfirst=True)
    enrollment_status_col = postgresql.ENUM(
        "active", "paused", "completed", "bounced", "unsubscribed", "skipped",
        name="enrollmentstatus",
        create_type=False,
    )
    outbox_status_col = postgresql.ENUM(
        "pending", "sending", "sent", "failed", "cancelled",
        name="outboxstatus",
        create_type=False,
    )

    op.add_column(
        "email_campaigns",
        sa.Column("sender_ids", sa.JSON(), nullable=True),
    )

    op.create_table(
        "email_campaign_enrollments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("status", enrollment_status_col, nullable=False),
        sa.Column("current_step_order", sa.Integer(), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(), nullable=False),
        sa.Column("next_send_at", sa.DateTime(), nullable=True),
        sa.Column("last_sent_at", sa.DateTime(), nullable=True),
        sa.Column("sender_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["email_senders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "lead_id", name="uq_enrollment_campaign_lead"),
    )
    op.create_index("ix_enrollments_next_send", "email_campaign_enrollments", ["next_send_at"])
    op.create_index("ix_enrollments_campaign", "email_campaign_enrollments", ["campaign_id"])

    op.create_table(
        "email_outbox",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("enrollment_id", sa.Integer(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("step_id", sa.Integer(), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=True),
        sa.Column("to_email", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("merge_snapshot", sa.JSON(), nullable=True),
        sa.Column("status", outbox_status_col, nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["email_campaign_enrollments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["email_senders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["step_id"], ["email_campaign_steps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outbox_status_scheduled", "email_outbox", ["status", "scheduled_at"])

    op.create_table(
        "email_sender_daily_usage",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=False),
        sa.Column("usage_date", sa.String(length=10), nullable=False),
        sa.Column("sent_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["sender_id"], ["email_senders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sender_id", "usage_date", name="uq_sender_daily"),
    )


def downgrade() -> None:
    op.drop_table("email_sender_daily_usage")
    op.drop_table("email_outbox")
    op.drop_table("email_campaign_enrollments")
    op.drop_column("email_campaigns", "sender_ids")
