"""Provision an isolated JanSetu database using an existing project-owned PostgreSQL binding.

Run in a trusted release job. DATABASE_URL stays in that job. A fresh random resource
identifier plus role comments prevent retries from adopting pre-existing resources.
Only the new database's name and endpoint hostname are reported.
"""

import json
import os
import re
import sys

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict


def provision() -> None:
    spec = json.loads(os.environ["JANSETU_DB_PROVISION"])
    name = spec["database"]
    if not re.fullmatch(r"jansetu_civic_[a-f0-9]{8}", name):
        raise ValueError("Invalid release database name")
    config = conninfo_to_dict(
        os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    )
    host = config["host"]
    if (
        not re.fullmatch(r"[a-z0-9.-]+\.neon\.tech", host)
        or config.get("dbname") == name
    ):
        raise ValueError("Expected the existing Neon source binding")
    config["host"] = host.replace("-pooler.", ".", 1)
    config.update(sslmode="require", connect_timeout="20")
    owner, app = name + "_migrate", name + "_app"
    marker = "JanSetu isolated release database " + name
    for key in ("migration_password", "app_password"):
        if len(spec[key]) < 40:
            raise ValueError(
                "Use independently generated application and migration credentials"
            )
    if spec["migration_password"] == spec["app_password"]:
        raise ValueError("Use independent credentials")
    with psycopg.connect(**config, autocommit=True) as conn:
        with conn.transaction():
            for role, key in ((owner, "migration_password"), (app, "app_password")):
                found = conn.execute(
                    "SELECT shobj_description(oid,'pg_authid') FROM pg_roles WHERE rolname=%s",
                    (role,),
                ).fetchone()
                if found:
                    if found[0] != marker:
                        raise ValueError(
                            "Existing role belongs to another installation"
                        )
                    continue
                conn.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(spec[key])
                    )
                )
                conn.execute(
                    sql.SQL("COMMENT ON ROLE {} IS {}").format(
                        sql.Identifier(role), sql.Literal(marker)
                    )
                )
        existing = conn.execute(
            "SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname=%s",
            (name,),
        ).fetchone()
        if existing and existing[0] != marker:
            raise ValueError("Existing database belongs to another installation")
        if not existing:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            conn.execute(
                sql.SQL("COMMENT ON DATABASE {} IS {}").format(
                    sql.Identifier(name), sql.Literal(marker)
                )
            )
        with conn.transaction():
            conn.execute(
                sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                    sql.Identifier(name)
                )
            )
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(
                    sql.Identifier(name), sql.Identifier(owner), sql.Identifier(app)
                )
            )
    with psycopg.connect(**{**config, "dbname": name}) as conn:
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(
                sql.Identifier(owner)
            )
        )
        conn.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(app))
        )
    print("JANSETU_DB_HOST=" + host)
    print("JANSETU_DB_NAME=" + name)


if __name__ == "__main__":
    try:
        provision()
    except (psycopg.Error, ValueError, KeyError) as exc:
        # Connection errors can contain a DSN. Report the failure class and SQLSTATE only.
        print(
            "Database provisioning failed:",
            type(exc).__name__,
            getattr(exc, "sqlstate", None),
            file=sys.stderr,
        )
        sys.exit(1)
