"""Discover-Jobs: geplanter Start.

Revision ID: 20250604_0019
Revises: 20250604_0018
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0019"
down_revision: Union[str, None] = "20250604_0018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scrape_jobs",
        sa.Column("scheduled_start_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_scrape_jobs_scheduled_start",
        "scrape_jobs",
        ["tenant_id", "scheduled_start_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_scrape_jobs_scheduled_start", table_name="scrape_jobs")
    op.drop_column("scrape_jobs", "scheduled_start_at")
