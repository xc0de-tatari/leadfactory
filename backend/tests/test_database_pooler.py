"""Exercise the installed SQLAlchemy asyncpg adapter without external DB access."""
import unittest
from types import SimpleNamespace

import asyncpg
from sqlalchemy.dialects.postgresql.asyncpg import AsyncAdapt_asyncpg_connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import database_engine_options


class SharedBackendConnection:
    """Two freshly connected proxy clients reach the same prepared-statement set."""
    def __init__(self, server_statements):
        self.server_statements = server_statements
        self.counter = 4  # The observed failing statement starts at __asyncpg_stmt_5__.

    async def prepare(self, operation, *, name=None):
        self.counter += 1
        name = name if name is not None else f"__asyncpg_stmt_{self.counter}__"
        if name in self.server_statements:
            raise asyncpg.DuplicatePreparedStatementError(f'prepared statement "{name}" already exists')
        self.server_statements[name] = operation
        return SimpleNamespace(get_attributes=lambda: ())


class PoolerRegressionTests(unittest.IsolatedAsyncioTestCase):
    def options(self):
        return database_engine_options(SimpleNamespace(uses_supabase_pooler=True, is_postgres=True))

    async def test_disabled_caches_alone_reproduce_cross_client_collision(self):
        server = {}
        # This is the previous configuration: no cache but sequential names.
        first = AsyncAdapt_asyncpg_connection(None, SharedBackendConnection(server), prepared_statement_cache_size=0)
        second = AsyncAdapt_asyncpg_connection(None, SharedBackendConnection(server), prepared_statement_cache_size=0)
        await first._prepare('SELECT 1', 0)
        with self.assertRaises(asyncpg.DuplicatePreparedStatementError):
            await second._prepare('SELECT 2', 0)

    async def test_configured_adapter_survives_reconnections_and_repeated_queries(self):
        server = {}
        args = self.options()['connect_args']
        for _ in range(10):
            adapter = AsyncAdapt_asyncpg_connection(
                None, SharedBackendConnection(server),
                prepared_statement_cache_size=args['prepared_statement_cache_size'],
                prepared_statement_name_func=args['prepared_statement_name_func'],
            )
            for _ in range(3):
                await adapter._prepare('SELECT 1', 0)
        self.assertEqual(len(server), 30)
        self.assertTrue(all(len(name) <= 63 for name in server))
        self.assertEqual(args['statement_cache_size'], 0)

    async def test_real_engine_accepts_nullpool_without_queuepool_arguments(self):
        options = self.options()
        engine = create_async_engine('postgresql+asyncpg://test:test@localhost/test', **options)
        try:
            self.assertIsInstance(engine.pool, NullPool)
            for key in ('pool_size', 'max_overflow', 'pool_pre_ping', 'pool_recycle'):
                self.assertNotIn(key, options)
        finally:
            await engine.dispose()

    async def test_direct_postgres_keeps_bounded_pool(self):
        options = database_engine_options(SimpleNamespace(uses_supabase_pooler=False, is_postgres=True))
        engine = create_async_engine('postgresql+asyncpg://test:test@localhost/test', **options)
        try:
            self.assertNotIsInstance(engine.pool, NullPool)
            self.assertEqual(engine.pool.size(), 3)
            self.assertEqual(options['max_overflow'], 5)
            self.assertNotIn('connect_args', options)
        finally:
            await engine.dispose()

    async def test_sqlite_still_executes_queries_without_asyncpg_options(self):
        from sqlalchemy import text
        options = database_engine_options(SimpleNamespace(uses_supabase_pooler=False, is_postgres=False))
        engine = create_async_engine('sqlite+aiosqlite:///:memory:', **options)
        try:
            async with engine.connect() as connection:
                self.assertEqual((await connection.execute(text('SELECT 1'))).scalar(), 1)
        finally:
            await engine.dispose()
