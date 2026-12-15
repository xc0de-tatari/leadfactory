"""Persist verified Stripe subscription entitlement."""
from alembic import op
import sqlalchemy as sa
revision = "20261004_0025"
down_revision = "20250606_0024"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("tenants", sa.Column("stripe_customer_id", sa.String(128), nullable=True))
    op.add_column("tenants", sa.Column("stripe_subscription_id", sa.String(128), nullable=True))
    op.add_column("tenants", sa.Column("stripe_subscription_status", sa.String(32), nullable=True))
    op.add_column("tenants", sa.Column("subscription_period_end", sa.DateTime(), nullable=True))
    op.create_unique_constraint("uq_tenants_stripe_subscription", "tenants", ["stripe_subscription_id"])

def downgrade():
    op.drop_constraint("uq_tenants_stripe_subscription", "tenants", type_="unique")
    for name in ("subscription_period_end", "stripe_subscription_status", "stripe_subscription_id", "stripe_customer_id"):
        op.drop_column("tenants", name)
