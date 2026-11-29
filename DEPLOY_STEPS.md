# Publish a JanSetu demonstration

**Cloud release ready, not deployed.** Local acceptance covered PostgreSQL migrations, Docker Compose, the browser workflow and a confirmed Hardhat receipt. The public release still needs a successful GitHub Actions run and a live smoke test. [Verification](docs/verification.md)

## 1. Verify the release in a writable checkout

1. Use the prepared `feature/production-ready` checkout. Confirm the release commits with `git log --oneline` and the destination with `git remote get-url origin`.
2. Run `docker compose up --build`. In a separate shell set the fictional test citizen's `SMOKE_EMAIL` and `SMOKE_PASSWORD`, then run `bash scripts/smoke.sh http://localhost:8000`.
3. To repeat database acceptance, use a **fresh disposable PostgreSQL database**. From `backend`, set `DATABASE_URL`, run `alembic upgrade head` and `alembic check`, set `TEST_DATABASE_URL` to the same database and run `python -m pytest --cov=app`.
4. Push with `git push -u origin feature/production-ready`. Open a pull request against `main`, wait for the backend, frontend, integration, contract and secrets jobs, and merge after they pass. Check the Actions run on the resulting main commit.

## 2. Create the Neon database

1. In Neon Console select **New project**, choose **Free**, select a nearby region and create the project.
2. In the project overview select **Connect**. Choose the application database and owner role, turn connection pooling off for the initial migration and copy the PostgreSQL connection string including its TLS parameters.
3. Store the URL in the hosting secret named `DATABASE_URL`. Use a separate project or branch for the disposable migration and CI checks.

The official Free page listed 100 CU-hours per project per month and 1 GB storage per project when checked on November 28, 2026. [Neon pricing](https://neon.com/pricing) · [Connection guide](https://neon.com/docs/connect/connect-from-any-app)

## 3. Deploy the API on Koyeb

1. In the Koyeb control panel create a **Web Service**, select **GitHub**, authorize the repository and choose `durveshk01/Jansetu` and the verified release branch or commit.
2. Select the **Dockerfile** builder. Use the repository root as the build context and `backend/Dockerfile` as the Dockerfile path. Keep the image's default command. It runs migrations before starting Uvicorn.
3. Select the **Free** instance. Expose port **8000** over HTTP, route `/` to it, and set the HTTP health check path to `/ready`.
4. Add these environment variables before clicking **Deploy**.

| Setting | Public fictional demo | Private production installation |
| --- | --- | --- |
| `ENV` | `demo` | `production` |
| `DEMO_MODE` | `true` | `false` |
| `DATABASE_URL` | Dedicated demo Neon URL | Separate production database |
| `SECRET_KEY` | Random secret | Separate random secret, at least 32 characters |
| `CORS_ORIGINS` | Exact Vercel origin when assigned | Exact approved frontend origins |
| `PORT` | `8000` | `8000` or platform port |
| `UPLOAD_DIR` | `/tmp/jansetu-uploads`, ephemeral | Persistent private filesystem |
| `ESCALATION_TOKEN` | Random scheduler secret if enabling cron | Separate scheduler secret |

Generate each secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and store it in the appropriate secret field. All optional variables are listed in the README. For production, use the service console or a secured administrative workstation pointed at the same migrated database to run `python -m app.cli create-admin`. Shared demo accounts are unsuitable for real reports.

5. Read the deployment logs. Copy the assigned HTTPS origin. Run `curl -fsS "$API_BASE_URL/health"` and `curl -fsS "$API_BASE_URL/ready"`. A startup failure or failed readiness check needs investigation before configuring the frontend.

Koyeb's official instance reference listed one free web instance per organization, 512 MB RAM, 0.1 vCPU, 2 GB SSD and scale-to-zero after one idle hour. The free filesystem is unsuitable for durable evidence retention. Account eligibility and this deployment have not been verified. [Koyeb instances](https://www.koyeb.com/docs/reference/instances)

## 4. Deploy the frontend on Vercel

1. Choose **Add New → Project → Import Git Repository** and select this repository.
2. Select the **Next.js** framework and edit **Root Directory** to `frontend`.
3. Add `NEXT_PUBLIC_API_URL` with the Koyeb HTTPS origin. Set separate preview values if previews use a different API. Deploy.
4. Copy the production frontend origin. Update Koyeb's `CORS_ORIGINS` to this exact origin and redeploy the backend. Add individual preview origins as needed. A change to `NEXT_PUBLIC_API_URL` requires a new frontend build.
5. Open the portal and complete the citizen → officer → citizen workflow. Check the browser network panel and the API request IDs on failures.

The official Hobby page listed a free tier, 100 deployments per day and 50 domains per project when checked. Confirm the plan fits the intended use. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Fair-use guidelines](https://vercel.com/docs/limits/fair-use-guidelines)

## 5. Enable escalation and verify the live demo

1. In GitHub open **Settings → Secrets and variables → Actions**. Add the repository variable `API_BASE_URL` and the repository secret `ESCALATION_TOKEN` matching the API.
2. Under **Actions → Escalate overdue complaints**, run the workflow manually and inspect its response. The scheduled job processes up to 100 due records each hour.
3. Set `SMOKE_EMAIL` and `SMOKE_PASSWORD` for a test citizen. Run `bash scripts/smoke.sh "$API_BASE_URL"`. Retain the status responses and tracking ID without exposing the bearer token.
4. Record the public frontend/API URLs and the successful main-branch Actions run only after these checks succeed.

The repository includes an alternative Render blueprint. The Koyeb instructions above are the checked pricing target. A Render deployment and its current plan eligibility are not verified.
