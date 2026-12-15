"""Deny direct public API access to backend-only purchase and contract data."""
from alembic import op

revision = "20261004_0032"
down_revision = "20261004_0031"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        # No public policies: authenticated application requests use the backend
        # connection (table owner or BYPASSRLS), never an end-user PostgREST role.
        # Do not FORCE RLS, which would also restrict the table owner.
        op.execute("ALTER TABLE database_orders ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE subscription_contracts ENABLE ROW LEVEL SECURITY")


def downgrade():
    # Rolling back application code must never reopen sensitive data publicly.
    pass
