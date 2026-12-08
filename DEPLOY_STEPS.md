# Deploy and operate JanSetu

The production frontend is `jansetu-civic` and its API is `jansetu-civic-api`. Neon hosts the operational database in an existing project with a separate migration login and runtime login. Public service origins are assigned by Vercel and can differ from project names. [Portal](https://jansetu-civic-six.vercel.app) · [Readiness](https://jansetu-civic-api.vercel.app/ready)

## Database and evidence

1. Create an isolated PostgreSQL database with TLS. Give a migration login schema creation rights. Give a distinct runtime login database connection and schema usage. Revoke public schema creation. Keep the direct migration URL in a trusted release environment.
2. From `backend`, install `requirements.txt` with Python 3.12. Set the direct migration URL as `DATABASE_URL`. Run `python -m alembic upgrade head` and `python -m alembic check`.
3. Set `APPLICATION_ROLE` to the runtime login name. Run `python ../scripts/grant_runtime.py`. Verify that the runtime login can read `alembic_version` and `departments` and lacks schema creation and complaint deletion privileges.
4. Use the pooled runtime URL for the API. Select `ATTACHMENT_STORAGE=database` on serverless hosts. Back up the database, including binary evidence. For a filesystem deployment, back up and mount the private evidence volume separately. [Migration history and legacy evidence](docs/database.md)

## Hosting and configuration

Connect the two Vercel projects to the repository, with roots `frontend` and `backend`, framework presets Next.js and FastAPI and production branch `production`. Set variables in the corresponding production environment. Redeploy after changing them. The backend reads process variables. Next.js embeds the public API origin at build time.

| Variable | Setting or meaning |
| --- | --- |
| `ENV`, `DEMO_MODE`, `SEED_DEMO_DATA` | Use `production`, `false`, `false`. The last two default to false. Production checks for legacy demo seeds on startup |
| `DATABASE_URL` | Private pooled PostgreSQL URL for the API. Use a direct migration URL in the migration job |
| `SECRET_KEY`, `JWT_EXPIRE_MINUTES` | Independently generated signing secret of at least 32 characters. This installation uses 120-minute sessions |
| `CORS_ORIGINS` | Exact permitted HTTPS portal origins. The first origin is used for account action links. Production uses `https://jansetu-civic-six.vercel.app` |
| `NEXT_PUBLIC_API_URL` | Set on the frontend to `https://jansetu-civic-api.vercel.app` for this installation |
| `ATTACHMENT_STORAGE`, `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Choose `database` or private persistent `filesystem`. Application default is 10 MiB. Vercel caps files at 4 MiB and demo mode further limits uploads |
| `SLA_CATEGORY_HOURS`, `SLA_DEPARTMENT_HOURS` | JSON objects mapping exact category or department names to target hours. The shorter configured target wins. High and critical urgency retain their shorter caps |
| `SLA_HOLIDAYS` | JSON array of local dates, for example `["2027-01-26"]`. Excludes configured Indian calendar dates. Timestamps are stored in UTC |
| `ESCALATION_TOKEN` | Private random scheduler bearer secret. Configure the same value in GitHub Actions |
| `RESEND_API_KEY`, `NOTIFICATION_FROM` | Optional Resend secret and a verified sender. Both must be set for email verification and recovery. Complaint email also requires a verified recipient and opt-in. SMS has no provider adapter in this release |
| `BLOCKCHAIN_RPC_URL`, `BLOCKCHAIN_CONTRACT_ADDRESS`, `BLOCKCHAIN_PRIVATE_KEY`, `BLOCKCHAIN_CONFIRMATIONS` | Optional EVM settings. Install `requirements-chain.txt`, fund a dedicated signer, authorize it in the contract and set confirmation depth. Never publish a signing key |
| `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD` | Optional administrative CLI inputs. Omit the password to use its hidden prompt |
| `JANSETU_RELEASE_SHA` | For a manual clean-source deployment, set this to the source commit on both services and at frontend build time. Git deployments use `VERCEL_GIT_COMMIT_SHA` |
| `PORT` | Container listen port, default 8000 for the API |

The optional Render blueprint uses Docker and private database evidence. Its default startup command runs Alembic, so complete migrations with the migration login before starting a least-privilege runtime. Compose in this repository is for local demonstration.

## Delivery and scheduling

The GitHub environment `jansetu-production` allows the `main` branch. Set its secret `MIGRATION_DATABASE_URL` and variable `APPLICATION_ROLE`. Set repository variables `CIVIC_GIT_DELIVERY=true`, `API_BASE_URL` and `PORTAL_ORIGIN`. After CI passes on main, the publication job checks release order, migrates PostgreSQL, applies runtime grants and advances the `production` branch by fast-forward. Vercel's Git integration builds the two project roots. The final job checks the revision actually serving both origins, readiness, CORS and operational reporting.

Set the repository secret `ESCALATION_TOKEN` to match the API. The workflow requests a run at minute 17 of every UTC hour. Actual dispatch depends on GitHub. Each run catches up eligible cases in bounded batches and services the email outbox. A manual dispatch can recover from a missed run. Check both the Action response count and the server-side escalation history. [CI](.github/workflows/ci.yml) · [Scheduler](.github/workflows/escalations.yml)

## Acceptance and recovery

For a logical recovery rehearsal on database-backed evidence, use a trusted workstation with Docker and the backend Python dependencies. Set libpq's `PGHOST` to the direct database endpoint and supply `PGDATABASE`, `PGUSER` and `PGPASSWORD` from the secret store. Set `PGSSLROOTCERT` to a trusted PEM bundle if the local libpq installation needs it. Run `python scripts/verify_restore.py`. The command takes one read-only snapshot, restores the public schema into a temporary PostgreSQL container using memory-backed storage, compares counts and checks every active evidence digest. The container opens no listening TCP port. Reapply runtime grants when restoring to a replacement service. Provider backup retention and point-in-time recovery are separate settings.

- Run `python scripts/verify_production.py API_ORIGIN PORTAL_ORIGIN COMMIT_SHA` with the actual origins and full release SHA. Check a citizen registration, the resulting timeline, an officer assignment, resolution, feedback and a byte-matching authorized download.
- Use dedicated verification accounts with the database flag set before filing any synthetic cases. The browser suite accepts `JANSETU_QA_<ROLE>_EMAIL` and `JANSETU_QA_<ROLE>_PASSWORD` for CITIZEN, OFFICER, ADMIN and REGISTRATION. Supply a fresh registration identity. Set `JANSETU_QA_LIVE=1` and `WEB_URL`. Retire these accounts after the check. Privileged accounts are created only through a trusted operator.
- If readiness returns 503, check the migration revision, runtime grants and database connectivity. A healthy process alone cannot establish readiness.
- If sign-in or uploads fail in the browser, check the portal's actual alias, the API's response to its preflight, the built API URL and the HTTP status. A 413 means the provider or application body limit was reached. A 409 on download means the stored digest disagrees with the bytes.
- For delayed email, inspect the notification's provider status, opt-in and verified address. Provider acceptance and final mailbox delivery are separate. A missing email configuration leaves in-app notifications operational.
- For a deployment regression, restore the previous compatible Vercel deployments. Review schema compatibility before rolling back application code. Restore database backups to an isolated database and check evidence before switching the runtime connection. [Release verification](docs/verification.md)
