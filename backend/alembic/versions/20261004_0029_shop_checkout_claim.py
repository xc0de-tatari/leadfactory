"""Idempotent database-shop checkout requests."""
from alembic import op
import sqlalchemy as sa
revision = "20261004_0029"
down_revision = "20261004_0028"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("database_orders", sa.Column("checkout_request_id", sa.String(36), nullable=True))
    op.add_column("database_orders", sa.Column("checkout_request_json", sa.JSON(), nullable=True))
    op.create_unique_constraint("uq_database_order_checkout_request", "database_orders", ["checkout_request_id"])


def downgrade():
    op.drop_constraint("uq_database_order_checkout_request", "database_orders", type_="unique")
    op.drop_column("database_orders", "checkout_request_json")
    op.drop_column("database_orders", "checkout_request_id")
