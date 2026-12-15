"""Lead-Archiv: verlorene Leads aus Hauptliste.

Revision ID: 20250604_0010
Revises: 20250604_0009
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0010"
down_revision: Union[str, None] = "20250604_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("leads", sa.Column("archived_at", sa.DateTime(), nullable=True))
    op.create_index("ix_leads_archived_at", "leads", ["tenant_id", "archived_at"])
    op.execute(
        """
        UPDATE leads
        SET archived_at = COALESCE(updated_at, created_at)
        WHERE status = 'rejected' AND archived_at IS NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_leads_archived_at", table_name="leads")
    op.drop_column("leads", "archived_at")
