# AegisAI — development Makefile

SHELL := /bin/bash
PY    := uv run
COMPOSE := docker compose -f deploy/docker-compose/docker-compose.yml

.PHONY: help
help:
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z0-9_-]+:.*?## / {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

## ------ Setup ------
.PHONY: bootstrap
bootstrap: ## Install uv workspace deps and build Node worker
	uv sync --all-packages
	cd services/eval/worker-node && npm install && npm run build

## ------ Infra ------
.PHONY: up down logs
up: ## Start local dev infra (postgres, kafka, redis, minio, temporal)
	$(COMPOSE) up -d
down: ## Stop local dev infra
	$(COMPOSE) down
logs: ## Tail infra logs
	$(COMPOSE) logs -f --tail=200

## ------ Database ------
.PHONY: migrate makemigration
migrate: ## Run Alembic migrations
	$(PY) alembic -c migrations/alembic.ini upgrade head
makemigration: ## Create a new Alembic migration (MSG=...)
	$(PY) alembic -c migrations/alembic.ini revision -m "$(MSG)" --autogenerate

## ------ Run services ------
.PHONY: run-scanner run-attack run-eval run-orch run-normalizer run-risk run-findings run-gw
run-scanner: ## Start Scanner (Garak wrapper) on :8001
	$(PY) --directory services/scanner uvicorn aegisai_scanner.main:app --reload --port 8001
run-attack: ## Start Attack (FuzzyAI wrapper) on :8002
	$(PY) --directory services/attack  uvicorn aegisai_attack.main:app  --reload --port 8002
run-eval: ## Start Eval (Promptfoo wrapper) on :8003
	$(PY) --directory services/eval    uvicorn aegisai_eval.main:app    --reload --port 8003
run-orch: ## Start Orchestrator on :8010 + Temporal worker
	$(PY) --directory services/orchestrator uvicorn aegisai_orchestrator.main:app --reload --port 8010 & \
	$(PY) --directory services/orchestrator python -m aegisai_orchestrator.worker
run-normalizer: ## Start Normalizer worker
	$(PY) --directory services/normalizer python -m aegisai_normalizer.main
run-risk: ## Start Risk Scoring on :8020
	$(PY) --directory services/risk_scoring uvicorn aegisai_risk.main:app --reload --port 8020
run-findings: ## Start Finding Store on :8030
	$(PY) --directory services/finding_store uvicorn aegisai_findings.main:app --reload --port 8030
run-gw: ## Start API Gateway on :8000
	$(PY) --directory services/api_gateway   uvicorn aegisai_gateway.main:app  --reload --port 8000

## ------ Quality ------
.PHONY: lint fmt test typecheck
lint: ## Ruff lint
	uv run ruff check .
fmt: ## Ruff format
	uv run ruff format .
typecheck: ## mypy
	uv run mypy libs services
test: ## Pytest
	uv run pytest

## ------ Seed ------
.PHONY: seed
seed: ## Seed demo tenant + asset + scope token
	$(PY) python -m aegisai_core.cli.seed

## ------ Helm ------
.PHONY: helm-lint
helm-lint: ## Helm lint of the AegisAI chart
	helm lint deploy/helm/aegisai
