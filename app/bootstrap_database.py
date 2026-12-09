"""Safely initialize a brand-new PostgreSQL database for the current Alembic head.

Run explicitly with ``python -m app.bootstrap_database``. Normal API startup never
creates or changes database schema.
"""

from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect

from app.database import Base, engine
from app import models  # noqa: F401 - register every ORM model on Base.metadata


ALEMBIC_CONFIG_PATH = Path(__file__).resolve().parent.parent / "alembic.ini"


def _schema_differences(connection, metadata):
    migration_context = MigrationContext.configure(connection)
    return compare_metadata(migration_context, metadata)


def initialize_database(database_engine: Engine = engine) -> str:
    """Create and verify a fresh schema, then mark it at the current Alembic head.

    Existing databases are accepted only when they are already at the current
    Alembic head and match the ORM metadata exactly. All changes on a fresh
    PostgreSQL database are made in one transaction.
    """
    if database_engine.dialect.name != "postgresql":
        raise RuntimeError("Database bootstrap supports PostgreSQL only")

    config = Config(str(ALEMBIC_CONFIG_PATH))
    script = ScriptDirectory.from_config(config)
    head_revision = script.get_current_head()
    if not head_revision:
        raise RuntimeError("Alembic must have exactly one current head revision")

    try:
        with database_engine.begin() as connection:
            table_names = set(inspect(connection).get_table_names())
            version_table_exists = "alembic_version" in table_names
            application_tables = table_names - {"alembic_version"}

            if version_table_exists:
                current_revision = MigrationContext.configure(
                    connection
                ).get_current_revision()
                if current_revision != head_revision:
                    raise RuntimeError(
                        "Refusing bootstrap: database has Alembic revision "
                        f"{current_revision!r}; expected current head "
                        f"{head_revision!r}. Use Alembic upgrade for an existing database."
                    )

                differences = _schema_differences(connection, Base.metadata)
                if differences:
                    raise RuntimeError(
                        "Refusing bootstrap: database is stamped at head but its "
                        f"schema differs from the ORM models: {differences!r}"
                    )
                return f"Database already matches Alembic head {head_revision}."

            if application_tables:
                raise RuntimeError(
                    "Refusing bootstrap: database contains tables but has no "
                    "Alembic revision. No schema or data was changed."
                )

            Base.metadata.create_all(bind=connection)
            differences = _schema_differences(connection, Base.metadata)
            if differences:
                raise RuntimeError(
                    "Fresh schema did not match the ORM models; refusing to stamp "
                    f"Alembic head. Differences: {differences!r}"
                )

            # Pass the active transaction-bound connection into env.py. PostgreSQL
            # DDL and the Alembic version row commit or roll back together.
            config.attributes["connection"] = connection
            command.stamp(config, head_revision)
            config.attributes.pop("connection", None)

            stamped_revision = MigrationContext.configure(
                connection
            ).get_current_revision()
            if stamped_revision != head_revision:
                raise RuntimeError(
                    "Alembic stamp verification failed: expected "
                    f"{head_revision!r}, found {stamped_revision!r}"
                )

            return f"Initialized schema and verified Alembic head {head_revision}."
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(
            "Database initialization failed; the transaction was rolled back. "
            "Check database connectivity and schema permissions."
        ) from exc


def main() -> None:
    try:
        print(initialize_database())
    except RuntimeError as exc:
        # Do not let a driver traceback echo connection details to service logs.
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
