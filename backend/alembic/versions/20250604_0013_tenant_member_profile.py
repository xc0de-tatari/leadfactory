"""Tenant-Mitglieder: E-Mail & Anzeigename.

Revision ID: 20250604_0013
Revises: 20250604_0012
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0013"
down_revision: Union[str, None] = "20250604_0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table: str, column: str) -> bool:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _column_exists("tenant_members", "email"):
        op.add_column("tenant_members", sa.Column("email", sa.String(320), nullable=True))
    if not _column_exists("tenant_members", "display_name"):
        op.add_column("tenant_members", sa.Column("display_name", sa.String(200), nullable=True))


def downgrade() -> None:
    if _column_exists("tenant_members", "display_name"):
        op.drop_column("tenant_members", "display_name")
    if _column_exists("tenant_members", "email"):
        op.drop_column("tenant_members", "email")
