from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text

_MIGRATION_LOCK_ID = 84215045

from app.core.config import settings
from app.core.database import Base

# Alle Modelle laden, damit metadata vollständig ist
import app.models.job  # noqa: F401
import app.models.lead  # noqa: F401
import app.models.sales  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# DATABASE_URL nicht über config.set_main_option — Passwörter mit % (z. B. %21) brechen ConfigParser.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = settings.migration_sync_database_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    migration_url = settings.migration_sync_database_url
    use_autocommit = (
        "postgresql" in migration_url
        and (settings.uses_supabase_pooler or "pooler" in migration_url)
    )
    engine_kwargs: dict = {"poolclass": pool.NullPool}
    if use_autocommit:
        engine_kwargs["isolation_level"] = "AUTOCOMMIT"

    connectable = create_engine(migration_url, **engine_kwargs)

    with connectable.connect() as connection:
        if connection.dialect.name == "postgresql":
            connection.execute(
                text("SELECT pg_advisory_lock(:id)"),
                {"id": _MIGRATION_LOCK_ID},
            )
            # The session-level advisory lock survives commit. Close the
            # implicit transaction BEFORE Alembic inspects the connection;
            # otherwise it assumes an external transaction and never commits
            # our DDL/version updates when the connection is later closed.
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            transaction_per_migration=use_autocommit,
        )

        try:
            if use_autocommit:
                context.run_migrations()
            else:
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            if connection.dialect.name == "postgresql":
                connection.execute(
                    text("SELECT pg_advisory_unlock(:id)"),
                    {"id": _MIGRATION_LOCK_ID},
                )


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
