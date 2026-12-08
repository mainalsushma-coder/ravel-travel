import os
import unittest

# app.database creates its engine during import; provide safe test-only fallback
# values so these tests never depend on the developer's database configuration.
for name, value in {
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "DB_HOST": "localhost",
    "DB_PORT": "5432",
    "DB_NAME": "test",
}.items():
    os.environ.setdefault(name, value)

from app.database import _database_url_from_environment


class DatabaseConfigurationTest(unittest.TestCase):
    def test_explicit_database_url_takes_precedence(self):
        values = {
            "DATABASE_URL": "postgresql+psycopg2://user:pass@db.example:5432/ravel",
            "DB_USER": "ignored",
            "DB_PASSWORD": "ignored",
            "DB_HOST": "ignored",
            "DB_PORT": "5432",
            "DB_NAME": "ignored",
        }
        self.assertEqual(
            _database_url_from_environment(values),
            values["DATABASE_URL"],
        )

    def test_legacy_database_components_remain_supported(self):
        values = {
            "DB_USER": "ravel",
            "DB_PASSWORD": "secret",
            "DB_HOST": "db.example",
            "DB_PORT": "5432",
            "DB_NAME": "travel",
        }
        self.assertEqual(
            _database_url_from_environment(values),
            "postgresql+psycopg2://ravel:secret@db.example:5432/travel",
        )

    def test_missing_configuration_fails_with_variable_names_only(self):
        with self.assertRaisesRegex(RuntimeError, "DATABASE_URL or: DB_USER"):
            _database_url_from_environment({})


if __name__ == "__main__":
    unittest.main()
