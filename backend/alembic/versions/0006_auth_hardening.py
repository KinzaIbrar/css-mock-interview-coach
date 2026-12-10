"""Phase 1b: auth hardening -- token revocation, consent storage, password reset.

- users.token_version: bumped on logout/change-password/reset-password to revoke every previously
  issued token for that user (checked in app.core.deps.get_current_user). Existing rows default to 0,
  matching every token already issued (which has no "tv" claim, read as 0 -- see app.core.security).
- users.consent: {camera: {granted, updated_at}, microphone: {...}, research: {...}}. Storage only --
  does not yet gate camera/mic capture. Existing rows default to {}.
- password_reset_tokens: single-use, SHA-256-hashed, 30-minute expiry.

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("token_version", sa.Integer, nullable=False, server_default="0"))
        batch.add_column(sa.Column("consent", sa.JSON, nullable=False, server_default=sa.text("'{}'")))
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("consent")
        batch.drop_column("token_version")
