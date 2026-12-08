"""Preserve evidence integrity, submission receipts, SLA pauses and delivery state."""

import sqlalchemy as sa
from alembic import op

revision = "3bd71ac240ae"
down_revision = "9c1e8507a2bd"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "revoked_sessions",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_revoked_sessions_expires_at", "revoked_sessions", ["expires_at"]
    )
    op.add_column(
        "users",
        sa.Column("email_updates", sa.Boolean(), server_default="0", nullable=False),
    )
    for name in ("district", "locality"):
        op.add_column(
            "complaints",
            sa.Column(name, sa.String(100), server_default="", nullable=False),
        )
    op.add_column("complaints", sa.Column("submission_key", sa.String(36)))
    op.add_column("complaints", sa.Column("submission_hash", sa.String(64)))
    op.add_column("complaints", sa.Column("recommendation", sa.JSON()))
    op.add_column("complaints", sa.Column("paused_at", sa.DateTime(timezone=True)))
    op.create_index(
        "uq_complaint_submission",
        "complaints",
        ["citizen_id", "submission_key"],
        unique=True,
    )
    op.create_index(
        "ix_complaint_department_created", "complaints", ["department_id", "created_at"]
    )
    op.create_index(
        "ix_complaint_escalation", "complaints", ["escalated_at", "deadline"]
    )
    op.add_column(
        "complaint_status_history", sa.Column("previous_status", sa.String(40))
    )
    op.add_column("complaint_status_history", sa.Column("event_type", sa.String(80)))
    with op.batch_alter_table("complaint_attachments") as batch:
        batch.add_column(sa.Column("sha256", sa.String(64)))
        batch.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("uploader_id", sa.String()))
        batch.create_foreign_key(
            "fk_attachment_uploader", "users", ["uploader_id"], ["id"]
        )
    op.add_column("notifications", sa.Column("event_type", sa.String(80)))
    op.add_column(
        "notifications",
        sa.Column(
            "email_status", sa.String(20), server_default="disabled", nullable=False
        ),
    )
    op.add_column(
        "notifications",
        sa.Column("email_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "notifications", sa.Column("email_next_attempt", sa.DateTime(timezone=True))
    )
    op.add_column("notifications", sa.Column("email_provider_id", sa.String(120)))
    op.create_index(
        "ix_notification_delivery",
        "notifications",
        ["email_status", "email_next_attempt"],
    )


def downgrade():
    op.drop_index("ix_notification_delivery", table_name="notifications")
    for name in (
        "email_provider_id",
        "email_next_attempt",
        "email_attempts",
        "email_status",
        "event_type",
    ):
        op.drop_column("notifications", name)
    with op.batch_alter_table("complaint_attachments") as batch:
        batch.drop_constraint("fk_attachment_uploader", type_="foreignkey")
        for name in ("uploader_id", "deleted_at", "sha256"):
            batch.drop_column(name)
    for name in ("event_type", "previous_status"):
        op.drop_column("complaint_status_history", name)
    for name in (
        "ix_complaint_escalation",
        "ix_complaint_department_created",
        "uq_complaint_submission",
    ):
        op.drop_index(name, table_name="complaints")
    for name in (
        "paused_at",
        "recommendation",
        "submission_hash",
        "submission_key",
        "locality",
        "district",
    ):
        op.drop_column("complaints", name)
    op.drop_column("users", "email_updates")
    op.drop_table("revoked_sessions")
