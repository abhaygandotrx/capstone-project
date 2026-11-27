# AutoOps AI — developer shortcuts (Linux/macOS/WSL/Git Bash). PowerShell equivalents are in README.md.
.DEFAULT_GOAL := help
COMPOSE := docker compose
PY := backend/.venv/bin/python
ifeq ($(OS),Windows_NT)
  PY := backend/.venv/Scripts/python
endif

.PHONY: help up dev down logs ps backend-venv test test-backend test-backend-pg test-frontend e2e lint migrate migration clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

up: ## Build and start the core stack (http://localhost:8080)
	$(COMPOSE) up -d --build

dev: ## Start with hot reload (frontend http://localhost:5173)
	$(COMPOSE) -f docker-compose.yml -f docker-compose.dev.yml up --build

down: ## Stop the stack (keeps volumes)
	$(COMPOSE) down

logs: ## Tail backend + worker logs
	$(COMPOSE) logs -f backend worker

ps: ## Show service status
	$(COMPOSE) ps

backend-venv: ## Create the backend virtualenv
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

test: test-backend test-frontend ## Run all unit tests

test-backend: ## Backend tests on SQLite (no services needed)
	cd backend && ../$(PY) -m pytest

test-backend-pg: ## Backend tests against the compose PostgreSQL + Redis
	docker compose exec -T postgres sh -c 'psql -U $$POSTGRES_USER -d $$POSTGRES_DB -tc "SELECT 1 FROM pg_database WHERE datname=\x27autoops_test\x27" | grep -q 1 || createdb -U $$POSTGRES_USER autoops_test'
	cd backend && TEST_DATABASE_URL=postgresql+psycopg://autoops:autoops-dev-password@127.0.0.1:5432/autoops_test \
		TEST_REDIS_URL=redis://127.0.0.1:6379/1 ../$(PY) -m pytest

test-frontend: ## Frontend unit/component tests
	cd frontend && npm test

e2e: ## Playwright end-to-end tests against the running stack
	cd frontend && npx playwright test

lint: ## Lint + security-lint everything
	cd backend && ../$(PY) -m ruff check . && ../$(PY) -m bandit -q -c pyproject.toml -r app
	cd frontend && npm run lint && npm run typecheck

migrate: ## Apply database migrations inside the stack
	$(COMPOSE) run --rm migrate

migration: ## Autogenerate a migration: make migration m="describe change"
	cd backend && DATABASE_URL=postgresql+psycopg://autoops:autoops-dev-password@127.0.0.1:5432/autoops \
		../$(PY) -m alembic revision --autogenerate -m "$(m)"

clean: ## Stop the stack AND delete its data volumes
	$(COMPOSE) down -v
