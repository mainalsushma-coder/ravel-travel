import os
import unittest
from unittest.mock import MagicMock, Mock, patch

from alembic.migration import MigrationContext

for name, value in {
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "test",
}.items():
    os.environ.setdefault(name, value)

from app import bootstrap_database


class DatabaseBootstrapTest(unittest.TestCase):
    HEAD = "aa76a46138ef"

    def setUp(self):
        self.connection = Mock(name="postgresql_connection")
        self.database_engine = MagicMock()
        self.database_engine.dialect.name = "postgresql"
        self.database_engine.begin.return_value.__enter__.return_value = self.connection
        self.inspector = Mock()
        self.inspector.get_table_names.return_value = []
        self.config = Mock()
        self.config.attributes = {}
        self.script = Mock()
        self.script.get_current_head.return_value = self.HEAD

        self.patches = [
            patch.object(bootstrap_database, "Config", return_value=self.config),
            patch.object(bootstrap_database, "ScriptDirectory", return_value=self.script),
            patch.object(bootstrap_database, "inspect", return_value=self.inspector),
            patch.object(bootstrap_database, "_schema_differences", return_value=[]),
            patch.object(bootstrap_database.Base.metadata, "create_all"),
            patch.object(bootstrap_database.command, "stamp"),
        ]
        self.mocks = [item.start() for item in self.patches]
        self.mocks[1].from_config.return_value = self.script
        self.addCleanup(self._stop_patches)

    def _stop_patches(self):
        for patcher in reversed(self.patches):
            patcher.stop()

    def test_fresh_database_creates_verifies_and_stamps_current_head(self):
        revision = Mock()
        revision.get_current_revision.return_value = self.HEAD
        with patch.object(MigrationContext, "configure", return_value=revision):
            result = bootstrap_database.initialize_database(self.database_engine)

        self.mocks[4].assert_called_once_with(bind=self.connection)
        self.mocks[5].assert_called_once_with(self.config, self.HEAD)
        self.assertEqual(result, f"Initialized schema and verified Alembic head {self.HEAD}.")

    def test_repeated_initialization_is_a_verified_no_op(self):
        self.inspector.get_table_names.return_value = ["alembic_version", "users"]
        revision = Mock()
        revision.get_current_revision.return_value = self.HEAD
        with patch.object(MigrationContext, "configure", return_value=revision):
            result = bootstrap_database.initialize_database(self.database_engine)

        self.mocks[4].assert_not_called()
        self.mocks[5].assert_not_called()
        self.assertIn(self.HEAD, result)

    def test_existing_unversioned_database_is_protected(self):
        self.inspector.get_table_names.return_value = ["users", "trips"]
        with self.assertRaisesRegex(RuntimeError, "contains tables but has no Alembic revision"):
            bootstrap_database.initialize_database(self.database_engine)

        self.mocks[4].assert_not_called()
        self.mocks[5].assert_not_called()

    def test_non_head_database_is_protected(self):
        self.inspector.get_table_names.return_value = ["alembic_version", "users"]
        revision = Mock()
        revision.get_current_revision.return_value = "43bc17715a11"
        with patch.object(MigrationContext, "configure", return_value=revision):
            with self.assertRaisesRegex(RuntimeError, "Use Alembic upgrade"):
                bootstrap_database.initialize_database(self.database_engine)

        self.mocks[4].assert_not_called()
        self.mocks[5].assert_not_called()

    def test_schema_mismatch_prevents_stamping_head(self):
        differences = [("remove_table", "unexpected")]
        self.mocks[3].return_value = differences
        with self.assertRaisesRegex(RuntimeError, "did not match the ORM models"):
            bootstrap_database.initialize_database(self.database_engine)

        self.mocks[5].assert_not_called()

    def test_schema_creation_errors_fail_clearly(self):
        self.mocks[4].side_effect = OSError("simulated DDL failure")
        with self.assertRaisesRegex(RuntimeError, "transaction was rolled back"):
            bootstrap_database.initialize_database(self.database_engine)

        self.mocks[5].assert_not_called()

    def test_only_postgresql_is_supported(self):
        self.database_engine.dialect.name = "sqlite"
        with self.assertRaisesRegex(RuntimeError, "PostgreSQL only"):
            bootstrap_database.initialize_database(self.database_engine)

    def test_future_migration_head_is_resolved_dynamically(self):
        future_head = "future-revision"
        self.script.get_current_head.return_value = future_head
        revision = Mock()
        revision.get_current_revision.return_value = future_head
        with patch.object(MigrationContext, "configure", return_value=revision):
            bootstrap_database.initialize_database(self.database_engine)

        self.mocks[5].assert_called_once_with(self.config, future_head)


if __name__ == "__main__":
    unittest.main()
