# Phase 6 Implementation Plan — Production Readiness and Public Deployment Preparation

**Status:** planning only; no infrastructure has been provisioned, purchased or deployed  
**Base branch:** `phase/5-career-guidance-ai-ml` at `05e8976`  
**Planning branch:** `phase/6-production-readiness-planning`  
**Target region for design only:** AWS Mumbai (`ap-south-1`)  
**Public launch:** not authorised and not performed

## 1. Purpose and constraints

Phase 6 turns the verified local/staging system into a repeatable, reviewable deployment plan. It does **not** make the project production-ready by itself, and it does **not** authorize a cutover.

The following constraints remain in force:

- Use synthetic or explicitly consented data only. No real student data is introduced during preparation.
- No production database, production account, domain, certificate, server, container registry or paid service is created or purchased.
- No paid external LLM API is introduced. Guidance remains the existing local rule/hybrid system.
- No Linux verification claim is made until an actual Linux runner succeeds.
- All final claims must be classified and traceable to evidence.

## 2. Readiness gates

Every gate must be explicitly approved before the next one starts.

| Gate | Outcome required | Current status |
| --- | --- | --- |
| G0 — Plan approval | This plan and cost assumptions reviewed | Complete as a document; approval pending |
| G1 — Code/security hardening | Findings either fixed or formally accepted with owners | Pending |
| G2 — Linux runtime proof | Actual Linux runner passes backend, frontend and staging checks | Pending external dependency |
| G3 — Migration/restore rehearsal | Backup restore and rollback rehearsed on a disposable PostgreSQL instance | Pending |
| G4 — Operational readiness | Monitoring, alerts, secrets, backups and runbooks reviewed | Pending |
| G5 — Privacy/legal review | DPDP readiness and privacy notice reviewed by a qualified professional | Pending external dependency |
| G6 — Deployment approval | Named approver authorises production infrastructure and cutover | Pending; not requested |
| G7 — Public launch approval | Separate named approval after production verification | Pending; not requested |

## 3. Proposed AWS Mumbai architecture

This is a design proposal only. Sizes, counts and prices are not fixed because no live pricing was consulted and no infrastructure was provisioned.

```text
Users
  |
  v
Route 53 / DNS (optional, approval required)
  |
  v
Amazon CloudFront + private S3 origin  --- SPA static assets
  |
  | HTTPS
  v
Application Load Balancer
  |
  v
Private application subnet
  |-- Flask/Gunicorn service (stateless, multiple tasks/instances)
  |-- Celery/RQ workers for asynchronous guidance jobs
  |
  +--> RDS for PostgreSQL (private subnet, Multi-AZ option)
  +--> ElastiCache Redis (private subnet; sessions/cache/rate limits)
  +--> S3 bucket for future uploads/exports (KMS, private, lifecycle policy)
  +--> Secrets Manager / Parameter Store for secrets
  +--> CloudWatch Logs, Metrics, Alarms and dashboards
```

### Components and rationale

| Component | Proposed use | Notes |
| --- | --- | --- |
| CloudFront + S3 | Serve the built React SPA | Static build from `frontend/dist`; no server-side rendering is planned. |
| Application Load Balancer | TLS termination and routing | WAF can be attached only after security review and approval. |
| Flask/Gunicorn | API service | Requires a Linux runtime proof before deployment. Configuration must be environment-driven. |
| Workers | Long-running guidance/report jobs | Introduce only if measured API latency warrants it; do not add complexity without evidence. |
| RDS PostgreSQL | System of record | Managed backups, encryption, private subnets and RLS/FORCE RLS policy verification. |
| Redis | Session/cache/rate-limit backing store | Required only if multi-instance rate limiting or session sharing is adopted. |
| S3 + KMS | Future file storage | Current marksheet feature is consent/note only; no upload storage is deployed now. |
| Secrets Manager | Secrets delivery | No secret is committed or logged. Rotation procedure required. |
| CloudWatch | Logs, metrics, alarms | Minimum alarms: 5xx rate, latency, DB connections, disk/memory, failed logins, migration status. |
| WAF/rate limiting | Edge and application protection | Rule set and thresholds require review; do not copy generic values without measurement. |

### Network posture

- Public subnets contain only the load balancer and NAT as required.
- Application and database components stay in private subnets.
- Security groups allow only required ports between specific layers.
- Database and cache are not publicly reachable.
- Administrative access uses audited bastion/SSM-style access, not public database endpoints.

## 4. Deployment pipeline plan

No remote is configured locally; the pipeline below is a proposal, not an implemented CI workflow.

1. Trigger on an approved tag or protected branch after manual review.
2. Run a Linux job with the exact Python and Node versions pinned in a reviewed lockfile/toolchain.
3. Backend: install dependencies, `python -m compileall -q app scripts`, full `pytest`, migration head check.
4. Frontend: `npm test`, `npm run build`, artifact hash recorded.
5. Security: dependency audit, secret scan, static checks and review of high-risk changes.
6. Build a versioned artifact with git commit SHA, build time and migration revision recorded.
7. Deploy to a disposable pre-production environment first; run staging workflow and RLS/security harnesses.
8. Require named manual approval before production deployment.
9. Publish only after separate production verification and public launch approval.

No step above has been executed against production.

## 5. Migration and rollback plan

- Treat Alembic revisions as release artifacts. Record the current and target revision in every deployment.
- Take a verified backup immediately before migration. Rehearse restore on a disposable instance, not production.
- Apply migrations in a maintenance window with application instances either drained or compatible with both schema states.
- Keep the additive/reversible property: Phase 5 downgrade is `a6b7c8d9e0f1 → f5b2c3d4e5f6`, with reviewed static SQL already generated.
- Verify post-migration: head revision, table/column existence, RLS/FORCE RLS status, privileged role grants, and a synthetic end-to-end flow.
- Rollback decision is explicit: restore backup plus application revert if a migration cannot be safely reversed under live write load.
- Never modify the original SQLite database or a production resource from a local verification script.

## 6. Security hardening checklist

The security review must produce a written finding for every item below: fixed, accepted with owner, or not applicable with reason.

- Authentication: password policy, hashing parameters, account lockout, email verification and reset expiry.
- Sessions: cookie flags, lifetime, rotation on login/logout, invalidation on consent withdrawal and transfer/exit.
- CSRF: token issuance/refresh and coverage of all mutating requests.
- Rate limiting: login, registration, OTP, reset, invitation acceptance and expensive recommendation endpoints.
- Tenant isolation: active institution from signed session only; client headers/body IDs never trusted.
- Database: RLS/FORCE RLS, non-superuser application role, GUC reset between requests, least-privilege grants.
- Authorization: RBAC/ABAC, assignment checks, consent gates, ownership checks and admin action logs.
- Input handling: JSON validation, length limits, SQL parameterisation, output escaping in React, URL scheme checks.
- Uploads: current system stores no marksheet file; any future upload needs type/size validation, private storage and malware scanning.
- Secrets: no committed secrets, environment-specific values, rotation and access logging.
- Logging: no passwords, tokens, OTPs or personal data in logs; retain activity logs per approved policy.
- Dependencies: reviewed versions, audit results, and an owner for remediation.

## 7. Reliability and performance plan

- Add or verify separate liveness (`/healthz`) and readiness (`/readyz`) endpoints before deployment. Readiness should check database connectivity and required configuration without exposing secrets.
- Document connection pool sizing, statement timeout, migration timeout and graceful shutdown.
- Run synthetic load tests only in an approved environment. Record payload mix, concurrency, duration, p50/p95/p99 latency and error rate.
- Do not claim concurrent-user capacity from local single-process tests.
- Record frontend build size and observed local behaviour; do not claim field performance.
- Define alert thresholds after measuring a staging baseline; avoid invented SLOs.

## 8. Privacy and legal readiness plan

- Prepare a privacy notice covering collection purposes, legal basis, retention, sharing with schools, student rights and contact route.
- Prepare a DPDP readiness checklist covering notice, consent, guardian consent, purpose limitation, data minimisation, security safeguards, breach reporting and data principal rights.
- Map existing access/correction/withdrawal/deletion/consent APIs to the notice and retention rules.
- Document school consent withdrawal, assignment deactivation, session invalidation and preservation of student-owned data.
- State explicitly that qualified legal review is required before public launch.
- Do not launch a public privacy notice as legal advice.

## 9. Cost model template (no live prices)

No amount is asserted because no live pricing was consulted. The estimate must be completed after approved instance sizing and current AWS India pricing are checked.

```text
Monthly total =
  (compute_hours * compute_hourly_rate)
+ (rds_instance_hours * rds_hourly_rate) + (backup_gb * backup_gb_rate)
+ (redis_hours * redis_hourly_rate)
+ (alb_hours * alb_hourly_rate) + (processed_gb * data_rate)
+ (cloudfront_gb * cdn_rate) + (s3_storage_gb * storage_rate)
+ (log_ingest_gb * logs_rate) + (waf_rules * waf_rate)
+ (nat_hours * nat_rate) + (domain_and_certificate_costs)
+ (taxes_and_support)
```

Required assumptions before any number is produced:

- Expected concurrent users and peak requests per second.
- Environment count: development/staging/production or fewer.
- Instance family, count and scaling bounds.
- RDS engine version, Multi-AZ choice, storage and backup retention.
- Redis need confirmed by measured multi-instance requirement.
- Log retention period and ingest volume.
- WAF rule set and whether AWS Shield Advanced is required.
- Tax treatment and billing account ownership.

## 10. Definition of done for planning

- This plan is committed locally on the Phase 6 planning branch.
- A final report classifies every checklist item with one of the required statuses.
- The report states the readiness level as development/staging only.
- Linux status, all commits/branches, all test results and remaining issues are included.
- No production-ready or launch-ready claim is made without explicit verification and approval.
