# AutoOps AI

**AI-powered self-healing DevOps automation platform** — connect a repository, run a secured CI/CD pipeline,
deploy to Kubernetes with rolling / blue-green / canary strategies, observe everything, and let an AI-assisted,
allowlisted recovery engine detect, analyse and fix failures.

> **Status:** foundation + **GitHub integration** complete; Jenkins CI/CD in progress. See [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
> for the roadmap and verified results. Modules not yet built are clearly labelled in the UI — no mock data.

![Overview](docs/screenshots/02-overview.png)

## What works today (Phase 1)

| Area | Implemented |
|---|---|
| Backend | FastAPI, SQLAlchemy 2, PostgreSQL, Alembic migrations for the full data model (17 tables) |
| Auth | JWT access + refresh tokens, bcrypt hashing, login rate-limiting (Redis), timing-safe login |
| RBAC | Administrator / Developer / Viewer with 22 fine-grained permissions; last-admin protection |
| Audit | Every login (success and failure) and state change recorded with actor, IP and request ID |
| Background jobs | Celery + Redis with job status exposed via `/api/v1/jobs/{id}` |
| Observability hooks | Prometheus `/metrics` (requests, latency, errors, tasks…), JSON logs with request IDs and secret redaction |
| Integrations | Live health checks for PostgreSQL, Redis, Jenkins, Prometheus, Loki, Alertmanager, Grafana, Kubernetes, GitHub, AI |
| GitHub | Connect repos (public or token), live branches & commits, HMAC-verified idempotent webhooks that trigger pipelines — see [docs/INSTALLATION.md](docs/INSTALLATION.md#4-github-integration) |
| Applications | Register apps with build presets and environments (namespace, strategy, replicas, approval policy) |
| Frontend | React 19 + TypeScript + Tailwind v4 dark dashboard: login, overview, applications, repositories, audit log, users, integrations |
| Containers | Multi-stage, non-root images with health checks; Compose for prod-like and hot-reload dev |
| Tests | 75 backend (SQLite **and** PostgreSQL + Redis), 24 frontend component tests, 8 Playwright E2E (incl. real GitHub API) |

## Quick start

Prerequisites: Docker Desktop (allocate ≥ 4 GB), Git. For local development also Python 3.12+ and Node 22+.

```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
# edit .env — at minimum set JWT_SECRET_KEY and BOOTSTRAP_ADMIN_PASSWORD
docker compose up -d --build
```

| URL | What |
|---|---|
| http://localhost:8080 | Dashboard (sign in with `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD`) |
| http://localhost:8000/docs | Interactive API documentation (OpenAPI) |
| http://localhost:8000/metrics | Prometheus metrics |

Hot-reload development: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build` → http://localhost:5173

## Running tests

```bash
# Backend (Linux/macOS)                      # Backend (PowerShell)
cd backend                                   cd backend
python -m venv .venv                         py -3.12 -m venv .venv
source .venv/bin/activate                    .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt          pip install -r requirements-dev.txt
pytest                                       pytest

# Same suite against real PostgreSQL + Redis (stack running; create DB autoops_test first):
TEST_DATABASE_URL=postgresql+psycopg://autoops:autoops-dev-password@127.0.0.1:5432/autoops_test \
TEST_REDIS_URL=redis://127.0.0.1:6379/1 pytest

# Frontend
cd frontend && npm ci && npm test && npm run lint && npm run typecheck

# End-to-end (stack must be running)
cd frontend && npx playwright install chromium && npm run e2e
```

Or with Make: `make test`, `make test-backend-pg`, `make e2e`, `make lint`.

> **Windows tip:** use `127.0.0.1`, not `localhost`, in database URLs from the host — `localhost` may resolve to
> IPv6 first and stall the connection.

## Repository layout

```
backend/         FastAPI app (api, core, models, schemas, services, worker), Alembic migrations, tests
frontend/        React + Vite dashboard, Vitest tests, Playwright e2e
sample-app/      Demo microservice with failure simulation        (Phase 4/6)
infrastructure/  docker, kubernetes, helm, terraform, ansible, jenkins, prometheus, grafana, loki, alertmanager
docs/            Implementation plan, architecture, guides, screenshots, capstone report
```

## Security notes

- No secrets in images or Git; all configuration through environment variables (`.env.example`).
- Third-party tokens are encrypted at rest (Fernet); passwords hashed with bcrypt.
- Production/staging refuse to start with the default JWT secret or no encryption key.
- Validation errors never echo submitted values; logs redact bearer tokens, passwords and API keys.

## License

MIT — see [LICENSE](LICENSE).
