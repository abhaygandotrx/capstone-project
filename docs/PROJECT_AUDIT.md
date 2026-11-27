# AutoOps AI — Repository Audit

**Audit date:** 2026-11-27 · **Commit audited:** `fb17cd4` (main, in sync with `origin/main`)
**Method:** code inspection of every module + executing every available check. Nothing below is marked
verified unless a test or a live request demonstrated it.

## 1. Verification run (evidence)

| Check | Command | Result |
|---|---|---|
| Backend unit/API tests (SQLite) | `pytest` | 39 passed |
| Backend tests on real PostgreSQL 16 + Redis 7 | `TEST_DATABASE_URL=… TEST_REDIS_URL=… pytest` | 39 passed, 93 % line coverage |
| Migrations | `alembic upgrade head → downgrade base → upgrade head`, `alembic check` | clean, no model drift |
| Backend lint / SAST | `ruff check`, `ruff format --check`, `bandit -r app` | clean |
| Frontend tests | `vitest run` | 18 passed |
| Frontend lint / types / build | `eslint .`, `tsc -b`, `vite build` | clean |
| Compose stack | `docker compose up -d --build` | postgres, redis, backend, worker, frontend all *healthy* |
| End-to-end | `playwright test` against :8080 | 6 passed |
| Live API surface | `GET /openapi.json` | 21 operations (listed in §4) |

## 2. Project structure & conventions

- Monorepo: `backend/` (FastAPI), `frontend/` (React/Vite), `infrastructure/`, `sample-app/`, `docs/`, `.github/`.
- Git: 2 commits on `main`, LF line endings enforced via `.gitattributes`, conventional imperative messages.
- Backend layering: `api/v1` (routers) → `services` (business logic) → `models` (SQLAlchemy) with `schemas`
  (Pydantic) at the boundary; cross-cutting code in `core/`. Background work in `worker/`.
- Config only via environment variables (`app/core/config.py`, `.env.example`); production refuses insecure defaults.
- Frontend: `services/` (axios client + endpoint modules), `contexts/` (auth), `hooks/useApi`, `components/ui`
  design system (dark tokens in `index.css`), pages per route.

## 3. Feature classification

Legend: ✅ implemented & verified · 🟡 implemented, needs improvement · 🟠 partial · ❌ not implemented ·
🔒 blocked by external credentials/infrastructure

| Area | Status | Evidence / notes |
|---|---|---|
| Auth: login, JWT access + refresh, bcrypt, timing-safe login | ✅ | `test_auth.py` (16 tests) |
| Login rate limiting (Redis, in-process fallback) | ✅ | `test_login_rate_limited` (also on Redis) |
| RBAC (3 roles, 22 permissions), last-admin protection | ✅ | `test_users_rbac.py` |
| Refresh-token rotation / revocation, logout invalidation | ❌ | Refresh tokens are stateless; logout only clears the browser. → Phase 13 |
| Token storage in `sessionStorage` | 🟡 | XSS-exposed by design; mitigated by strict CSP. HttpOnly-cookie migration evaluated in Phase 13 |
| User management API + UI | ✅ | API tests + `users.test.tsx` + e2e |
| Audit log (actor, IP, request ID, outcome) | ✅ | API tests + e2e |
| Notifications (in-app) | 🟡 | Produced on webhook-triggered pipelines (Milestone A); deployment/incident/recovery producers pending |
| Background jobs (Celery + Redis + `background_jobs` table) | 🟡 | Verified with real worker (e2e). No retry policy / idempotency keys yet → Phase 15 |
| Data model (17 tables) + Alembic | ✅ | migration round-trip + `alembic check` |
| Prometheus `/metrics` (HTTP count/latency/errors, task, deploy, pipeline, incident, recovery counters) | 🟡 | HTTP metrics verified; domain counters are defined but not yet incremented by real flows |
| JSON logging + request IDs + secret redaction | ✅ | `test_log_redaction`, `test_request_id_is_propagated` |
| Integration status checks | 🟡 | Real HTTP checks. **Bug found:** `/health` and `/ready` ran the full external sweep (`/ready` uncached) → **fixed in this audit** (probes now check only PostgreSQL/Redis; sweep runs in parallel; regression test added) |
| Overview dashboard | 🟡 | Real DB aggregates; infra metrics honestly "not connected" until Prometheus/K8s exist |
| Docker images (multi-stage, non-root, healthchecks) | ✅ | built and healthy in Compose |
| Compose (prod-like + dev override) | 🟡 | Core works; **no monitoring/cicd/security profiles yet** |
| GitHub Actions CI | 🟠 | Workflow present; never executed on GitHub until this push — verify on first run |
| Applications / repositories / environments | ✅ | Milestone A — API + UI, `test_github.py`, `repositories.test.tsx`, e2e `phase2-github.spec.ts` |
| GitHub integration (metadata, branches, commits, webhooks) | ✅ | Milestone A — verified live against the real GitHub API (public repos); signed webhook path verified locally. 🔒 private repos / auto-registration need a token |
| Jenkins CI/CD + Jenkinsfile | ❌ | 🔒 Jenkins runs locally (Compose `cicd` profile) — no external credentials needed |
| Container registry / image lifecycle | ❌ | local `registry:2` planned |
| Kubernetes integration, Helm, manifests | ❌ | needs Kind (not installed) |
| Terraform / Ansible | ❌ | AWS apply 🔒 (credentials + cost approval); validate/plan works offline |
| Prometheus / Grafana / Alertmanager / Loki | ❌ | |
| Incidents, AI analysis, self-healing | ❌ | Recovery-action **allowlist is seeded** (5 actions, high-impact require approval) — engine not built |
| Advanced deployments (Argo Rollouts) | ❌ | |
| Security scanning (Trivy, Checkov, SonarQube) & Security Center | ❌ | Bandit runs in CI only |
| OpenTelemetry tracing / SLOs | ❌ | |
| Sample application + failure simulator | ❌ | |

Empty placeholder packages (`app/ai`, `app/incidents`, `app/recovery`, `app/integrations`) and empty
`infrastructure/*`, `sample-app/` directories contain **no implementation** and are counted as ❌ above.

## 4. Feature traceability matrix

| Requirement | Frontend | Backend endpoint(s) | Model(s) | Infra | Tests | Status |
|---|---|---|---|---|---|---|
| Authentication | `LoginPage`, `AuthContext`, axios refresh interceptor | `POST /auth/login`, `/auth/refresh`, `GET/PATCH /auth/me`, `POST /auth/change-password` | `User`, `Role` | — | `test_auth.py`, `auth.test.tsx`, e2e | ✅ |
| Authorization (RBAC) | nav filtering, `RequirePermission` | `require(Permission.X)` on every route | `Role.permissions` | — | `test_users_rbac.py`, `dashboard.test.tsx` | ✅ |
| User management | `SettingsPage › Users` | `GET/POST /users`, `PATCH/DELETE /users/{id}` | `User` | — | backend + `users.test.tsx` | ✅ |
| Audit trail | `AuditLogPage`, overview activity | `GET /audit-logs` | `AuditLog` | — | backend + e2e | ✅ |
| Overview dashboard | `OverviewPage`, `StackedDailyChart` | `GET /dashboard/overview` | apps, deployments, pipelines, incidents | — | `test_overview_*`, `dashboard.test.tsx` | 🟡 |
| Integration health | `SettingsPage › Integrations` | `GET /integrations`, `POST /integrations/check` | `BackgroundJob` | — | backend + e2e | 🟡 |
| Background jobs | job badge in Integrations | `GET /jobs`, `GET /jobs/{id}` | `BackgroundJob` | worker container | `test_background_job_*`, e2e (real worker) | 🟡 |
| Notifications | bell menu | `GET /notifications`, `…/unread-count`, `POST …/read`, `…/read-all` | `Notification` | — | `test_notifications_*` | 🟠 |
| Observability hooks | — | `/metrics`, `/health`, `/ready` | — | — | `test_metrics_*`, `test_health_*`, probe regression | 🟡 |
| Application registration | `ApplicationsPage`, `ApplicationDetailPage` | `GET/POST /applications`, `GET/PATCH/DELETE /applications/{id}`, `POST /applications/{id}/environments`, `PATCH/DELETE /environments/{id}` | `Application`, `Environment` | — | `test_github.py` (app/env tests), `repositories.test.tsx`, e2e | ✅ |
| Repository / GitHub | `RepositoriesPage`, `RepositoryDetailPage` | `GET/POST /repositories`, `…/{id}/sync`, `…/token`, `…/branches`, `…/commits`, `…/deliveries`, `…/webhook/register`, `…/webhook/rotate-secret`, `POST /webhooks/github` | `Repository`, `WebhookDelivery`, `PipelineExecution.dedupe_key` | smee relay (Compose profile `webhooks`) | `test_github.py` (34), `repositories.test.tsx`, e2e | ✅ |
| Pipelines / builds | — | — | `PipelineExecution`, `BuildRecord` | — | — | ❌ |
| Deployments | — | — | `DeploymentRecord` | — | — | ❌ |
| Incidents / AI / recovery | — | — | `Incident`, `IncidentAnalysis`, `RecoveryAction` (seeded), `RecoveryExecution` | — | `test_bootstrap_seeds_*` | ❌ |
| Security scans | — | — | `SecurityScanResult` | — | — | ❌ |

## 5. Issues found

| Priority | Issue | Action |
|---|---|---|
| **High** | Liveness/readiness probes executed every external integration check (`/ready` uncached) | **Fixed** in this milestone + regression test |
| High | Refresh tokens cannot be revoked; no rotation | Phase 13 (security hardening) |
| Medium | Domain Prometheus counters never incremented | Wire as each flow is built (pipelines, deployments, incidents, recoveries) |
| Medium | Nothing emits notifications | Notification service added with deployment/incident/recovery flows |
| Medium | No Celery retry/idempotency policy | Phase 15 |
| Low | In-process rate-limit fallback is per-process (multiple workers → limit × workers when Redis is down) | Documented; acceptable degraded mode |
| **High** (found in Milestone A) | nginx resolved `backend` once at start → **502 after any backend restart** | **Fixed**: per-request DNS resolution (`resolver` + variable upstream), configurable for Kubernetes; verified by force-recreating the backend |
| Medium (found in Milestone A) | Login limiter counted *successful* logins → legitimate users/teams behind one IP locked out | **Fixed**: only failed attempts count; test added |
| Low (found in Milestone A) | Background job reported `succeeded` when its pipeline could not start | **Fixed**: job marked failed with the reason |
| Low | Tokens in `sessionStorage` | Evaluate HttpOnly cookies in Phase 13 |

## 6. Blocked / credential-dependent items

| Item | Needs | Local alternative |
|---|---|---|
| Private GitHub repos, automatic webhook registration | GitHub token (fine-grained: Contents read, Metadata read, Webhooks read/write) | Public repos via unauthenticated API (60 req/h); manual webhook setup with shown URL + secret |
| GitHub → local webhook delivery | Public URL | smee.io relay (`scripts/`), or GitHub "Redeliver" + local replay; signature verification identical |
| OpenAI analysis | `OPENAI_API_KEY` | Rule-based engine (always available), or local OpenAI-compatible LLM |
| AWS provisioning | AWS credentials + explicit approval | `terraform validate` / `plan` offline; Kind for Kubernetes |
| SonarQube | ~2 GB RAM | Optional profile; stage reports "skipped" when absent |

## 7. Implementation order (from this audit)

1. **P1** GitHub integration → Jenkins CI/CD → image lifecycle (registry, Trivy)
2. **P2** Kind + Helm + Kubernetes API → Prometheus/Grafana/Alertmanager → Loki
3. **P3** Incidents → AI analysis (rule-based + LLM) → self-healing engine
4. **P4** Terraform/Ansible → Argo Rollouts (blue-green, canary) → security hardening → tracing
5. **P5** Remaining UI, full E2E demo, documentation, capstone report, final verification

This document is updated at every milestone.
