"""Sales Hub: Kommentare und Benachrichtigungen.

Revision ID: 20250604_0008
Revises: 20250604_0007
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0008"
down_revision: Union[str, None] = "20250604_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    notification_kind = postgresql.ENUM(
        "task_created",
        "task_due",
        "appointment",
        "call",
        "comment_mention",
        "stage_changed",
        name="notificationkind",
    )
    notification_kind.create(op.get_bind(), checkfirst=True)
    kind_col = postgresql.ENUM(
        "task_created",
        "task_due",
        "appointment",
        "call",
        "comment_mention",
        "stage_changed",
        name="notificationkind",
        create_type=False,
    )

    op.create_table(
        "sales_lead_comments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("author_avatar_url", sa.String(length=500), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("mentions", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_lead_comments_lead", "sales_lead_comments", ["lead_id"])
    op.create_index("ix_sales_lead_comments_tenant", "sales_lead_comments", ["tenant_id"])

    op.create_table(
        "sales_notifications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("lead_id", sa.Integer(), nullable=True),
        sa.Column("kind", kind_col, nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_notifications_tenant_read", "sales_notifications", ["tenant_id", "read"])


def downgrade() -> None:
    op.drop_table("sales_notifications")
    op.drop_table("sales_lead_comments")
    postgresql.ENUM(name="notificationkind").drop(op.get_bind(), checkfirst=True)
