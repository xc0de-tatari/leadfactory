"""Workspace-Einstellungen & Outreach-Regeln.

Revision ID: 20250604_0011
Revises: 20250604_0010
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0011"
down_revision: Union[str, None] = "20250604_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

rule_kind_enum = postgresql.ENUM(
    "auto_reply",
    "bounce",
    "blacklist_email",
    "blacklist_domain",
    name="outreachrulekind",
    create_type=False,
)


def upgrade() -> None:
    rule_kind_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tenant_workspace_settings",
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("owner_display_name", sa.String(200), nullable=True),
        sa.Column("owner_avatar_url", sa.String(1000), nullable=True),
        sa.Column("company_name", sa.String(500), nullable=True),
        sa.Column("company_email", sa.String(320), nullable=True),
        sa.Column("company_phone", sa.String(50), nullable=True),
        sa.Column("company_street", sa.String(300), nullable=True),
        sa.Column("company_postal_code", sa.String(20), nullable=True),
        sa.Column("company_city", sa.String(200), nullable=True),
        sa.Column("company_country", sa.String(100), server_default="Deutschland"),
        sa.Column("auto_blacklist_on_auto_reply", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("auto_blacklist_on_bounce", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "default_sender_id",
            sa.Integer(),
            sa.ForeignKey("email_senders.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    op.create_table(
        "outreach_detection_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rule_kind", rule_kind_enum, nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("pattern", sa.String(500), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("priority", sa.Integer(), server_default="100", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("outreach_detection_rules")
    rule_kind_enum.drop(op.get_bind(), checkfirst=True)
    op.drop_table("tenant_workspace_settings")
