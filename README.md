# JanSetu

JanSetu is an educational civic-service portal. A citizen can report a local issue, follow its timeline, attach evidence, rate a resolution and reopen the case. Department staff work from a scoped queue. The public transparency page shows aggregate service statistics.

**JanSetu is live on Vercel Hobby and Neon Free.** The login page displays the fictional citizen credentials. Use demo data only. [Open the portal](https://jansetu-bay.vercel.app) · [API readiness](https://jansetu-api.vercel.app/ready) · [Verification](docs/verification.md)

![JanSetu homepage with service shortcuts and an illustrated neighbourhood map](docs/screenshots/desktop.png)

[Mobile screenshot](docs/screenshots/mobile.png)

## Verified workflows

- A browser test signs in as a citizen, files a complaint, signs in separately as an officer, assigns the complaint and checks the citizen's timeline. It then resolves, rates and reopens the case.
- API tests exercise department and citizen access rules, persistent feedback, private attachment access, internal comments, duplicate merges, invalid transitions and repeated SLA escalation.
- The local audit verifier recomputes event hashes in sequence and identifies a modified record. The optional EVM adapter signed a transaction on a local Hardhat network and verified its receipt after the second confirmation.
- The public analytics service returns median and 90th-percentile resolution times, SLA compliance, monthly category counts and coarse location cells. Tests use known durations to check the calculations.
- The language selector persists English, Hindi or Marathi across navigation. Stored complaint text, some operational messages and source citations retain their original language.
- The synthetic English classifier achieved **0.407 holdout accuracy on 27 examples**. Its per-class scores and confusion matrix are published. [Baseline report](docs/ai-pipeline.md)

## Architecture

```mermaid
flowchart LR
  Browser[Next.js 15 portal] --> API[FastAPI routers]
  Scheduler[Scheduled GitHub Action] --> API
  API --> ORM[SQLAlchemy]
  ORM --> DB[(SQLite or PostgreSQL)]
  API --> ML[Local scikit-learn baseline]
  API --> Files[Private files in filesystem mode]
  API -. optional signed transaction .-> EVM[JanSetuAudit contract]
```

## Run locally

Use Python 3.12 and Node 24 for the documented setup. The Compose build installs its own dependencies.

In PowerShell, from the repository root, start the API in demo mode.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:ENV = 'demo'
$env:DEMO_MODE = 'true'
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal start the portal.

```powershell
cd frontend
npm ci
$env:NEXT_PUBLIC_API_URL = 'http://localhost:8000'
npm run dev
```

Open `http://localhost:3000`. API documentation is at `http://localhost:8000/docs`. The demo banner shows the fictional citizen credentials. The seeded road officer is `officer@jansetu.demo` and uses the same demo password. Use a separate database for real accounts.

## Run with Docker

```sh
docker compose up --build
```

The default stack starts a PostGIS database, a migrating API and the frontend. The Compose acceptance run passed the complaint smoke test and all three browser scenarios. The local EVM node is available through the optional `chain` profile.

## Configuration

Set variables in the process environment or hosting dashboard. The backend reads process variables. The frontend embeds its public API URL at build time.

| Variable | Purpose |
| --- | --- |
| `ENV` | `development`, `test`, `demo` or `production` |
| `DATABASE_URL` | SQLite file locally or a PostgreSQL connection string. Both `postgres://` and `postgresql://` are normalized to the psycopg 3 driver |
| `SECRET_KEY` | Private JWT signing secret, at least 32 characters in production |
| `JWT_EXPIRE_MINUTES` | Token lifetime, default 720 minutes |
| `DEMO_MODE` | Enables fictional seeds, the credentials banner and demo limits. Production rejects demo mode |
| `SEED_DEMO_DATA` | Legacy demo alias, also rejected in production |
| `CORS_ORIGINS` | Comma-separated exact frontend origins, including any permitted preview origins |
| `NEXT_PUBLIC_API_URL` | Public backend origin used by Next.js |
| `PORT` | Backend listening port in the container, default 8000 |
| `ATTACHMENT_STORAGE`, `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Choose `filesystem` (default, uses `UPLOAD_DIR`) or `database` (hosted demo). Demo uploads are capped at 2 MiB and three per case |
| `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD` | Optional input to the administrator CLI. Interactive passwords are hidden |
| `ESCALATION_TOKEN` | Scheduler credential for the protected escalation endpoint |
| `BLOCKCHAIN_RPC_URL`, `BLOCKCHAIN_CONTRACT_ADDRESS`, `BLOCKCHAIN_PRIVATE_KEY`, `BLOCKCHAIN_CONFIRMATIONS` | Optional EVM connection, contract, authorized signer and confirmation depth |

For a non-demo installation, run migrations and create staff from the backend directory.

```sh
alembic upgrade head
python -m app.cli create-admin --email admin@example.org
python -m app.cli create-staff --email officer@example.org --role department_officer --department "Road Maintenance"
```

## Checks

| Directory | Command |
| --- | --- |
| `backend` | `python -m pytest --cov=app --cov-report=term-missing` |
| `backend` | `alembic upgrade head && alembic check` |
| `backend` | `ruff check app tests migrations` and `mypy --check-untyped-defs --ignore-missing-imports app` |
| `frontend` | `npm run typecheck`, `npm test`, `npm run build` |
| `qa` | `npm install`, `npm run lint`, `npx playwright install chromium`, `npm run test:e2e` against the running demo |
| `blockchain` | `npm install && npm test` |
| Repository root | `python ml/training/train_classifier.py` and `bash scripts/smoke.sh "$API_BASE_URL"` |

The smoke script needs `SMOKE_EMAIL` and `SMOKE_PASSWORD` for a test citizen and **creates a complaint**. For Postgres tests use a disposable database and set both `DATABASE_URL` and `TEST_DATABASE_URL`. The GitHub workflow includes SQLite, Postgres, browser, image build, contract and secret-scan jobs. [CI configuration](.github/workflows/ci.yml)

## Deployment and limits

The hosted portal and API use separate Vercel Hobby projects. Neon Free stores complaints, audit history and private attachment bytes. Cold starts and free-tier storage and compute quotas apply. The public installation uses the local hash-chain verifier. Independent EVM anchoring requires a separately configured signer and contract. [Deployment steps](DEPLOY_STEPS.md) · [Security](docs/security.md) · [Audit design](docs/blockchain.md)

Licensed under the [MIT License](LICENSE).
