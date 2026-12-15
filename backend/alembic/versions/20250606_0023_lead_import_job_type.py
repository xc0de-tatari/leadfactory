"""Add lead_import job type for async Excel/CSV import."""

from alembic import op

revision = "20250606_0023"
down_revision = "20250604_0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE jobtype ADD VALUE IF NOT EXISTS 'lead_import'")


def downgrade() -> None:
    pass
