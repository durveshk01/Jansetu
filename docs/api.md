# API guide

Use `/docs` or `/openapi.json` on the running FastAPI process for paths and request schemas. Authorization uses `Authorization: Bearer <token>`. Private resource listings use bounded limits and offsets. The local smoke script verifies health, authentication, complaint creation and list visibility. [Smoke script](../scripts/smoke.sh)

| Service | Entry points |
| --- | --- |
| Health and readiness | `GET /health`, `GET /ready`, `GET /api/config` |
| Accounts | `/api/auth/register`, `/api/auth/login`, `/api/auth/me`, `/api/auth/logout`, `/api/citizens/profile` |
| Complaints | `/api/complaints`, `/{id}`, `/{id}/update-status`, `/{id}/feedback`, `/{id}/reopen`, `/{id}/attachments` and `/{id}/attachments/{attachment_id}` |
| Staff | `/api/admin/complaints/{id}/assign`, `/merge`, `/comments`, `/api/admin/officers`, `/api/departments` |
| Dashboard and reports | `/api/citizens/dashboard`, `/api/admin/dashboard`, `/api/admin/analytics`, `/api/transparency`, `/api/reports/complaints`, `/api/reports/export` |
| Other services | `/api/notifications`, `/api/notifications/{id}/read`, `/api/gis/complaints`, `/api/gis/heatmap`, `/api/schemes`, `/api/ai/assistant` |
| Audit | `/api/audit/{id}/verify`, `/api/blockchain/records/{id}`, `/api/blockchain/anchor/{record_id}`, `/api/blockchain/verify/{record_id}` |
| Scheduled work | `POST /api/admin/escalations` with the scheduler's bearer credential |

Citizen access is restricted to owned complaints. Department staff require an assigned department. Managers can assign officers in their department. An officer can claim a case for themselves. Invalid state changes return 409. Feedback is available after resolution or closure. Internal comments are staff-only.
