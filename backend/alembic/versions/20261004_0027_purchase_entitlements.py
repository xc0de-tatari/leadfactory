"""Bind paid purchases to a single workspace."""
from alembic import op
import sqlalchemy as sa
revision = "20261004_0027"
down_revision = "20261004_0026"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("purchase_entitlements",
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("database_orders.id"), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("claimed_by", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("lead_groups.id", ondelete="SET NULL"), nullable=True),
        sa.Column("imported_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False))
    op.create_index("ix_purchase_entitlements_tenant_id", "purchase_entitlements", ["tenant_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE purchase_entitlements ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("purchase_entitlements")
