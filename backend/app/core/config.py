from pydantic_settings import BaseSettings
from pydantic import field_validator


def normalize_async_database_url(url: str) -> str:
    """Supabase/Render liefern oft postgresql:// — asyncpg braucht postgresql+asyncpg://"""
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


def normalize_sync_database_url(url: str) -> str:
    """Alembic-Migrationen (psycopg2)."""
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def pooler_to_migration_database_url(url: str) -> str:
    """
    Supabase Transaction-Pooler (6543) persistiert DDL nicht zuverlässig.
    Migrationen: Session-Pooler (gleicher Host, Port 5432) oder Direct db.<ref>.supabase.co.
    """
    if not url or url.startswith("sqlite"):
        return url
    sync = normalize_sync_database_url(url)
    if ":5432" in sync and ":6543" not in sync:
        return sync
    if ":6543" in sync:
        return sync.replace(":6543/", ":5432/").replace(":6543", ":5432")

    from urllib.parse import urlparse, urlunparse

    parsed = urlparse(sync)
    user = parsed.username or ""
    ref = user.split(".", 1)[1] if user.startswith("postgres.") and "." in user else None
    if ref:
        direct_host = f"db.{ref}.supabase.co"
        if "@" in parsed.netloc:
            auth, _hostport = parsed.netloc.rsplit("@", 1)
            netloc = f"{auth}@{direct_host}:5432"
        else:
            netloc = f"{direct_host}:5432"
        return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment))
    return sync


class Settings(BaseSettings):
    # Supabase (Dashboard → Settings → API)
    supabase_url: str = "https://your-project-ref.supabase.co"
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # Supabase → Database → Connection string (Transaction pooler, Port 6543)
    database_url: str = "sqlite+aiosqlite:///./leadforge.db"
    # Optional: Direct-URL für Migrationen (Port 5432). Sonst aus DATABASE_URL abgeleitet.
    database_migration_url: str = ""

    google_places_api_key: str = ""
    request_delay_ms: int = 500
    max_concurrent_requests: int = 5
    playwright_enabled: bool = True
    playwright_timeout_ms: int = 12000
    playwright_max_concurrent: int = 3
    enrich_timeout_sec: int = 45
    enrich_lead_hard_timeout_sec: int = 90
    job_stale_seconds: int = 120
    run_migrations_on_startup: bool = False
    app_name: str = "LeadFactory DE"
    app_version: str = "1.2.2"

    # Multi-Tenant SaaS
    default_tenant_slug: str = "demo"
    tenant_header: str = "X-Tenant-Slug"
    tenant_auth_mode: str = "header"  # header | jwt (lokal)
    deploy_env: str = "development"  # production → erzwingt jwt

    # Outreach / E-Mail
    email_unsubscribe_secret: str = ""  # Required: independent random secret, at least 32 chars
    email_public_api_url: str = ""  # Required: public HTTPS backend URL for unsubscribe
    email_dispatch_mode: str = "dry_run"  # dry_run | resend | ses
    resend_api_key: str = ""
    resend_webhook_secret: str = ""
    email_dispatcher_enabled: bool = True
    email_dispatcher_interval_sec: int = 30
    # Schutz vor Resend-Drossel / Missbrauch (pro Mandant-Absender & Kampagne)
    outreach_max_sender_daily_limit: int = 150
    outreach_default_sender_daily_limit: int = 80
    outreach_max_campaign_per_day: int = 500
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_ses_region: str = "eu-central-1"
    email_from_default: str = ""
    app_public_url: str = "https://leadfactory.example"
    welcome_email_enabled: bool = False
    welcome_email_from: str = ""  # z. B. LeadFactory <hello@deine-domain.de>

    # Home Agent (OpenAI — optional): GPT-5 zuerst, bei Fehler GPT-4
    openai_api_key: str = ""
    openai_model: str = "gpt-5-mini"
    openai_model_fallback: str = "gpt-4o-mini"

    # Stripe (Monatsabo + Datenbank-Shop)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_portal_configuration_id: str = ""
    billing_subscription_contracts_approved: bool = False
    billing_subscription_approved_version: str = ""
    billing_cancellation_url: str = ""
    billing_cancellation_admin_email: str = ""

    @field_validator("stripe_secret_key", "stripe_webhook_secret", "stripe_product_starter",
                     "stripe_product_growth", "stripe_product_agency", "stripe_portal_configuration_id", mode="before")
    @classmethod
    def trim_stripe_configuration(cls, value):
        # Copied dashboard values can contain a trailing newline. Never pass
        # whitespace-bearing credentials to HTTP clients (errors may echo them).
        return value.strip() if isinstance(value, str) else value
    # Optionale Stripe-Produkt-IDs (Checkout verknüpft Zahlungen mit Katalog)
    stripe_product_starter: str = ""
    stripe_product_growth: str = ""
    stripe_product_agency: str = ""
    # Datenbank-Shop (Landing Page) — Lead-Bestand aus diesem Mandanten
    shop_catalog_tenant_slug: str = "demo-shop"
    shop_admin_email: str = ""
    shop_from_email: str = ""
    # Nur lokal: Plan ohne Stripe aktivieren (niemals in production)
    billing_allow_dev_activate: bool = False

    class Config:
        env_file = ".env"

    @property
    def async_database_url(self) -> str:
        return normalize_async_database_url(self.database_url)

    @property
    def sync_database_url(self) -> str:
        return normalize_sync_database_url(self.database_url)

    @property
    def migration_sync_database_url(self) -> str:
        """Postgres-Direct für Alembic (nicht Transaction-Pooler 6543)."""
        if self.database_migration_url.strip():
            return normalize_sync_database_url(self.database_migration_url.strip())
        return pooler_to_migration_database_url(self.database_url)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return not self.is_sqlite and (
            "postgresql" in self.database_url or self.database_url.startswith("postgres")
        )

    @property
    def uses_supabase_pooler(self) -> bool:
        return self.is_postgres and (":6543" in self.database_url or "pooler" in self.database_url)

    @property
    def effective_tenant_auth_mode(self) -> str:
        """Production (Render) erzwingt JWT — kein anonymer Mandanten-Zugriff."""
        if (self.deploy_env or "").strip().lower() == "production":
            return "jwt"
        return (self.tenant_auth_mode or "header").strip().lower()

    @property
    def is_jwt_auth(self) -> bool:
        return self.effective_tenant_auth_mode == "jwt"

    def stripe_product_id_for_plan(self, plan_slug: str) -> str:
        mapping = {
            "starter": self.stripe_product_starter,
            "growth": self.stripe_product_growth,
            "agency": self.stripe_product_agency,
        }
        return (mapping.get(plan_slug) or "").strip()


settings = Settings()
