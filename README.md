# JanSetu

JanSetu connects citizens reporting local problems with the department responsible for the work. Each complaint has a tracking ID, private evidence, a recorded history and a service deadline. Citizens can reply to information requests, follow public updates, rate a completed resolution and reopen it. Staff can assign work, review routing suggestions, coordinate privately and record the outcome.

**Production** runs on Vercel and Neon PostgreSQL. Register a citizen account to file a complaint. The public transparency dashboard requires no account. [Portal](https://jansetu-civic-six.vercel.app) · [Public dashboard](https://jansetu-civic-six.vercel.app/transparency) · [API readiness](https://jansetu-civic-api.vercel.app/ready) · [Release verification](docs/verification.md)

The November demonstration has separate synthetic records and shared accounts. Use it for practice. [Demonstration](https://jansetu-bay.vercel.app)

![JanSetu portal with service shortcuts and illustrated neighbourhood](docs/screenshots/desktop.png)

## Citizen, officer and public services

- Registration, login, per-session logout, password changes, profile editing and persistent English, Hindi or Marathi preferences. A password change ends other sessions. Optional verified-email recovery requires a configured sender.
- Filing supports a category, original description, affected-person count, coordinates or a location description, district, locality and optional evidence. Per-citizen retry keys protect repeat submissions. Authorized users can download evidence and withdraw eligible files.
- Department officers can claim a case, add public updates or internal notes and record a resolution. Supervisors can reassign work. Department dashboards show current assignments, overdue work, performance and escalation history. Database scope checks protect each operation.
- SLA clocks support information-request pauses, configured Indian holiday dates and category or department targets. A scheduled worker processes missed deadlines after restarts. Each escalation persists a single event and notifies a supervisor or administrator.
- Public reports use real operational rows, including total, pending, resolved, overdue, resolution rate, median, 90th percentile and SLA compliance. Category, department, monthly and geographic breakdowns suppress small contributor groups.
- Routing assistance records its source, version and original-text excerpt. A synthetic English test set of 27 examples yielded 0.444 accuracy and 0.464 macro F1. A multilingual vocabulary or staff review handles low model scores. Staff can record corrections. [Evaluation and confusion matrix](docs/ai-pipeline.md)

## Architecture

The Next.js 15 App Router calls FastAPI over HTTPS. SQLAlchemy and Alembic manage PostgreSQL and development SQLite. Production uses private database-backed evidence and SHA-256 checksums. The local audit chain works without a blockchain connection. Optional EVM anchoring verifies signed transaction receipts. [Architecture](docs/architecture.md) · [Database](docs/database.md) · [API](docs/api.md) · [Audit design](docs/blockchain.md)

## Run locally

With Docker installed, start the sample portal and API from the repository root.

```sh
docker compose up --build --wait
```

Open `http://localhost:3000`. The API documentation is at `http://localhost:8000/docs`. Compose uses a PostGIS database, named volumes and an explicitly seeded demonstration. Its sign-in banner identifies the sample citizen. Set `API_PORT` and `WEB_PORT` before building to choose other ports.

For a fresh development installation in PowerShell, use Python 3.12 and Node 24. In one terminal run the API.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal run the frontend.

```powershell
cd frontend
npm ci
$env:NEXT_PUBLIC_API_URL = 'http://localhost:8000'
npm run dev
```

To create staff from a trusted backend shell, run the commands below with the intended database configured. Password input is hidden. The CLI refuses to convert an existing citizen implicitly.

```sh
python -m app.cli create-admin --email admin@example.org
python -m app.cli create-staff --email officer@example.org --role department_officer --department "Road Maintenance"
```

## Tests

| Directory | Checks |
| --- | --- |
| `backend` | `python -m alembic upgrade head`, `python -m alembic check`, `python -m pytest --cov=app`, `ruff check app tests migrations`, `mypy --check-untyped-defs --ignore-missing-imports app` |
| `frontend` | `npm ci`, `npm test`, `npm run typecheck`, `npm run build` |
| `qa` | `npm ci`, `npm run lint`, `npx playwright install chromium`, `npm run test:e2e` against the local stack |
| `blockchain` | `npm ci`, `npm test`. Run `scripts/check_anchor.py` with the chain dependencies against a disposable Hardhat node |
| Repository root | `python ml/training/train_classifier.py` reproduces the synthetic evaluation |

Set `TEST_DATABASE_URL` only to a disposable database. The tests seed fictional accounts and write fixtures. For PostgreSQL on Windows with an IPv4-only Docker mapping, use `127.0.0.1` in the test connection. Production browser tests support dedicated verification accounts through `JANSETU_QA_LIVE=1`. [CI](.github/workflows/ci.yml) · [Verification](docs/verification.md)

[Deployment, environment variables and troubleshooting](DEPLOY_STEPS.md) · [Security](docs/security.md) · [Release audit](docs/release-audit.md) · [MIT license](LICENSE)
