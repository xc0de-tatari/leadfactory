"""Initial schema for LeadFactory (Supabase/Postgres).

Revision ID: 20250604_0001
Revises:
Create Date: 2025-06-04

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20250604_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    _enum_kw = {"create_type": False}
    lead_status = postgresql.ENUM(
        "new", "qualified", "contacted", "converted", "rejected", "do_not_contact",
        name="leadstatus",
        **_enum_kw,
    )
    data_source = postgresql.ENUM(
        "impressum", "google_places", "csv_import", "manual", "linkedin_export",
        name="datasource",
        **_enum_kw,
    )
    job_status = postgresql.ENUM(
        "pending", "running", "completed", "failed", "cancelled",
        name="jobstatus",
        **_enum_kw,
    )
    job_type = postgresql.ENUM(
        "impressum_scan", "google_places", "csv_import", "bulk_enrich",
        name="jobtype",
        **_enum_kw,
    )
    task_priority = postgresql.ENUM("low", "medium", "high", name="taskpriority", **_enum_kw)
    task_status = postgresql.ENUM(
        "todo", "in_progress", "done", "cancelled",
        name="taskstatus",
        **_enum_kw,
    )
    appointment_status = postgresql.ENUM(
        "scheduled", "completed", "cancelled",
        name="appointmentstatus",
        **_enum_kw,
    )

    for enum in (
        lead_status, data_source, job_status, job_type,
        task_priority, task_status, appointment_status,
    ):
        enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "leads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("company_name", sa.String(length=500), nullable=False),
        sa.Column("legal_form", sa.String(length=100), nullable=True),
        sa.Column("industry", sa.String(length=200), nullable=True),
        sa.Column("nace_code", sa.String(length=20), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("linkedin_url", sa.String(length=500), nullable=True),
        sa.Column("contact_name", sa.String(length=200), nullable=True),
        sa.Column("contact_role", sa.String(length=200), nullable=True),
        sa.Column("street", sa.String(length=300), nullable=True),
        sa.Column("postal_code", sa.String(length=10), nullable=True),
        sa.Column("city", sa.String(length=200), nullable=True),
        sa.Column("bundesland", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=False),
        sa.Column("employee_count", sa.Integer(), nullable=True),
        sa.Column("employee_range", sa.String(length=50), nullable=True),
        sa.Column("revenue_estimate", sa.String(length=100), nullable=True),
        sa.Column("founding_year", sa.Integer(), nullable=True),
        sa.Column("handelsregister_number", sa.String(length=100), nullable=True),
        sa.Column("ust_id", sa.String(length=50), nullable=True),
        sa.Column("geschaeftsfuehrer", sa.String(length=300), nullable=True),
        sa.Column("source", data_source, nullable=False),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("lead_score", sa.Float(), nullable=False),
        sa.Column("status", lead_status, nullable=False),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("custom_fields", sa.JSON(), nullable=True),
        sa.Column("gdpr_legal_basis", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_enriched_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_leads_company_name", "leads", ["company_name"])
    op.create_index("ix_leads_industry", "leads", ["industry"])
    op.create_index("ix_leads_email", "leads", ["email"])
    op.create_index("ix_leads_website", "leads", ["website"])
    op.create_index("ix_leads_postal_code", "leads", ["postal_code"])
    op.create_index("ix_leads_city", "leads", ["city"])
    op.create_index("ix_leads_bundesland", "leads", ["bundesland"])
    op.create_index("ix_leads_lead_score", "leads", ["lead_score"])
    op.create_index("ix_leads_status", "leads", ["status"])

    op.create_table(
        "scrape_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_type", job_type, nullable=False),
        sa.Column("status", job_status, nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("results_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "sales_tasks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_at", sa.DateTime(), nullable=True),
        sa.Column("priority", task_priority, nullable=False),
        sa.Column("status", task_status, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["sales_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_tasks_lead_id", "sales_tasks", ["lead_id"])
    op.create_index("ix_sales_tasks_parent_id", "sales_tasks", ["parent_id"])
    op.create_index("ix_sales_tasks_due_at", "sales_tasks", ["due_at"])
    op.create_index("ix_sales_tasks_status", "sales_tasks", ["status"])

    op.create_table(
        "sales_appointments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lead_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=True),
        sa.Column("location", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", appointment_status, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_appointments_lead_id", "sales_appointments", ["lead_id"])
    op.create_index("ix_sales_appointments_starts_at", "sales_appointments", ["starts_at"])
    op.create_index("ix_sales_appointments_status", "sales_appointments", ["status"])


def downgrade() -> None:
    op.drop_table("sales_appointments")
    op.drop_table("sales_tasks")
    op.drop_table("scrape_jobs")
    op.drop_table("leads")

    for name in (
        "appointmentstatus", "taskstatus", "taskpriority", "jobtype",
        "jobstatus", "datasource", "leadstatus",
    ):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
