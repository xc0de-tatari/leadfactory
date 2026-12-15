"""Phase 1–4 foundation: contact_email, sales_activities, email campaigns.

Revision ID: 20250604_0003
Revises: 20250604_0002
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0003"
down_revision: Union[str, None] = "20250604_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _index_exists(name: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    for table in insp.get_table_names():
        for idx in insp.get_indexes(table):
            if idx.get("name") == name:
                return True
    return False


def _column_exists(table: str, column: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    return column in {c["name"] for c in insp.get_columns(table)}


def _table_exists(table: str) -> bool:
    conn = op.get_bind()
    return table in sa.inspect(conn).get_table_names()


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    activity_type = postgresql.ENUM(
        "call", "note", "email", "task_created", "task_completed",
        "appointment", "stage_changed", "lead_updated",
        name="activitytype",
    )
    activity_type.create(op.get_bind(), checkfirst=True)
    campaign_status = postgresql.ENUM(
        "draft", "active", "paused", "completed", name="campaignstatus"
    )
    campaign_status.create(op.get_bind(), checkfirst=True)
    activity_type_col = postgresql.ENUM(
        "call", "note", "email", "task_created", "task_completed",
        "appointment", "stage_changed", "lead_updated",
        name="activitytype",
        create_type=False,
    )
    campaign_status_col = postgresql.ENUM(
        "draft", "active", "paused", "completed",
        name="campaignstatus",
        create_type=False,
    )

    if not _column_exists("leads", "contact_email"):
        op.add_column("leads", sa.Column("contact_email", sa.String(length=320), nullable=True))
    if not _column_exists("leads", "contact_email_source"):
        op.add_column("leads", sa.Column("contact_email_source", sa.String(length=50), nullable=True))
    if not _index_exists("ix_leads_contact_email"):
        op.create_index("ix_leads_contact_email", "leads", ["contact_email"])
    if not _index_exists("ix_leads_tenant_score"):
        op.create_index("ix_leads_tenant_score", "leads", ["tenant_id", "lead_score"])
    if not _index_exists("ix_leads_tenant_created"):
        op.create_index("ix_leads_tenant_created", "leads", ["tenant_id", "created_at"])

    if not _table_exists("sales_activities"):
        op.create_table(
        "sales_activities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("activity_type", activity_type_col, nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if _table_exists("sales_activities"):
        if not _index_exists("ix_sales_activities_lead_id"):
            op.create_index("ix_sales_activities_lead_id", "sales_activities", ["lead_id"])
        if not _index_exists("ix_sales_activities_tenant_id"):
            op.create_index("ix_sales_activities_tenant_id", "sales_activities", ["tenant_id"])
        if not _index_exists("ix_sales_activities_occurred_at"):
            op.create_index("ix_sales_activities_occurred_at", "sales_activities", ["occurred_at"])

    if not _table_exists("email_senders"):
        op.create_table(
        "email_senders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("from_email", sa.String(length=320), nullable=False),
        sa.Column("from_name", sa.String(length=200), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("daily_limit", sa.Integer(), nullable=False),
        sa.Column("warmup_status", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if _table_exists("email_senders") and not _index_exists("ix_email_senders_tenant_id"):
        op.create_index("ix_email_senders_tenant_id", "email_senders", ["tenant_id"])

    if not _table_exists("email_campaigns"):
        op.create_table(
        "email_campaigns",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("status", campaign_status_col, nullable=False),
        sa.Column("lead_filter", sa.JSON(), nullable=True),
        sa.Column("send_window_start", sa.Time(), nullable=True),
        sa.Column("send_window_end", sa.Time(), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("max_per_day", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if _table_exists("email_campaigns") and not _index_exists("ix_email_campaigns_tenant_id"):
        op.create_index("ix_email_campaigns_tenant_id", "email_campaigns", ["tenant_id"])

    if not _table_exists("email_campaign_steps"):
        op.create_table(
        "email_campaign_steps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("delay_days", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["campaign_id"], ["email_campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if _table_exists("email_campaign_steps") and not _index_exists("ix_email_campaign_steps_campaign_id"):
        op.create_index("ix_email_campaign_steps_campaign_id", "email_campaign_steps", ["campaign_id"])


def downgrade() -> None:
    op.drop_table("email_campaign_steps")
    op.drop_table("email_campaigns")
    op.drop_table("email_senders")
    op.drop_table("sales_activities")
    op.drop_index("ix_leads_tenant_created", table_name="leads")
    op.drop_index("ix_leads_tenant_score", table_name="leads")
    op.drop_index("ix_leads_contact_email", table_name="leads")
    op.drop_column("leads", "contact_email_source")
    op.drop_column("leads", "contact_email")
