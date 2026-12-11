"""backend.md §8: migrations must work on PostgreSQL, not only SQLite. Runs the real Alembic chain
against a live Postgres (a CI service container; see .github/workflows/ci.yml) rather than the
SQLite-only tests/test_migrations.py, whose fixtures use raw-SQL literal values (e.g. bare `1`/`0` for
boolean columns) that SQLite accepts untyped but Postgres does not -- reusing them here would require
rewriting those literals, which is out of scope for this check. This file instead verifies the migration
chain itself (fresh upgrade to head, idempotency, and the final table/column shape) on Postgres.

Skipped locally (and in any CI job that does not set TEST_POSTGRES_URL): no Postgres server is assumed
to be running on a developer's machine.
"""

import json
import os
from datetime import datetime, timezone

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.database.migrate import _config, run_migrations

PG_URL = os.environ.get("TEST_POSTGRES_URL")
HEAD = "0008"  # keep in sync with tests/test_migrations.py's HEAD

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


def _reset_postgres() -> None:
    """Drop and recreate the `public` schema so a test starts from a truly empty database, regardless
    of what an earlier test in this run left behind (all tests here share one long-lived Postgres
    service container - see .github/workflows/ci.yml - not a fresh database per test)."""
    engine = create_engine(PG_URL)
    try:
        with engine.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE"))
            c.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()


def test_fresh_postgres_database_migrates_to_head():
    _reset_postgres()
    run_migrations(PG_URL)
    tables = _tables()
    assert {"users", "questions", "interviews", "answers", "evaluations", "feedback", "progress", "follow_ups"} <= tables
    assert {"evaluation_criteria", "tags", "explanation"} <= _columns("questions")
    assert {"scores", "legacy_scores"} <= _columns("evaluations")
    assert not (
        {"constitutional_understanding", "analytical_depth", "subject_expertise", "policy_awareness"} & _columns("evaluations")
    )
    assert {"token_version", "consent"} <= _columns("users")
    assert "password_reset_tokens" in tables
    assert {"user_id", "token_hash", "expires_at", "used_at"} <= _columns("password_reset_tokens")
    assert _version() == HEAD


def test_postgres_migration_is_idempotent():
    run_migrations(PG_URL)
    run_migrations(PG_URL)
    assert _version() == HEAD


def _seed_one_evaluation(engine, *, fixed_columns: dict[str, float] | None, scores_json: str | None = None):
    """Insert one user/question/interview/answer/evaluation row via bound parameters (not string-
    interpolated literals, unlike tests/test_migrations.py's SQLite fixtures - a bare Python int/str for
    a boolean or JSON column is exactly the kind of literal Postgres is stricter about than SQLite, which
    is why this file avoided row-insertion fixtures until now; bound params sidestep that entirely)."""
    ts = datetime(2024, 1, 1, tzinfo=timezone.utc)
    with engine.begin() as c:
        c.execute(
            text(
                "insert into users (id,email,full_name,hashed_password,is_active,preferences,created_at,updated_at) "
                "values (1,:email,'U','h',true,:prefs,:ts,:ts)"
            ),
            {"email": "pg-rubric@x.com", "prefs": "{}", "ts": ts},
        )
        c.execute(
            text(
                "insert into questions (id,source_id,subject,topic,difficulty,text,reference_answer,keywords,"
                "is_sample,created_at,updated_at,evaluation_criteria,tags,explanation) "
                "values (1,:sid,'English','G','easy','Q?','A',:kw,true,:ts,:ts,:ec,:tags,'')"
            ),
            {"sid": "pg-rubric-001", "kw": "[]", "ec": "[]", "tags": "[]", "ts": ts},
        )
        c.execute(
            text(
                "insert into interviews (id,user_id,subject,difficulty,num_questions,duration_minutes,mode,status,"
                "current_index,question_ids,started_at,overall_score,created_at,updated_at) "
                "values (1,1,'English','easy',1,10,'mock','completed',0,:qids,:ts,6.5,:ts,:ts)"
            ),
            {"qids": "[1]", "ts": ts},
        )
        c.execute(
            text(
                "insert into answers (id,interview_id,question_id,order_index,answer_text,created_at,updated_at) "
                "values (1,1,1,0,'my answer',:ts,:ts)"
            ),
            {"ts": ts},
        )
        if fixed_columns is not None:
            c.execute(
                text(
                    "insert into evaluations (answer_id,constitutional_understanding,analytical_depth,"
                    "subject_expertise,policy_awareness,overall,strengths,weaknesses,missing_info,source,"
                    "is_ai_generated,model,created_at,updated_at) "
                    "values (1,:cu,:ad,:se,:pa,7.5,:e,:e,:e,'gemini',true,'gemini-test',:ts,:ts)"
                ),
                {"cu": fixed_columns["constitutional_understanding"], "ad": fixed_columns["analytical_depth"],
                 "se": fixed_columns["subject_expertise"], "pa": fixed_columns["policy_awareness"], "e": "[]", "ts": ts},
            )
        elif scores_json is not None:
            # Used post-migration (the `scores` column exists by now) to seed a row for the downgrade
            # test. Pre-migration (revision 0007) `scores` does not exist as a column at all yet - see
            # the `else` branch below, used for the "never fabricates" test, which must not reference it.
            c.execute(
                text(
                    "insert into evaluations (answer_id,scores,legacy_scores,overall,strengths,weaknesses,"
                    "missing_info,source,is_ai_generated,created_at,updated_at) "
                    "values (1,:scores,:legacy,5.0,:e,:e,:e,'dev_heuristic',false,:ts,:ts)"
                ),
                {"scores": scores_json, "legacy": "{}", "e": "[]", "ts": ts},
            )
        else:
            # A legacy row with no fixed columns and no `scores` value, seeded at revision 0007 where
            # the `scores` column does not exist yet - referencing it here would fail with "column
            # scores does not exist".
            c.execute(
                text(
                    "insert into evaluations (answer_id,legacy_scores,overall,strengths,weaknesses,"
                    "missing_info,source,is_ai_generated,created_at,updated_at) "
                    "values (1,:legacy,5.0,:e,:e,:e,'dev_heuristic',false,:ts,:ts)"
                ),
                {"legacy": "{}", "e": "[]", "ts": ts},
            )


def test_0008_folds_existing_fixed_column_scores_into_the_json_column_on_postgres():
    """Rubric-as-data migration 0008 (specs/agent.md §5), proven against real Postgres, not just SQLite
    (tests/test_migrations.py::test_0008_folds_existing_rows_into_scores_and_never_fabricates_rows_with_no_fixed_columns
    covers SQLite): a row scored under the pre-0008 fixed-column schema (head 0007) folds into the new
    `scores` JSON column with the exact same values - this specifically exercises the raw-SQL UPDATE of a
    JSON column that migrations 0005 and 0008 both rely on, which the fresh-database-only tests above
    never actually execute (there are no existing rows to archive on a fresh database)."""
    _reset_postgres()
    command.upgrade(_config(PG_URL), "0007")
    engine = create_engine(PG_URL)
    try:
        _seed_one_evaluation(engine, fixed_columns={
            "constitutional_understanding": 9, "analytical_depth": 8, "subject_expertise": 7, "policy_awareness": 6,
        })
    finally:
        engine.dispose()

    run_migrations(PG_URL)

    engine = create_engine(PG_URL)
    try:
        with engine.connect() as c:
            row = c.execute(text("select scores from evaluations where answer_id = 1")).one()
    finally:
        engine.dispose()
    scores = row.scores if isinstance(row.scores, dict) else json.loads(row.scores)
    assert scores == {
        "constitutional_understanding": 9, "analytical_depth": 8, "subject_expertise": 7, "policy_awareness": 6,
    }
    assert _version() == HEAD


def test_0008_never_fabricates_scores_for_a_row_with_no_fixed_columns_on_postgres():
    _reset_postgres()
    command.upgrade(_config(PG_URL), "0007")
    engine = create_engine(PG_URL)
    try:
        _seed_one_evaluation(engine, fixed_columns=None, scores_json=None)
    finally:
        engine.dispose()

    run_migrations(PG_URL)

    engine = create_engine(PG_URL)
    try:
        with engine.connect() as c:
            row = c.execute(text("select scores from evaluations where answer_id = 1")).one()
    finally:
        engine.dispose()
    assert row.scores is None


def test_0008_downgrade_restores_the_four_columns_from_scores_on_postgres():
    _reset_postgres()
    run_migrations(PG_URL)
    engine = create_engine(PG_URL)
    try:
        _seed_one_evaluation(engine, fixed_columns=None, scores_json=json.dumps({
            "constitutional_understanding": 9, "analytical_depth": 8, "subject_expertise": 7, "policy_awareness": 6,
        }))
    finally:
        engine.dispose()

    command.downgrade(_config(PG_URL), "0007")
    engine = create_engine(PG_URL)
    try:
        with engine.connect() as c:
            row = c.execute(
                text(
                    "select constitutional_understanding, analytical_depth, subject_expertise, policy_awareness "
                    "from evaluations where answer_id = 1"
                )
            ).one()
    finally:
        engine.dispose()
    assert tuple(row) == (9, 8, 7, 6)

    run_migrations(PG_URL)  # and upgrading again works
    assert _version() == HEAD
