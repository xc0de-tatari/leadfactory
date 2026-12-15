"""Multi-tenant: tenants, members, tenant_id on leads & scrape_jobs.

Revision ID: 20250604_0002
Revises: 20250604_0001
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0002"
down_revision: Union[str, None] = "20250604_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_TENANT_ID = "00000000-0000-4000-8000-000000000001"
DEFAULT_SLUG = "demo"
DEFAULT_NAME = "Malenbeck Handel"


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    tenant_role = postgresql.ENUM("owner", "admin", "member", name="tenantrole", **_enum_kw)
    tenant_role.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tenants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)

    op.create_table(
        "tenant_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", tenant_role, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_tenant_member"),
    )
    op.create_index("ix_tenant_members_tenant_id", "tenant_members", ["tenant_id"])
    op.create_index("ix_tenant_members_user_id", "tenant_members", ["user_id"])

    op.execute(
        sa.text(
            "INSERT INTO tenants (id, slug, name, created_at) "
            "VALUES (:id, :slug, :name, NOW() AT TIME ZONE 'utc')"
        ).bindparams(id=DEFAULT_TENANT_ID, slug=DEFAULT_SLUG, name=DEFAULT_NAME)
    )

    op.add_column("leads", sa.Column("tenant_id", sa.Uuid(), nullable=True))
    op.add_column("scrape_jobs", sa.Column("tenant_id", sa.Uuid(), nullable=True))

    op.execute(
        sa.text("UPDATE leads SET tenant_id = :tid WHERE tenant_id IS NULL").bindparams(
            tid=DEFAULT_TENANT_ID
        )
    )
    op.execute(
        sa.text("UPDATE scrape_jobs SET tenant_id = :tid WHERE tenant_id IS NULL").bindparams(
            tid=DEFAULT_TENANT_ID
        )
    )

    op.alter_column("leads", "tenant_id", nullable=False)
    op.alter_column("scrape_jobs", "tenant_id", nullable=False)

    op.create_foreign_key("fk_leads_tenant_id", "leads", "tenants", ["tenant_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key(
        "fk_scrape_jobs_tenant_id", "scrape_jobs", "tenants", ["tenant_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_leads_tenant_id", "leads", ["tenant_id"])
    op.create_index("ix_leads_tenant_created", "leads", ["tenant_id", "created_at"])
    op.create_index("ix_leads_tenant_score", "leads", ["tenant_id", "lead_score"])
    op.create_index("ix_scrape_jobs_tenant_id", "scrape_jobs", ["tenant_id"])
    op.create_index("ix_scrape_jobs_tenant_status", "scrape_jobs", ["tenant_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_scrape_jobs_tenant_status", "scrape_jobs")
    op.drop_index("ix_scrape_jobs_tenant_id", "scrape_jobs")
    op.drop_constraint("fk_scrape_jobs_tenant_id", "scrape_jobs", type_="foreignkey")
    op.drop_column("scrape_jobs", "tenant_id")

    op.drop_index("ix_leads_tenant_score", "leads")
    op.drop_index("ix_leads_tenant_created", "leads")
    op.drop_index("ix_leads_tenant_id", "leads")
    op.drop_constraint("fk_leads_tenant_id", "leads", type_="foreignkey")
    op.drop_column("leads", "tenant_id")

    op.drop_table("tenant_members")
    op.drop_table("tenants")
    postgresql.ENUM(name="tenantrole").drop(op.get_bind(), checkfirst=True)
