"""Store private attachments on hosts with ephemeral filesystems."""

import sqlalchemy as sa
from alembic import op

revision = "9c1e8507a2bd"
down_revision = "dd91afc8a238"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "complaint_attachments", sa.Column("content", sa.LargeBinary(), nullable=True)
    )


def downgrade():
    op.drop_column("complaint_attachments", "content")
