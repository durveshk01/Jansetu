"""Apply JanSetu runtime grants after Alembic, using the migration login."""

import os

import psycopg
from psycopg import sql


def grant_runtime() -> None:
    role = os.environ["APPLICATION_ROLE"]
    url = os.environ["DATABASE_URL"].replace(
        "postgresql+psycopg://", "postgresql://", 1
    )
    with psycopg.connect(url) as conn:
        elevated = conn.execute(
            """SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls
                      OR pg_has_role(rolname, current_user, 'MEMBER')
                      OR has_schema_privilege(rolname, 'public', 'CREATE')
               FROM pg_roles WHERE rolname = %s""",
            (role,),
        ).fetchone()
        if elevated != (False,):
            raise ValueError("Use a distinct, existing, unprivileged runtime role")
        grants = [
            "SELECT ON public.alembic_version, public.departments",
            "SELECT, INSERT ON public.internal_comments, public.complaint_status_history, public.audit_anchor_submissions",
            "SELECT, INSERT, UPDATE ON public.complaints, public.complaint_feedback, public.complaint_attachments, public.notifications",
            "SELECT, INSERT, DELETE ON public.revoked_sessions, public.account_actions",
            "SELECT, INSERT, UPDATE, DELETE ON public.rate_windows",
            "SELECT, INSERT, UPDATE (status, tx_hash) ON public.blockchain_audit_records",
            "SELECT, INSERT, UPDATE (name, phone, city, state, language, email_updates, email_verified, session_version, password_hash) ON public.users",
        ]
        for privilege in grants:
            conn.execute(
                sql.SQL("GRANT " + privilege + " TO {}").format(sql.Identifier(role))
            )
    print("Applied runtime grants.")


if __name__ == "__main__":
    grant_runtime()
