# Architecture

Next.js 15 renders the public portal, citizen workspace and staff workspace. The browser calls a separate FastAPI service over HTTPS with a bearer session. The portal uses English, Hindi or Marathi labels. Citizen narratives and officer comments retain their original text.

FastAPI groups account actions, complaints, departments, notifications, reporting, GIS, routing assistance and audit verification into routers. SQLAlchemy sessions carry each case mutation, history entry, notification and hash-chain append through one transaction. PostgreSQL row locks serialize related changes and the complaint version detects stale writers. Citizens own their reports. Department roles inherit a department scope. A separate flag isolates release-verification fixtures from operational queues, recipients and public reports.

| Component | Responsibility |
| --- | --- |
| PostgreSQL | Accounts, case state, histories, outbox, rate windows, private evidence bytes and hashes |
| Alembic | Versioned schema and eight routing departments, independent of demo seeding |
| Local inference | Lazy-loaded scikit-learn model, multilingual vocabulary fallback, original-text excerpts and staff overrides |
| Scheduling | GitHub Actions calls the token-protected escalation endpoint. The API selects due rows and retries eligible email |
| Mapping | Leaflet and OpenStreetMap tiles. The public grid uses generalized coordinates and distinct-contributor thresholds |
| Optional EVM | A signing outbox stores a transaction before submission. Receipt checks are independent of the local chain |

Queue queries use pagination, indexed department and creation fields, and a batched department lookup. PostgreSQL computes resolution percentiles in the database. Detail routes paginate history and evidence. Vercel serves the portal and Python API separately. The API uses a pooled Neon connection. The migration login uses the direct connection. Local Compose uses PostGIS, a volume for evidence and explicit demo settings.

[Database](database.md) · [API](api.md) · [Routing evaluation](ai-pipeline.md) · [Audit records](blockchain.md)
