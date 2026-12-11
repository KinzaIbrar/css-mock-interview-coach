"""Rubric as data (specs/agent.md §5): move the 4 fixed evaluation columns (migration 0005) to a
generic `scores` JSON column keyed by dimension id, so a future rubric change (data/domains/css/rubric.json)
needs no migration at all.

This is the same technique migration 0005 itself used one rubric generation ago: archive the outgoing
fixed columns' values into JSON rather than discard them, and never invent a value for a dimension a row
was not actually evaluated against. Every row written since 0005 has all 4 fixed columns set together (the
evaluation agent always writes them as a group), so a row has either all 4 or none; rows with none (written
before 0005, archived in `legacy_scores` instead) get `scores = NULL`, not a fabricated value.

Revision ID: 0008
Revises: 0007
"""
import json

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OLD_DIMENSIONS = ["constitutional_understanding", "analytical_depth", "subject_expertise", "policy_awareness"]


def upgrade() -> None:
    bind = op.get_context().bind

    op.add_column("evaluations", sa.Column("scores", sa.JSON, nullable=True))

    rows = bind.execute(
        sa.text(f"SELECT id, {', '.join(OLD_DIMENSIONS)} FROM evaluations WHERE constitutional_understanding IS NOT NULL")
    ).mappings().all()
    for row in rows:
        scores = {d: row[d] for d in OLD_DIMENSIONS}
        bind.execute(
            sa.text("UPDATE evaluations SET scores = :scores WHERE id = :id"),
            {"scores": json.dumps(scores), "id": row["id"]},
        )

    for d in OLD_DIMENSIONS:
        op.drop_column("evaluations", d)


def downgrade() -> None:
    bind = op.get_context().bind

    for d in OLD_DIMENSIONS:
        op.add_column("evaluations", sa.Column(d, sa.Float, nullable=True))

    rows = bind.execute(sa.text("SELECT id, scores FROM evaluations")).mappings().all()
    for row in rows:
        if not row["scores"]:
            continue
        # The raw DBAPI value for a JSON column, read through a textual (non-typed) query: SQLite's
        # driver always returns the stored text, but psycopg (Postgres) auto-decodes json/jsonb columns
        # to a Python object by default - handle both rather than assume one.
        scores = row["scores"] if isinstance(row["scores"], dict) else json.loads(row["scores"])
        # Only restore dimensions this row actually has (a row scored under a future, different rubric
        # would have other keys here; those are simply left NULL, not fabricated into these columns).
        values = {d: scores.get(d) for d in OLD_DIMENSIONS}
        if all(v is None for v in values.values()):
            continue
        bind.execute(
            sa.text(
                "UPDATE evaluations SET constitutional_understanding=:constitutional_understanding, "
                "analytical_depth=:analytical_depth, subject_expertise=:subject_expertise, "
                "policy_awareness=:policy_awareness WHERE id=:id"
            ),
            {**values, "id": row["id"]},
        )

    op.drop_column("evaluations", "scores")
