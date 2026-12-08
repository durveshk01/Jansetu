# Verification record

## December 2026 operational release

The operational portal and API use separate Vercel projects. Neon PostgreSQL 18 stores the complaints and private attachment bytes. The November demonstration below is a separate installation. [Operational portal](https://jansetu-civic-six.vercel.app) · [API readiness](https://jansetu-civic-api.vercel.app/ready) · [Release audit and acceptance criteria](release-audit.md)

| Check | Observed result |
| --- | --- |
| December implementation and infrastructure | PR 3 merged. Seven test jobs passed on its main revision. The publication job was skipped in that run. The first live release was deployed separately and identified as `d40e5dc` on both public origins. [PR 3](https://github.com/durveshk01/Jansetu/pull/3) · [CI run](https://github.com/durveshk01/Jansetu/actions/runs/48044030958) |
| Online role workflows on the first live release | Four Playwright scenarios passed on the public portal. They covered registration, sign-in, private image upload, staff review, assignment, internal and public notes, resolution, feedback, reopening, in-app notifications, administration, language persistence and mobile navigation |
| Live scheduler | A controlled overdue verification case produced one escalation. The repeat run processed zero. [First dispatch](https://github.com/durveshk01/Jansetu/actions/runs/48042072027) · [Repeat dispatch](https://github.com/durveshk01/Jansetu/actions/runs/48043954148) |
| Permanent administrator | The designated account authenticated with the government administrator role. Its dashboard and escalation history returned HTTP 200. Its generated password is held in the operator's Windows-protected credential file |
| Hosted persistence | An independently saved receipt identifies a verification complaint, its timeline and a 76-byte PNG. The authorized download matched the recorded digest across deployments |
| Logical restore | A read-only export of the live application schema at revision `4e063ba9c857` restored on PostgreSQL 18. Six complaints, 32 history entries, 38 audit entries and 38 notices matched the snapshot. All four active evidence files matched their checksums. The temporary container was removed |
| Follow-up regression suite | 40 backend tests passed on SQLite and on PostgreSQL 16. Both include a restart, evidence integrity, paused SLA clocks and held-out authorization checks. The follow-up also exercises officer-reviewed priority on reopening and notification of the responsible staff member |
| Follow-up local browser and client | Six Playwright scenarios passed against the rebuilt Compose stack. Four public routes passed the automated axe WCAG A/AA checks after enlarging the account links. A simulated registration conflict displayed Marathi and Hindi feedback while preserving the entered name. All four API client tests passed |

Email acceptance and recovery were tested with a fixture provider. Production sender credentials and an approved SMS channel are unconfigured. The signed EVM receipt test uses a disposable chain. [Model evaluation](ai-pipeline.md) · [Operational configuration](../DEPLOY_STEPS.md)

## November verification history

The first local checks ran on November 28, 2026. The application ran on Windows with SQLite, Uvicorn, Next.js 15.5.28 and a real Chrome browser. The API and frontend used loopback ports 18061 and 13061. The local Python environment used installed packages and available offline copies. The frontend used the existing npm installation. The subsequent Compose and PostgreSQL acceptance run and the November 29 rerun are recorded below.

## Local results

| Check | Command | Observed result |
| --- | --- | --- |
| SQLite upgrade on an empty file | `python -m alembic upgrade head` | Applied `e7bb66649cea`, `b48da7f03ce1`, `dd91afc8a238` |
| SQLite schema drift | `python -m alembic check` | `No new upgrade operations detected.` |
| SQLite API and service tests | `python -m pytest -q -p no:cacheprovider --disable-warnings` | `24 passed, 1 warning` |
| Offline line tracing | Standard-library `trace.Trace` around pytest, including newly created worker threads | `1064 / 1872 = 56.8 %` of executable lines identified by Python trace under `backend/app`. The run passed 24 tests. This is a line-tracing measurement |
| Backend lint and types | `ruff check backend/app backend/tests backend/migrations`; `mypy --python-executable backend/.venv/Scripts/python.exe --check-untyped-defs --ignore-missing-imports backend/app` | `All checks passed!`; `Success: no issues found in 26 source files` |
| Administrator bootstrap, demo disabled | `python -m app.cli create-admin`, twice on a fresh disposable database | `Account created.` followed by `Account already exists.` |
| Production empty-secret check | Import `app.main` with `ENV=production` and an empty `SECRET_KEY` | Startup exited 1 with `Production requires a privately generated SECRET_KEY of at least 32 characters` |
| API client | `npm --prefix frontend test` | `tests 4`, `pass 4`, `fail 0` |
| Frontend lint | `eslint --config qa/eslint.config.cjs frontend/app frontend/lib` | Exit 0 |
| Browser tests | `playwright test --config qa/playwright.config.cjs` with `--repeat-each=3` against the local portal and API | Three distinct scenarios repeated three times: `9 passed (37.8s)`. Roles, report/assign/resolve/rate/reopen, language persistence, mobile navigation, keyboard focus and viewport overflow were exercised |
| Production frontend | `npm run typecheck`; `npm run build` from `frontend` | TypeScript and the Next.js production build completed locally |
| HTTP readiness | `curl --fail http://127.0.0.1:18061/ready` | `{"status":"ready"}` |
| Local smoke | `bash scripts/smoke.sh http://127.0.0.1:18061` | `{"status":"ok","service":"jansetu-api"}`, `Login OK`, `Created and listed JS-FB7E828A941A` |
| Process RSS | `python scripts/measure_rss.py 6244 http://127.0.0.1:18061` | Before inference **99.6 MiB**, after classifier **233.4 MiB**, after image analysis **237.4 MiB** |
| Classifier baseline | `python ml/training/train_classifier.py` | scikit-learn 1.9.0, 81 training rows, 27 held out, accuracy 0.407. Three classes had zero recall |
| Model consolidation | `rg --files -g '*.joblib'` | One artifact under `backend/ml/models` |
| Configuration syntax | Parse both workflow YAML files, Compose and Render with `yaml.safe_load` | `YAML parsed: 4` |

A separate migration exercise preserved an existing row in an unversioned legacy SQLite schema and advanced it to `dd91afc8a238`. A local scan of 134 candidate paths found zero matches for four high-confidence credential patterns. The hosted CI scan subsequently passed.

The measurements above use a single local API process and synthetic data. OpenCV was unavailable for a comparable legacy-process measurement. The image endpoint now uses Pillow. Browser screenshots come from the running site. [Desktop](screenshots/desktop.png) · [Mobile](screenshots/mobile.png)

## Release acceptance

| Environment | Exercise | Observed result |
| --- | --- | --- |
| PostgreSQL, November 28 | Generate the initial revision on empty PostgreSQL 16.16, upgrade to head, run the PostGIS drift check and execute pytest with coverage | No new upgrade operations detected. 24 tests passed with 76% application coverage. |
| Docker Compose, November 28 | Build both images, start the stack and run the smoke script and browser tests | Database, API and frontend came up. The smoke test created and listed `JS-FE71F3CDEC14`. All three browser tests passed in 12.2 seconds. |
| Local source scan, November 28 | Gitleaks with redacted output | Reported `no leaks found`. Hosted CI has a separate scan. |
| SQLite, November 29 | Migrate an empty database, check drift, run `python -m pytest -q -p no:cacheprovider --cov=app` | Applied all three revisions. No schema drift. 24 tests passed with 77% coverage and two upstream test-client deprecation warnings. |
| Static checks, November 29 | Ruff, mypy with `--check-untyped-defs --ignore-missing-imports`, frontend ESLint and TypeScript | All passed after typing the complaint analytics projection. Mypy checked 26 application files. |
| Frontend, November 29 | API client tests, Next.js production build and Playwright against the standalone server and a fresh demo API | Four client tests passed. The production build completed. All three browser scenarios passed in 8.2 seconds, including citizen filing, officer assignment and resolution, feedback and reopening. |
| HTTP, November 29 | Readiness and `bash scripts/smoke.sh http://127.0.0.1:18072` | Readiness returned HTTP 200. Login succeeded and the script created and listed `JS-AECFAE291502`. |
| Hardhat, November 29 | `npm test` in `blockchain`, then `python scripts/check_anchor.py --port 18572` against a disposable node | One contract test passed. On chain 31337, transaction `0xcb27b55a06ad578e48e2d2e6ad71eabaf1b7dcded8edc8f1e5834116206f8777` reached two confirmations. The API returned `VERIFIED ON-CHAIN` and retry kept the entry count at one. |

The November 28 PostgreSQL and Compose results come from the preceding release run. The Docker executable used for that run was inaccessible in the November 29 workspace. The saved PostgreSQL coverage data also reported 76%.

## Hosted demonstration, November 29, 2026

The initial release merged in [PR #1](https://github.com/durveshk01/Jansetu/pull/1). Its [main CI run](https://github.com/durveshk01/Jansetu/actions/runs/46258198274) passed all six jobs. The hosted attachment change and its tests are in [PR #2](https://github.com/durveshk01/Jansetu/pull/2).

| Check | Observed result |
| --- | --- |
| Hosting | The Next.js portal and FastAPI service are separate Vercel Hobby projects. The dedicated Neon project showed Free plan. |
| Schema | All four Alembic revisions applied to Neon. `alembic check` returned `No new upgrade operations detected.` |
| API smoke | `GET /health` and `GET /ready` returned HTTP 200. The smoke script logged in as the fictional citizen and created and listed `JS-E0D202675335`. |
| Browser acceptance | All three Playwright scenarios passed against the public portal in 34.3 seconds. These included citizen filing, officer assignment and resolution, citizen feedback and reopening, language persistence, and mobile keyboard navigation. |
| Private evidence | The test uploaded an 80-byte PNG. The authorized download matched the original bytes, a different citizen received HTTP 404, and the binary column in Neon held 80 bytes. |
| Classifier | A hosted request about a leaking water pipe returned the Water supply category with confidence 0.164. |
| Escalation | A manual dispatch of the hourly workflow processed 21 fictional overdue complaints. [Workflow run](https://github.com/durveshk01/Jansetu/actions/runs/46259690470) |
| Regression tests | The SQLite suite passed 25 tests with 77% coverage after adding the second attachment mode. Both database jobs, both frontend jobs (build and integration), the contract check and Gitleaks passed on the hosting PR. [PR CI](https://github.com/durveshk01/Jansetu/actions/runs/46259206414) |

The published memory figures are single-process local measurements. Production load capacity has not been benchmarked. EVM anchoring was exercised on a local Hardhat network. The public installation uses the database audit chain. Offline drafts and SMTP remain optional future features.

[Portal](https://jansetu-bay.vercel.app) | [API readiness](https://jansetu-api.vercel.app/ready) | [Deployment steps](../DEPLOY_STEPS.md) | [Machine-learning measurements](ai-pipeline.md)
