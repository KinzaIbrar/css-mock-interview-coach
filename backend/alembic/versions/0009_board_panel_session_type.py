"""Board panel mode (specs/agent.md §3): add `interviews.session_type` ("subject_practice" | "board_panel").

Additive and defaulted (`server_default`), so every existing row becomes "subject_practice" with no
backfill query needed and no behaviour change for interviews already in the database.

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "interviews",
        sa.Column("session_type", sa.String(16), nullable=False, server_default="subject_practice"),
    )


def downgrade() -> None:
    op.drop_column("interviews", "session_type")
