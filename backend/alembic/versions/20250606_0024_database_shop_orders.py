"""Datenbank-Shop Bestellungen (nach lead_import 0023 auf Production)."""

from alembic import op
import sqlalchemy as sa

revision = "20250606_0024"
down_revision = "20250606_0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "database_orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_number", sa.String(length=32), nullable=False),
        sa.Column("customer_email", sa.String(length=320), nullable=False),
        sa.Column("customer_name", sa.String(length=200), nullable=True),
        sa.Column("customer_company", sa.String(length=200), nullable=True),
        sa.Column("industry", sa.String(length=120), nullable=False),
        sa.Column("bundesland", sa.String(length=80), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("quantity_requested", sa.Integer(), nullable=False),
        sa.Column("quality_tier", sa.String(length=32), nullable=False, server_default="basis"),
        sa.Column("filters_json", sa.JSON(), nullable=True),
        sa.Column("available_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deliver_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("price_eur_cents", sa.Integer(), nullable=False),
        sa.Column("stripe_session_id", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_payment"),
        sa.Column("download_token", sa.String(length=64), nullable=False),
        sa.Column("download_expires_at", sa.DateTime(), nullable=True),
        sa.Column("lead_ids_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("fulfilled_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_database_orders_order_number", "database_orders", ["order_number"], unique=True)
    op.create_index("ix_database_orders_download_token", "database_orders", ["download_token"], unique=True)
    op.create_index("ix_database_orders_stripe_session_id", "database_orders", ["stripe_session_id"])


def downgrade() -> None:
    op.drop_index("ix_database_orders_stripe_session_id", table_name="database_orders")
    op.drop_index("ix_database_orders_download_token", table_name="database_orders")
    op.drop_index("ix_database_orders_order_number", table_name="database_orders")
    op.drop_table("database_orders")
