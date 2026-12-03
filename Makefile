COMPOSE := docker compose -f deploy/compose/docker-compose.yml

.PHONY: help up down logs ps migrate test test-api test-worker test-web lint fmt seed loadtest

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

up: ## Start the full stack (db, minio, elasticmq, api, relay, 2 workers, web)
	$(COMPOSE) up -d --build

down: ## Stop everything (keeps volumes)
	$(COMPOSE) down

logs: ## Follow logs of all services
	$(COMPOSE) logs -f

ps: ## Show running services
	$(COMPOSE) ps

migrate: ## Apply database migrations
	$(COMPOSE) run --rm migrate

test: test-api test-worker test-web ## Run all tests

test-api:
	cd api && uv run pytest -q

test-worker:
	cd worker && uv run pytest -q

test-web:
	cd web && pnpm test

lint: ## Lint and type-check everything
	cd api && uv run ruff check . && uv run ruff format --check . && uv run mypy app
	cd worker && uv run ruff check . && uv run ruff format --check . && uv run mypy worker
	cd web && pnpm lint && pnpm typecheck

fmt: ## Auto-format Python code
	cd api && uv run ruff check --fix . && uv run ruff format .
	cd worker && uv run ruff check --fix . && uv run ruff format .

seed: ## Create a demo user and sample documents (Phase 3)
	@echo "seed: implemented in Phase 3 (scripts/seed.py)"

loadtest: ## Run k6 scenarios (Phase 9)
	k6 run loadtest/k6/search.js
