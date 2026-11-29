# Architecture

The Next.js App Router renders public pages and guarded citizen and staff workspaces. The browser uses a typed HTTP client and bearer authorization. FastAPI repeats ownership and department checks for every private operation. The API groups authentication, complaints, administration, AI, maps, notifications, reporting and auditing into routers.

A complaint mutation, its status history, local audit event and notification share one database transaction. PostgreSQL row locks and complaint version checks protect transitions. The scheduler calls a bounded escalation batch. Public analytics expose monthly counts, timing statistics and coarse grid cells containing at least five coordinate observations.

SQLAlchemy targets SQLite locally and PostgreSQL for deployment. Alembic owns persistent schema revisions. Uploaded files live outside the public web directory. The optional EVM adapter submits hashed event references and reads transaction receipts. [Data model](database.md) · [Audit design](blockchain.md)
