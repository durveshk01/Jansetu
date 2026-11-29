# Database and migrations

The initial revision creates users, departments, complaints, histories, notifications, private attachment metadata and audit records. The next revision adds officer assignments, duplicate links, resolution and escalation times, version counters, feedback, internal comments and per-complaint hash sequence numbers. The third revision adds signed transaction reservations and the eight routing departments.

Production uses migrations. The in-memory SQLite development path can use SQLAlchemy metadata creation. File-backed SQLite runs migrations. An older unversioned SQLite database is stamped only if its reflected tables match the frozen initial schema. A database previously stamped with the empty initial revision can apply the subsequent repair. Back up an existing database before upgrading it.

From `backend`, set `DATABASE_URL`, then run `alembic upgrade head` and `alembic check`. The app and migration runner use the same psycopg URL normalization. The baseline was generated against empty PostgreSQL 16.16. The PostGIS drift check returned `No new upgrade operations detected.` after migration. [Verification](verification.md)
