"""Resend sending domains per tenant.

Revision ID: 20250604_0005
Revises: 20250604_0004
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0005"
down_revision: Union[str, None] = "20250604_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    domain_status = postgresql.ENUM(
        "pending", "verified", "failed", name="domainverificationstatus"
    )
    domain_status.create(op.get_bind(), checkfirst=True)
    domain_status_col = postgresql.ENUM(
        "pending", "verified", "failed",
        name="domainverificationstatus",
        create_type=False,
    )

    op.create_table(
        "email_sending_domains",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("resend_domain_id", sa.String(length=64), nullable=True),
        sa.Column("status", domain_status_col, nullable=False),
        sa.Column("dns_records", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "domain", name="uq_tenant_sending_domain"),
    )
    op.create_index("ix_email_sending_domains_tenant", "email_sending_domains", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("email_sending_domains")
