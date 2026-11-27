# AutoOps AI — Implementation Plan

Living document. Status is updated at the end of every phase; nothing is marked done until it is tested.

## Environment survey (2026-11-27)

| Item | Found | Notes |
|---|---|---|
| OS | Windows 11 Home (10.0.26200) | PowerShell + Git Bash |
| RAM / CPU | 7.7 GB / 8 logical cores | Docker VM gets ~3.7 GB — **the binding constraint** |
| Python | 3.13.2 (+3.11) | Containers use 3.12 |
| Node | 24.18 | Containers use Node 22 LTS for builds |
| Docker | 29.3.1 (Docker Desktop) | Compose v2 |
| kubectl | 1.34.1 | |
| Kind / Minikube, Helm, Terraform, Ansible, Trivy, Java | **not installed** | Installed in the phase that needs them; Trivy/Checkov/Ansible run as containers to avoid host installs |

### Memory budget → Compose profiles

The full toolchain does not fit in ~3.7 GB at once (Jenkins ≈ 1 GB, SonarQube ≈ 2 GB, Kind ≈ 1.5 GB,
Prometheus+Grafana+Loki ≈ 0.8 GB, core platform ≈ 1 GB). The stack is therefore split:

| Profile | Services | Approx. RAM |
|---|---|---|
| *(default)* core | postgres, redis, backend, worker, frontend | ~0.9 GB |
| `monitoring` | prometheus, alertmanager, grafana, loki, promtail, node-exporter, cadvisor | ~0.8 GB |
| `cicd` | jenkins (+ local registry) | ~1.2 GB |
| `quality` | sonarqube | ~2 GB — run alone, or skip (pipeline reports it as "not configured") |
| Kind cluster | platform + sample app on Kubernetes | ~1.5 GB — demo with core Compose stopped |

## Integration dependencies

| Integration | Local (free) | Optional / paid | Without it |
|---|---|---|---|
| PostgreSQL, Redis | Compose | managed DB in AWS | required |
| GitHub | public repos with a PAT; webhooks need a tunnel (e.g. smee.io) | GitHub App | manual trigger only |
| Jenkins | Compose `cicd` profile | — | Pipelines page shows "Jenkins unavailable" |
| Container registry | `registry:2` in Compose / Kind | ECR | push stage skipped with explicit status |
| Kubernetes | Kind | EKS (Terraform, opt-in) | K8s page shows "not connected" |
| Prometheus / Grafana / Loki / Alertmanager | Compose `monitoring` profile | — | metrics shown as "not connected" |
| SonarQube | Compose `quality` profile | SonarCloud | stage reported as skipped |
| LLM | rule-based engine (always on) | OpenAI API key, or local LLM (Ollama/OpenAI-compatible) | rule-based fallback |
| AWS | — | Terraform modules, **never applied automatically** | local path only |

## Service architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React dashboard]
  end
  UI -->|/api via nginx| API[FastAPI backend]
  API --> PG[(PostgreSQL)]
  API --> R[(Redis)]
  R --> W[Celery worker]
  W --> PG
  API -->|REST| J[Jenkins]
  API -->|REST| GH[GitHub API]
  API -->|PromQL| P[Prometheus]
  API -->|LogQL| L[Loki]
  API -->|restricted SA| K8s[Kubernetes API]
  AM[Alertmanager] -->|webhook| API
  W -->|allowlisted actions| K8s
  W -->|structured prompt| LLM[OpenAI / local LLM / rule engine]
```

## Phase status

| # | Phase | Status |
|---|---|---|
| 1 | Foundation: monorepo, backend, DB models + migrations, auth/RBAC, audit, jobs, dashboard, Compose | **Done** (see below) |
| 2 | Applications & GitHub integration | Next |
| 3 | Jenkins CI/CD | Planned |
| 4 | Kubernetes, Helm, Terraform, Ansible | Planned |
| 5 | Monitoring & logging | Planned |
| 6 | Incidents & AI analysis | Planned |
| 7 | Self-healing engine | Planned |
| 8 | Advanced deployment strategies | Planned |
| 9 | Security & testing hardening | Planned |
| 10 | Finalization, docs, report | Planned |

### Phase 1 — verified results

- Backend: 39 pytest tests pass on SQLite **and** on real PostgreSQL 16 + Redis 7.
- Alembic: initial migration upgrades, downgrades and re-upgrades cleanly; `alembic check` reports no drift.
- Ruff + Bandit: clean.
- Frontend: 18 Vitest/RTL tests pass; ESLint + `tsc` clean.
- Docker Compose: all 5 services healthy; Playwright E2E (6 tests) pass against the running stack.
- Screenshots in `docs/screenshots/` are captured by those E2E tests from the real application.

### Known decisions & deviations

- **Tokens in `sessionStorage`** (not cookies) — simpler CORS story for the demo; mitigated with short-lived access tokens + strict CSP. Documented for the security chapter.
- **Enum columns are VARCHAR** (not native PG enums) so adding states in later phases does not need enum migrations.
- **Playwright 1.65.1** — 1.52 hangs on Node 24 during test collection.
- Email addresses use `example.com`: the validator rejects the `.local` special-use TLD.
