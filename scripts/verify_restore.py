"""Rehearse a logical restore of JanSetu's PostgreSQL-backed evidence using Docker.

Set standard libpq PGHOST, PGDATABASE, PGUSER and PGPASSWORD variables for the
direct database connection. The source must support TLS with a public CA.
"""

import os
import subprocess
import time
import uuid
from contextlib import contextmanager

import psycopg

MANIFEST = """SELECT
    (SELECT version_num FROM alembic_version),
    (SELECT count(*) FROM users),
    (SELECT count(*) FROM complaints),
    (SELECT count(*) FROM complaint_status_history),
    (SELECT count(*) FROM blockchain_audit_records),
    (SELECT count(*) FROM notifications),
    count(*) FILTER (WHERE deleted_at IS NULL),
    count(*) FILTER (WHERE deleted_at IS NULL AND
        (content IS NULL OR sha256 IS NULL OR encode(sha256(content), 'hex') <> sha256))
    FROM complaint_attachments"""


@contextmanager
def recovery_server(major: int):
    name = "jansetu-restore-" + uuid.uuid4().hex
    subprocess.run(
        [
            "docker",
            "run",
            "--detach",
            "--rm",
            "--name",
            name,
            "--tmpfs",
            "/rehearsal:rw,mode=1777",
            "--env",
            "PGDATA=/rehearsal/data",
            "--env",
            "POSTGRES_HOST_AUTH_METHOD=trust",
            f"postgres:{major}-alpine",
            "-c",
            "listen_addresses=",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(90):
            ready = subprocess.run(
                [
                    "docker",
                    "exec",
                    name,
                    "sh",
                    "-c",
                    'test "$(cat /proc/1/comm)" = postgres && pg_isready -q -U postgres',
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Disposable PostgreSQL did not become ready")
        yield name
    finally:
        subprocess.run(
            ["docker", "rm", "--force", name], check=True, stdout=subprocess.DEVNULL
        )


def verify():
    with psycopg.connect(
        sslmode="verify-full",
        sslrootcert=os.getenv("PGSSLROOTCERT", "system"),
        connect_timeout=20,
    ) as source:
        major = source.info.server_version // 10000
        with recovery_server(major) as name:
            source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            snapshot = source.execute("SELECT pg_export_snapshot()").fetchone()[0]
            expected = source.execute(MANIFEST).fetchone()
            values = [
                source.info.host,
                str(source.info.port),
                source.info.dbname,
                source.info.user,
                source.info.password,
                snapshot,
            ]
            if any("\n" in v or "\r" in v for v in values):
                raise ValueError("A connection parameter contains a newline")
            # Only this pg_dump process receives the source credentials, through stdin.
            dump_command = """
set -eu
IFS= read -r PGHOST
IFS= read -r PGPORT
IFS= read -r PGDATABASE
IFS= read -r PGUSER
IFS= read -r PGPASSWORD
IFS= read -r snapshot
export PGHOST PGPORT PGDATABASE PGUSER PGPASSWORD
export PGSSLMODE=verify-full PGSSLROOTCERT=system PGCONNECT_TIMEOUT=20
umask 077
exec pg_dump --format=custom --schema=public --no-owner --no-acl \
    --snapshot="$snapshot" --file=/rehearsal/backup
"""
            subprocess.run(
                ["docker", "exec", "-i", name, "sh", "-c", dump_command],
                input=("\n".join(values) + "\n").encode(),
                check=True,
            )
            source.commit()
            # These processes inherit only the disposable server's local configuration.
            local = ["docker", "exec", name]
            subprocess.run(
                [*local, "createdb", "-U", "postgres", "-T", "template0", "recovery"],
                check=True,
            )
            restore = subprocess.run(
                [
                    *local,
                    "pg_restore",
                    "-U",
                    "postgres",
                    "-d",
                    "recovery",
                    "--clean",
                    "--if-exists",
                    "--no-owner",
                    "--no-acl",
                    "--exit-on-error",
                    "/rehearsal/backup",
                ],
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if restore.returncode:
                raise RuntimeError(
                    "pg_restore failed in the disposable recovery database"
                )
            actual = (
                subprocess.check_output(
                    [
                        *local,
                        "psql",
                        "-U",
                        "postgres",
                        "-d",
                        "recovery",
                        "-XAt",
                        "-v",
                        "ON_ERROR_STOP=1",
                        "-c",
                        MANIFEST,
                    ],
                    text=True,
                )
                .strip()
                .split("|")
            )
            if actual != [str(field) for field in expected] or expected[-1] != 0:
                raise RuntimeError(
                    "Restored counts, revision or evidence integrity failed verification"
                )
            print(
                f"PostgreSQL {major}, revision {actual[0]}. Restored {actual[2]} complaints, "
                f"{actual[3]} history entries, {actual[4]} audit entries, {actual[5]} notices "
                f"and {actual[6]} active evidence files. All evidence digests matched."
            )


if __name__ == "__main__":
    verify()
