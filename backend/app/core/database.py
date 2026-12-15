from collections.abc import AsyncGenerator
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import Settings, settings

def database_engine_options(config: Settings) -> dict:
    """Use one pooling layer, with proxy-safe asyncpg statement names."""
    options: dict = {"echo": False}
    if config.uses_supabase_pooler:
        # Cache size zero does NOT disable SQLAlchemy's asyncpg prepare() calls.
        # Unique names prevent collisions with statements left on shared server
        # connections by another client/process. NullPool leaves pooling to the
        # server and avoids carrying connection-local state across transactions.
        # https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#prepared-statement-name-with-pgbouncer
        options.update(
            poolclass=NullPool,
            connect_args={
                "statement_cache_size": 0,
                "prepared_statement_cache_size": 0,
                "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4().hex}__",
            },
        )
    else:
        options.update(pool_pre_ping=True, pool_recycle=280)
        if config.is_postgres:
            options.update(pool_size=3, max_overflow=5)
    return options


engine = create_async_engine(settings.async_database_url, **database_engine_options(settings))
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


def run_alembic_upgrade() -> None:
    """Sync-Migrationen (Supabase/Postgres). Lock: alembic/env.py."""
    import logging

    from alembic import command
    from alembic.config import Config

    logging.getLogger("leadfactory").info("Running Alembic upgrade head …")
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")


async def init_db() -> None:
    import app.models.lead  # noqa: F401
    import app.models.lead_group  # noqa: F401
    import app.models.job  # noqa: F401
    import app.models.sales  # noqa: F401
    import app.models.sales_activity  # noqa: F401
    import app.models.email_campaign  # noqa: F401
    import app.models.email_queue  # noqa: F401
    import app.models.email_suppression  # noqa: F401
    import app.models.email_domain  # noqa: F401
    import app.models.tenant  # noqa: F401
    import app.models.sales_comment  # noqa: F401
    import app.models.sales_notification  # noqa: F401
    import app.models.workspace_settings  # noqa: F401
    import app.models.outreach_rule  # noqa: F401
    import app.models.audit_log  # noqa: F401
    import app.models.database_order  # noqa: F401
    import app.models.subscription_contract  # noqa: F401
    import app.models.cancellation_request  # noqa: F401
    import app.models.purchase_entitlement  # noqa: F401

    if settings.is_postgres:
        if settings.run_migrations_on_startup:
            run_alembic_upgrade()
        return

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
