# API guide

FastAPI publishes the full request and response contracts at `/docs` and `/openapi.json`. The browser sends `Authorization: Bearer <token>`. Lists have bounded limits and offsets. Relative paths in the case and staff rows below start at the indicated case prefix. [Production OpenAPI](https://jansetu-civic-api.vercel.app/docs)

| Service | Entry points and behavior |
| --- | --- |
| Health | `GET /health`, `GET /ready`, `GET /api/config`. Readiness requires the expected schema |
| Account | `POST /api/auth/register`, `/login`, `/logout` under the auth prefix. Authenticated `POST /api/auth/change-password` takes current and new passwords and returns a replacement session. `GET /api/auth/me`. `GET/PATCH /api/citizens/profile` |
| Email actions | `POST /api/auth/request-verification`, `/api/auth/request-reset`, `/api/auth/confirm-action`. Recovery depends on a configured sender |
| Filing | `POST /api/complaints` accepts a per-citizen UUID `submission_key`. Identical retries return the existing case. Reusing a key with different content returns 409 |
| Tracking | `GET /api/complaints` and `GET /api/complaints/{id}`. Detail accepts tracking IDs or internal IDs. History supports `timeline_offset` and `timeline_limit` |
| Case actions | Under `/api/complaints/{id}`, `POST /update-status`, `/updates`, `/feedback`, `/reopen`. Information requests pause the SLA and a citizen reply resumes review |
| Private evidence | `GET/POST /api/complaints/{id}/attachments`; `GET/DELETE /api/complaints/{id}/attachments/{attachment_id}`. Upload uses multipart field `file` |
| Staff operations | Under `/api/admin/complaints/{id}`, `POST /assign`, `/classification`, `/merge`, `/escalate`, `GET/POST /comments`. Department and officer choices come from `/api/departments` and `/api/admin/officers` |
| Reporting | `/api/citizens/dashboard`, `/api/admin/dashboard`, `/api/admin/analytics`, `/api/admin/officer-performance`, `/api/admin/escalations`, `/api/reports/complaints`, `/api/reports/export`. Public aggregates at `/api/transparency` |
| GIS and AI | `/api/gis/complaints`, `/api/gis/nearby`, `/api/gis/heatmap`. Under `/api/ai`, classify, duplicate discovery, image features, FAQ assistance and translation capability are described in OpenAPI |
| Notifications | `GET /api/notifications` and `PATCH /api/notifications/{id}/read`. Email state distinguishes queueing, acceptance, failure and uncertain outcomes |
| Audit | `/api/audit/{id}/verify`, `/api/blockchain/records/{id}`, `/api/blockchain/anchor/{record_id}` and `/api/blockchain/verify/{record_id}` |
| Scheduler | `POST /api/admin/escalations` with the scheduler bearer secret. Scans due cases and retries the email outbox |

Transitions depend on the current database state. Assignment uses its own command. Resolution, rejection and requests for information require a note. A resolved or closed case accepts feedback and an owner-initiated reopening. Terminal and paused cases do not accrue new overdue escalations. Each public transition has a previous and current state, timestamp, actor in the audit record and a citizen-visible history entry.

[Architecture](architecture.md) · [Security](security.md)
