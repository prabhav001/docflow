COMPOSE := docker compose -f deploy/compose/docker-compose.yml

.PHONY: help up down logs ps migrate gen-api observe test test-api test-worker test-web e2e lint fmt seed smoke eval loadtest

# Run a script from scripts/ inside the Compose network, using the worker image.
SCRIPT := $(COMPOSE) run --rm --no-deps -T -v "$(CURDIR)/scripts:/scripts:ro" \
	-e API_URL=http://api:8000 -e S3_UPLOAD_URL_OVERRIDE=http://s3:9000 worker python

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

up: ## Start the full stack (db, object store, elasticmq, api, relay, 2 workers, web)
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

gen-api: ## Regenerate the web client types from the API schema
	cd api && uv run python -m app.openapi > ../web/openapi.json
	cd web && pnpm dlx openapi-typescript@7 openapi.json -o src/api/schema.d.ts

observe: ## Start Prometheus and Grafana next to the stack
	$(COMPOSE) --profile observability up -d prometheus grafana

e2e: ## Browser test against the running stack
	cd web && pnpm e2e

seed: ## Create a demo user and 50 sample documents
	$(SCRIPT) /scripts/seed.py

smoke: ## End-to-end check of the running stack
	$(SCRIPT) /scripts/smoke.py

eval: ## recall@k and MRR for keyword, semantic and hybrid search
	$(SCRIPT) /scripts/evaluate_search.py

loadtest: ## Run the k6 search scenario
	k6 run loadtest/k6/search.js
