"""Durable per-workspace subscription checkout claim."""
from alembic import op
import sqlalchemy as sa
revision = "20261004_0028"
down_revision = "20261004_0027"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in (("checkout_attempt_id", sa.String(36)), ("checkout_plan_slug", sa.String(32)),
                       ("checkout_request_json", sa.JSON()), ("checkout_session_id", sa.String(128)),
                       ("checkout_attempt_started_at", sa.DateTime())):
        op.add_column("tenants", sa.Column(name, kind, nullable=True))


def downgrade():
    for name in ("checkout_attempt_started_at", "checkout_session_id", "checkout_request_json",
                 "checkout_plan_slug", "checkout_attempt_id"):
        op.drop_column("tenants", name)
