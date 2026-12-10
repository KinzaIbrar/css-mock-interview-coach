"""backend.md §8: migrations must work on PostgreSQL, not only SQLite. Runs the real Alembic chain
against a live Postgres (a CI service container; see .github/workflows/ci.yml) rather than the
SQLite-only tests/test_migrations.py, whose fixtures use raw-SQL literal values (e.g. bare `1`/`0` for
boolean columns) that SQLite accepts untyped but Postgres does not -- reusing them here would require
rewriting those literals, which is out of scope for this check. This file instead verifies the migration
chain itself (fresh upgrade to head, idempotency, and the final table/column shape) on Postgres.

Skipped locally (and in any CI job that does not set TEST_POSTGRES_URL): no Postgres server is assumed
to be running on a developer's machine.
"""

import os

import pytest
from sqlalchemy import create_engine, inspect, text

from app.database.migrate import run_migrations

PG_URL = os.environ.get("TEST_POSTGRES_URL")
HEAD = "0006"  # keep in sync with tests/test_migrations.py's HEAD

pytestmark = pytest.mark.skipif(not PG_URL, reason="set TEST_POSTGRES_URL to run migrations against a real Postgres")


def _tables() -> set[str]:
    engine = create_engine(PG_URL)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def _columns(table: str) -> set[str]:
    engine = create_engine(PG_URL)
    try:
        return {c["name"] for c in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def _version() -> str | None:
    engine = create_engine(PG_URL)
    try:
        with engine.connect() as c:
            return c.execute(text("select version_num from alembic_version")).scalar()
    finally:
        engine.dispose()


def test_fresh_postgres_database_migrates_to_head():
    run_migrations(PG_URL)
    tables = _tables()
    assert {"users", "questions", "interviews", "answers", "evaluations", "feedback", "progress", "follow_ups"} <= tables
    assert {"evaluation_criteria", "tags", "explanation"} <= _columns("questions")
    assert {"constitutional_understanding", "analytical_depth", "subject_expertise", "policy_awareness", "legacy_scores"} <= _columns(
        "evaluations"
    )
    assert {"token_version", "consent"} <= _columns("users")
    assert "password_reset_tokens" in tables
    assert {"user_id", "token_hash", "expires_at", "used_at"} <= _columns("password_reset_tokens")
    assert _version() == HEAD


def test_postgres_migration_is_idempotent():
    run_migrations(PG_URL)
    run_migrations(PG_URL)
    assert _version() == HEAD
