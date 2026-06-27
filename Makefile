# Convenience wrapper around docker compose. `make help` lists everything.
.DEFAULT_GOAL := help

SERVICES := auth catalog cart order payment gateway

.PHONY: help init build up down restart logs ps health test lint fmt clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

init: ## Create .env files from the .env.example templates
	@./scripts/copy-env.sh

build: ## Build all service images
	docker compose build

up: ## Start the whole stack (build if needed)
	docker compose up --build -d
	@echo "Stack starting. Gateway will be on http://localhost:8000/health/"

down: ## Stop the stack (keeps volumes/data)
	docker compose down

restart: ## Restart the stack
	docker compose restart

logs: ## Tail logs from all services (use S=auth to scope)
	docker compose logs -f $(S)

ps: ## Show container status
	docker compose ps

health: ## Curl the gateway health endpoint
	@curl -fsS http://localhost:8000/health/ && echo

seed: ## Seed demo catalog data
	docker compose exec -T catalog python manage.py seed_catalog

demo: ## Run the full end-to-end demo (happy path + payment decline)
	@bash scripts/demo.sh

test: ## Run the test suite in every service
	@for s in $(SERVICES); do \
		echo "=== $$s ==="; \
		docker compose exec -T $$s pytest -q || exit 1; \
	done

lint: ## Lint the codebase with ruff
	docker run --rm -v "$$PWD:/src" -w /src python:3.12-slim sh -c "pip install -q ruff==0.4.9 && ruff check ."

fmt: ## Format the codebase with ruff
	docker run --rm -v "$$PWD:/src" -w /src python:3.12-slim sh -c "pip install -q ruff==0.4.9 && ruff format ."

kong-up: ## Start the stack with the Kong gateway variant (Kong on :8080)
	docker compose -f docker-compose.yml -f docker-compose.kong.yml up -d
	@echo "Kong gateway on http://localhost:8080  (Django gateway still on :8000)"

kong-down: ## Stop the Kong-variant stack
	docker compose -f docker-compose.yml -f docker-compose.kong.yml down

clean: ## Stop the stack and DELETE all data volumes
	docker compose down -v
