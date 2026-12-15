"""Benachrichtigungen: erledigt-Status.

Revision ID: 20250604_0009
Revises: 20250604_0008
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0009"
down_revision: Union[str, None] = "20250604_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sales_notifications",
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_sales_notifications_resolved",
        "sales_notifications",
        ["tenant_id", "resolved"],
    )


def downgrade() -> None:
    op.drop_index("ix_sales_notifications_resolved", table_name="sales_notifications")
    op.drop_column("sales_notifications", "resolved")
