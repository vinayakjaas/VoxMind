# ===========================================
# Chordy - Makefile
# Common development commands
# ===========================================

.PHONY: help setup run test lint clean docker-up docker-down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# --- Setup ---
setup: ## Initial project setup
	python -m venv venv
	. venv/bin/activate && pip install -r backend/requirements.txt
	@echo "✅ Virtual environment created and dependencies installed"
	@echo "👉 Run: source venv/bin/activate"

setup-ollama: ## Install Ollama and pull default model
	brew install ollama
	ollama pull mistral:7b-instruct-q4_K_M
	@echo "✅ Ollama installed with Mistral 7B model"

# --- Development ---
run: ## Start the development server
	cd backend && uvicorn main:app --reload --host 0.0.0.0 --port 8000

test: ## Run tests
	cd backend && python -m pytest tests/ -v

lint: ## Run linter
	cd backend && ruff check .

format: ## Format code
	cd backend && ruff format .

# --- Docker ---
docker-up: ## Start Docker services (PostgreSQL)
	docker-compose up -d

docker-down: ## Stop Docker services
	docker-compose down

docker-logs: ## View Docker logs
	docker-compose logs -f

# --- Database ---
db-migrate: ## Create a new migration
	cd backend && alembic revision --autogenerate -m "$(msg)"

db-upgrade: ## Apply migrations
	cd backend && alembic upgrade head

db-downgrade: ## Rollback last migration
	cd backend && alembic downgrade -1

# --- Cleanup ---
clean: ## Remove generated files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache
	rm -rf htmlcov
	@echo "✅ Cleaned up"
