# Deploy the JanSetu demo

The live demo uses **Vercel Hobby** for both applications and **Neon Free** for PostgreSQL. The deployments were published from clean Git archives with the Vercel CLI. The steps below also work for a new installation using the dashboards. [Live portal](https://jansetu-bay.vercel.app) | [API readiness](https://jansetu-api.vercel.app/ready) | [Verification](docs/verification.md)

## 1. Prepare the database

1. In Neon Console, choose **New project**, select **Free**, name the project and enable PostgreSQL. The deployed JanSetu database is in AWS US East 2.
2. Open **Connect** and turn connection pooling off. Set the direct connection string, including its TLS parameters, as `DATABASE_URL` in a local administrative shell.
3. From a checkout of the release, open `backend`, install `requirements.txt`, then run the following before deploying the API. Repeat the migration and drift checks on later schema releases.

```sh
python -m alembic upgrade head
python -m alembic check
```

4. For this fictional demo, set `ENV=demo` and `DEMO_MODE=true` and run `python -c "from app.seed import seed; seed()"`. In the Neon connection dialog, turn pooling on and copy the pooled URL for the API. Keep both connection strings in private settings.

The free project reported 1 GB storage and scale-to-zero when idle. Check the current allowance before creating another installation. [Neon pricing](https://neon.com/pricing)

## 2. Deploy the FastAPI service

In Vercel, use a Hobby team and choose **Add New > Project**. Import the repository, select `backend` as **Root Directory** and choose **FastAPI**. For a CLI upload of the contents of `backend` alone, use `.` as the project root instead. The entrypoint is `app/main.py`. The committed Vercel configuration includes the classifier artifact.

Set these **Production** environment variables before deploying.

| Variable | Demo value |
| --- | --- |
| `ENV`, `DEMO_MODE` | `demo`, `true` |
| `DATABASE_URL` | Pooled Neon URL as a secret |
| `SECRET_KEY` | Private random signing key as a secret |
| `ESCALATION_TOKEN` | A separate random secret, also used by the GitHub workflow |
| `ATTACHMENT_STORAGE` | `database` to retain evidence across function restarts |
| `CORS_ORIGINS` | Exact HTTPS frontend origin, currently `https://jansetu-bay.vercel.app` |

Generate independent random keys, for example with Python's `secrets.token_urlsafe(48)`. Store values in provider secret fields. For a private installation, use a separate database, `ENV=production`, `DEMO_MODE=false` and the administrator bootstrap CLI documented in the README.

Click **Deploy**, copy the stable production origin and verify both `/health` and `/ready`. The deployed API origin is `https://jansetu-api.vercel.app`. [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi) | [Vercel Hobby](https://vercel.com/docs/plans/hobby)

## 3. Deploy the portal

1. Create or open the JanSetu frontend project in the same Hobby team. Select the **Next.js** preset and `frontend` as the root relative to the Git repository.
2. Add `NEXT_PUBLIC_API_URL` to Production with the stable API origin. Deploy after setting it, since Next.js embeds the value at build time.
3. If the assigned production hostname differs from the configured frontend origin, update the API's `CORS_ORIGINS` and redeploy the API.
4. Sign in using the fictional credentials shown by the demo and submit a test complaint. To repeat the hosted browser scenarios, set `WEB_URL` to the frontend origin and run `npm run test:e2e` in `qa` with Playwright Chromium installed.

## 4. Enable escalation and repeat the smoke test

1. In GitHub, open **Settings > Secrets and variables > Actions**. Set the repository variable `API_BASE_URL` to the stable API origin and the repository secret `ESCALATION_TOKEN` to the same value configured on the API.
2. Open **Actions > Escalate overdue complaints > Run workflow** on `main`. Inspect the response count. The cron expression requests a run at minute 17 of each UTC hour. GitHub controls actual dispatch time.
3. Set `SMOKE_EMAIL` and `SMOKE_PASSWORD` for a fictional test citizen. From the repository root run `bash scripts/smoke.sh "$API_BASE_URL"`. It signs in, creates a complaint and checks that the citizen can find it.

## Docker hosts

The API image remains available for Koyeb or Render. Use the repository root as build context, `backend/Dockerfile` as the Dockerfile and `/ready` for health checks. The default container command runs migrations before Uvicorn and honors `PORT`. Use private persistent storage for filesystem uploads or select the database attachment mode. Koyeb onboarding did not offer service creation during this release. The live installation uses the existing Vercel Hobby team. [Render free instances](https://render.com/docs/free) | [Koyeb instances](https://www.koyeb.com/docs/reference/instances)
