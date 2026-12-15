"""Migration transaction/RLS checks without any production database connection."""
import importlib.util
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import PropertyMock, patch

import sqlalchemy as sa
from alembic import context
from alembic.config import Config
from alembic.runtime.migration import MigrationContext

from app.core.config import settings

BACKEND = Path(__file__).resolve().parents[1]


class MigrationTransactionTests(unittest.TestCase):
    def test_advisory_lock_autobegin_does_not_rollback_migration(self):
        # SQLite supplies real SQLAlchemy transactions; the two advisory-lock
        # functions are synthetic. This exercises Alembic's external-transaction
        # detection using the actual env.py flow without PostgreSQL/network.
        with tempfile.TemporaryDirectory() as temp:
            engine = sa.create_engine('sqlite:///' + str(Path(temp) / 'migration.db'))
            @sa.event.listens_for(engine, 'connect')
            def functions(conn, _):
                conn.create_function('pg_advisory_lock', 1, lambda _: 1)
                conn.create_function('pg_advisory_unlock', 1, lambda _: 1)
            engine.dialect.name = 'postgresql'
            migration = {}
            def configure(**kwargs):
                migration['context'] = MigrationContext.configure(kwargs['connection'], opts={'transactional_ddl': True})
                migration['connection'] = kwargs['connection']
                self.assertFalse(kwargs['connection'].in_transaction())
            def run_migrations():
                conn = migration['connection']
                conn.execute(sa.text('CREATE TABLE migration_probe (revision TEXT)'))
                conn.execute(sa.text("INSERT INTO migration_probe VALUES ('0032')"))
            with patch('sqlalchemy.create_engine', return_value=engine), \
                 patch.object(type(settings), 'migration_sync_database_url', PropertyMock(return_value='postgresql://offline/offline')), \
                 patch.object(type(settings), 'uses_supabase_pooler', PropertyMock(return_value=False)), \
                 patch.object(context, 'config', Config(), create=True), \
                 patch.object(context, 'is_offline_mode', return_value=False), \
                 patch.object(context, 'configure', side_effect=configure), \
                 patch.object(context, 'begin_transaction', side_effect=lambda: migration['context'].begin_transaction()), \
                 patch.object(context, 'run_migrations', side_effect=run_migrations):
                runpy.run_path(str(BACKEND / 'alembic/env.py'))
            with engine.connect() as conn:
                self.assertEqual(conn.execute(sa.text('SELECT revision FROM migration_probe')).scalar(), '0032')
            engine.dispose()

    def test_private_commerce_migration_enables_rls_without_public_policies(self):
        path = BACKEND / 'alembic/versions/20261004_0032_private_commerce_tables.py'
        spec = importlib.util.spec_from_file_location('commerce_rls', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        statements = []
        with patch.object(module.op, 'get_bind', return_value=SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))), \
             patch.object(module.op, 'execute', side_effect=lambda sql: statements.append(sql)):
            module.upgrade()
            module.downgrade()
        self.assertEqual(statements, [
            'ALTER TABLE database_orders ENABLE ROW LEVEL SECURITY',
            'ALTER TABLE subscription_contracts ENABLE ROW LEVEL SECURITY',
        ])
        self.assertEqual(module.down_revision, '20261004_0031')


if __name__ == '__main__':
    unittest.main()
