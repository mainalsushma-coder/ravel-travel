# Fresh PostgreSQL database initialization

Normal API startup does not create or alter database tables. To initialize an
empty database explicitly, configure `DATABASE_URL` (or the supported `DB_*`
values) and run from the repository root:

```sh
python -m app.bootstrap_database
```

For a fresh Render database, set the API service's `DATABASE_URL` to the
database's internal URL, then run the command once from a Render shell or as a
one-off job using the same code and environment. Do not use the teammate's
development database for this operation.

The command only supports PostgreSQL. In one transaction it:

1. Requires an empty schema with no application tables and no Alembic version
   table.
2. Creates tables from all registered SQLAlchemy models.
3. Uses Alembic metadata comparison to verify the live schema against those
   models. A mismatch aborts and rolls back.
4. Stamps the current Alembic head only after that comparison succeeds, then
   verifies the stored revision before committing.

It is safe to repeat after successful initialization: an already-head database
is checked for schema equivalence and left unchanged. It refuses databases with
unversioned tables, a non-head Alembic revision, or a schema that differs from
the models. It never drops or rewrites tables or records.

Future revisions should be added on top of the current Alembic head and applied
to initialized databases with:

```sh
alembic upgrade head
```

The existing historical revisions are retained as-is. A real PostgreSQL
integration run is still required before calling this path production-verified;
the automated bootstrap tests mock database operations and do not replace that
verification.
