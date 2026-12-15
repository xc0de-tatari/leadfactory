"""Enterprise: Audit-Log + Lead-Indizes.

Revision ID: 20250604_0012
Revises: 20250604_0011
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0012"
down_revision: Union[str, None] = "20250604_0011"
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


def _table_exists(table: str) -> bool:
    conn = op.get_bind()
    return table in sa.inspect(conn).get_table_names()


def upgrade() -> None:
    if not _table_exists("audit_logs"):
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
            sa.Column(
                "tenant_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("action", sa.String(80), nullable=False),
            sa.Column("entity_type", sa.String(40), nullable=False),
            sa.Column("entity_id", sa.String(64), nullable=True),
            sa.Column("summary", sa.String(500), nullable=False),
            sa.Column("meta_json", sa.Text(), nullable=True),
            sa.Column("ip_address", sa.String(45), nullable=True),
            sa.Column("request_id", sa.String(32), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _index_exists("ix_audit_logs_tenant_id"):
        op.create_index("ix_audit_logs_tenant_id", "audit_logs", ["tenant_id"])
    if not _index_exists("ix_audit_logs_action"):
        op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    if not _index_exists("ix_audit_logs_created_at"):
        op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    if not _index_exists("ix_leads_tenant_score"):
        op.create_index("ix_leads_tenant_score", "leads", ["tenant_id", "lead_score"], unique=False)
    if not _index_exists("ix_leads_tenant_status"):
        op.create_index("ix_leads_tenant_status", "leads", ["tenant_id", "status"], unique=False)
    if not _index_exists("ix_leads_tenant_created"):
        op.create_index("ix_leads_tenant_created", "leads", ["tenant_id", "created_at"], unique=False)


def downgrade() -> None:
    if _index_exists("ix_leads_tenant_created"):
        op.drop_index("ix_leads_tenant_created", table_name="leads")
    if _index_exists("ix_leads_tenant_status"):
        op.drop_index("ix_leads_tenant_status", table_name="leads")
    if _index_exists("ix_leads_tenant_score"):
        op.drop_index("ix_leads_tenant_score", table_name="leads")
    if _index_exists("ix_audit_logs_created_at"):
        op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    if _index_exists("ix_audit_logs_action"):
        op.drop_index("ix_audit_logs_action", table_name="audit_logs")
    if _index_exists("ix_audit_logs_tenant_id"):
        op.drop_index("ix_audit_logs_tenant_id", table_name="audit_logs")
    if _table_exists("audit_logs"):
        op.drop_table("audit_logs")
