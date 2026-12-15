"""Absender: vorgespeicherte Signatur.

Revision ID: 20250604_0018
Revises: 20250604_0017
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20250604_0018"
down_revision: Union[str, None] = "20250604_0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "email_senders",
        sa.Column("signature_html", sa.Text(), nullable=True),
    )
    op.add_column(
        "email_senders",
        sa.Column("signature_label", sa.String(length=120), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("email_senders", "signature_label")
    op.drop_column("email_senders", "signature_html")
