"""Explicit resale provenance and recoverable fulfillment claims."""
from alembic import op
import sqlalchemy as sa
revision = "20261004_0026"
down_revision = "20261004_0025"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("leads", sa.Column("resale_approved", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("leads", sa.Column("resale_license_reference", sa.String(1000), nullable=True))
    op.add_column("leads", sa.Column("resale_reviewed_at", sa.DateTime(), nullable=True))
    op.add_column("leads", sa.Column("resale_reviewed_by", sa.String(200), nullable=True))
    op.add_column("database_orders", sa.Column("fulfillment_claim_token", sa.String(64), nullable=True))
    op.add_column("database_orders", sa.Column("fulfillment_lease_expires_at", sa.DateTime(), nullable=True))


def downgrade():
    for name in ("fulfillment_lease_expires_at", "fulfillment_claim_token"):
        op.drop_column("database_orders", name)
    for name in ("resale_reviewed_by", "resale_reviewed_at", "resale_license_reference", "resale_approved"):
        op.drop_column("leads", name)
