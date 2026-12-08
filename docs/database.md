# Database, persistence and migrations

Use a dedicated PostgreSQL database for operational records. Alembic creates the tables and routing departments. File-backed development SQLite databases migrate at startup with foreign keys enabled. An unversioned legacy SQLite database is stamped only after its schema matches the frozen initial migration.

| Revision | Change |
| --- | --- |
| `e7bb66649cea` | Initial relational schema |
| `b48da7f03ce1` | Assignment, versioning, resolution, feedback, internal notes and per-case audit sequences |
| `dd91afc8a238` | Routing departments and signed transaction outbox |
| `9c1e8507a2bd` | Private binary evidence in PostgreSQL |
| `3bd71ac240ae` | Submission retry keys, recommendation snapshots, SLA pauses, evidence integrity, history and notification delivery |
| `ca920d1396fb` | Single-use email actions, account session versions and delivery retry windows |
| `4e063ba9c857` | Verification and disabled flags, shared rate windows |

Set the direct migration-login connection as `DATABASE_URL` inside a trusted environment. From `backend`, run `python -m alembic upgrade head` followed by `python -m alembic check`. Set `APPLICATION_ROLE` to the unprivileged runtime login and run `python ../scripts/grant_runtime.py`. The current schema uses application-generated IDs and has no runtime sequence requirement. The release readiness endpoint checks the Alembic revision.

The production process receives the pooled runtime URL. Keep the migration login outside the application environment. Private attachment bytes, metadata and checksums live in the same transaction in database mode. Filesystem mode needs a persistent private mount and an unchanged upload root across restarts. Deleted evidence retains a tombstone and audit event.

For historical attachments with null digests, attach the original storage volume and run `python -m app.cli baseline-evidence`. The command inventories available bytes, records a dated audit reference and lists unavailable object IDs. A repeat skips completed records. This establishes integrity from the inventory date. Earlier contents require an independent backup or digest.

Back up the database and any filesystem evidence before upgrades. A restore must include both when using filesystem mode. On 8 December a logical backup of the live PostgreSQL 18 application schema was restored in an isolated PostgreSQL 18 instance. The schema revision and record counts matched at the same source snapshot. All four active binary attachments matched their SHA-256 digests. Provider point-in-time recovery, role recreation and regional failover require separate exercises.

[Deployment](../DEPLOY_STEPS.md) · [Verification](verification.md)
