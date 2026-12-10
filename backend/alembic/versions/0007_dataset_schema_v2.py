"""Phase 2: dataset schema v2 -- domain/category/syllabus_ref/review workflow fields on questions.

specs/dataset.md §3. Existing rows get safe defaults and are overwritten the next time the dataset is
loaded (startup seeding upserts by source_id) -- no existing row's id/source_id changes, so every
Interview/Answer referencing a question by its DB primary key keeps working.

Revision ID: 0007
Revises: 0006
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("questions") as batch:
        batch.add_column(sa.Column("domain", sa.String(32), nullable=False, server_default="css"))
        batch.add_column(
            sa.Column("category", sa.String(32), nullable=False, server_default="compulsory_subject")
        )
        batch.add_column(sa.Column("syllabus_ref", sa.Text, nullable=False, server_default=""))
        batch.add_column(sa.Column("follow_up_seeds", sa.JSON, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("source_refs", sa.JSON, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("time_sensitive", sa.Boolean, nullable=False, server_default="0"))
        batch.add_column(sa.Column("valid_as_of", sa.String(10), nullable=True))
        batch.add_column(sa.Column("review_status", sa.String(16), nullable=False, server_default="draft"))
        batch.add_column(sa.Column("reviewed_by", sa.String(128), nullable=True))
        batch.add_column(sa.Column("reviewed_on", sa.String(10), nullable=True))
        batch.add_column(sa.Column("generated_with_ai", sa.Boolean, nullable=False, server_default="0"))
    op.create_index("ix_questions_category", "questions", ["category"])
    op.create_index("ix_questions_review_status", "questions", ["review_status"])


def downgrade() -> None:
    op.drop_index("ix_questions_review_status", table_name="questions")
    op.drop_index("ix_questions_category", table_name="questions")
    with op.batch_alter_table("questions") as batch:
        batch.drop_column("generated_with_ai")
        batch.drop_column("reviewed_on")
        batch.drop_column("reviewed_by")
        batch.drop_column("review_status")
        batch.drop_column("valid_as_of")
        batch.drop_column("time_sensitive")
        batch.drop_column("source_refs")
        batch.drop_column("follow_up_seeds")
        batch.drop_column("syllabus_ref")
        batch.drop_column("category")
        batch.drop_column("domain")
