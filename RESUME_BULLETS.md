# JanSetu résumé bullets

- Built a civic complaint workflow in FastAPI and Next.js and exercised it in two independent browser sessions. The citizen files a report, the officer assigns and resolves it, and the citizen verifies the timeline, rates the resolution and reopens the case. Verified with `playwright test --config qa/playwright.config.cjs`, citizen workflow test.
- Implemented owner and department access checks, persistent feedback, private evidence downloads, duplicate handling, audit-chain verification and idempotent SLA escalation. The SQLite backend suite passed **24 tests**. Verified with `python -m pytest -q -p no:cacheprovider --disable-warnings` from `backend`.
- Trained a nine-category TF-IDF/logistic regression baseline on **81 synthetic reports** and evaluated it on **27 held-out reports**, measuring **0.407 accuracy**. Published per-class precision, recall and a confusion matrix. Verified with `python ml/training/train_classifier.py`.
- Added a typed frontend API client and verified token headers, validation errors, multipart handling, empty responses and network failures with **four passing unit tests**. Verified with `npm --prefix frontend test`.
- Profiled a running Windows API process through real classifier and image requests, measuring **99.6 MiB RSS before inference**, **233.4 MiB after text inference** and **237.4 MiB after image analysis**. Verified with `python scripts/measure_rss.py 6244 http://127.0.0.1:18061`. These are measurements of one local process.

[Verification results](docs/verification.md) · [Held-out metrics](docs/ai-pipeline.md)
