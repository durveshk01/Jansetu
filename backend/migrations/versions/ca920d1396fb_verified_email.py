"""Single-use email actions and a durable provider retry window."""

import sqlalchemy as sa
from alembic import op

revision = "ca920d1396fb"
down_revision = "3bd71ac240ae"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "notifications", sa.Column("email_first_attempt", sa.DateTime(timezone=True))
    )
    op.create_table(
        "account_actions",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("purpose", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "purpose", name="uq_account_action"),
    )


def downgrade():
    op.drop_table("account_actions")
    op.drop_column("notifications", "email_first_attempt")
    op.drop_column("users", "email_verified")
    op.drop_column("users", "session_version")
