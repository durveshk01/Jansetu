# JanSetu release audit · 8 December 2026

The audit covered the Next.js pages and client, FastAPI routers and services, SQLAlchemy models, every Alembic revision, the scikit-learn trainer and artifact, Solidity and its adapter, Playwright, images and Compose, Render and Vercel settings, release scripts, GitHub workflows and operating guides. The November public installation served fictional accounts. The December operational database and hosting projects are separate. [Architecture](architecture.md) · [Production readiness](https://jansetu-civic-api.vercel.app/ready)

| Area | Finding, repair and evidence |
| --- | --- |
| Accounts and roles | Previously issued tokens survived browser logout. Current logout persists revocation. Account version changes end earlier sessions. Production rejects demo seeds. Staff, administrators and citizens use server-side role and case checks. User self-service includes profile updates and authenticated password changes |
| Citizen submission | A lost HTTP response could lead to another case. A UUID retry key and request digest are scoped to each citizen. Filing returns the same receipt on a matching retry. Evidence submission reports its own failure and retains the tracking ID |
| Staff and lifecycle | Database events record context for assignment, reassignment, public updates, information requests, status changes, reviews, feedback, reopening, withdrawal and escalation. Internal notes are private. Staff can inspect overdue cases, assignment counts, outcomes and escalation history |
| SLA | Awaiting information suspends the clock. Resume preserves remaining service time. Configuration accepts department and category targets and Indian local holiday dates. Delayed scans lock due rows and mark each escalation in the transaction that records it |
| Delivery | In-app notices persist with their case changes. Verified, opted-in email recipients enter a retry queue with a provider idempotency key and receipt. The live service has no email sender or SMS channel. Email account recovery was exercised with a fixture provider |
| Evidence | Legacy rows lacked digests. New uploads validate type and size, use private storage and record SHA-256. PostgreSQL stores bytes durably. The inventory command baselines legacy bytes and reports missing objects. Real HTTP downloads before and after redeployment matched byte for byte |
| Location and privacy | Users can select coordinates or enter district, locality and location text. Nearby discovery honors the caller's scope. The public map uses 0.1-degree cells with five distinct citizens. District and locality are user-supplied. Authoritative jurisdiction boundaries are unconfigured |
| Transparency | Timing calculations use known-duration tests on both database engines. PostgreSQL calculates percentiles in SQL. Geographic, category, monthly and department breakdowns apply contributor thresholds. Production verification accounts are excluded |
| AI | Nine balanced synthetic English classes provide just three test reports per class. The model, vocabulary and human routing paths retain provenance. Staff can review the suggested classification. Original text is preserved. Sanitation recall was zero. Field accuracy and urgency calibration remain unknown |
| Optional EVM | The disabled adapter leaves local verification available. A disposable Hardhat network exercised signing, submission, confirmation depth, matching receipt and repeat submission. Production uses local audit hashes |
| Interface and language | Browser workflows cover filing with evidence, staff action, private/public notes, tracking, feedback, reopening, profiles, language persistence and mobile keyboard navigation. Authored content stays in its source language. Some validation, provider and operational text remains English |
| Persistence and migrations | Empty SQLite, PostgreSQL 16 and the isolated Neon database reached revision `4e063ba9c857`. Drift checks passed. Separate migration and runtime roles protect schema ownership. Existing filesystem evidence needs its original private volume |
| Security and dependencies | Production uses shared write limits, private attachment access, revocable JWTs and exact HTTPS origins. Redacted secret scanning and high-severity dependency checks ran in CI. The audited npm trees retained moderate advisories. The restart test now explicitly limits inherited process variables |
| Reliability and performance | Pagination, indexes, projection queries, lazy model loading and database-side aggregates bound common work. On 8 December, five serial requests from the operator workstation had median latencies of 1,955 ms for readiness and 618 ms for public transparency. These measurements include the network path and provider wake-up behavior |
| Delivery infrastructure | The historical demo used Vercel and Neon with synthetic seeds. The release created new Vercel projects, an isolated database and distinct credentials. GitHub CI tests both engines, builds images, exercises browsers and signs an EVM transaction. A protected main-only environment publishes tested revisions |
| Operational ownership | An administrator was provisioned using the address designated by the operator. Municipal staff identities, a jurisdiction owner, field data, external delivery credentials, load targets and regional failover planning require operator participation |

## Verification gates

The following sixteen capabilities have executable checks. The verification record identifies the environment for each.

1. Citizen registration, authentication and revocation.
2. Profile persistence and account management.
3. Filing, retry receipts and ownership.
4. Image and document evidence, integrity and withdrawal.
5. Department queue, assignment and reassignment.
6. Recorded transitions, information exchange and internal-note visibility.
7. Resolution, rating and reopening.
8. Paused clocks, holiday targets and late-job catch-up.
9. Real scheduler invocation, supervisor notification and repeat-run idempotence.
10. Public arithmetic, aggregation thresholds and fixture exclusion.
11. AI evaluation, fallback and staff correction.
12. English, Hindi and Marathi navigation and mobile access.
13. Local hashes and optional signed EVM receipts.
14. SQLite/PostgreSQL migrations and durable evidence across a hosted redeployment.
15. Administrator access, restricted database grants and dependency scans.
16. CI delivery and verification of the application revision on both public origins.

A seventeenth gate passed with a logical restore of the live application schema and byte verification of every active attachment. Five broader acceptance gates require additional evidence. They cover real mailbox delivery and recovery, SMS delivery, independently labelled field evaluation, complete localization and accessibility review, and sustained load against an agreed service target. The resulting acceptance count is 17 of 22. Provider-managed point-in-time recovery and regional failover are separate from the logical restore rehearsal.

[Measured verification](verification.md) · [Model scores and confusion matrix](ai-pipeline.md) · [Operating guide](../DEPLOY_STEPS.md)
