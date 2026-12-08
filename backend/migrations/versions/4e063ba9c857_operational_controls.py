"""Shared write limits and isolation for production verification accounts."""

import sqlalchemy as sa
from alembic import op

revision = "4e063ba9c857"
down_revision = "ca920d1396fb"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "verification_account", sa.Boolean(), server_default="0", nullable=False
        ),
    )
    op.add_column(
        "users", sa.Column("disabled", sa.Boolean(), server_default="0", nullable=False)
    )
    op.create_table(
        "rate_windows",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("minute", sa.Integer(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_index("ix_rate_windows_minute", "rate_windows", ["minute"])


def downgrade():
    op.drop_table("rate_windows")
    op.drop_column("users", "disabled")
    op.drop_column("users", "verification_account")
