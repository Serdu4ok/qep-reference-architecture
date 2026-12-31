ENV ?= dev
TEST_NAME ?=
QEP_SERVICE_PORT ?= 5000

.PHONY: install install-dev service service-local service-staging \
        demo-backend demo-backend-realistic \
        lint format test test-unit test-integration test-api \
        docker-build docker-up docker-down \
        docker-service docker-test

# ── Local ────────────────────────────────────────────────────────────

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

service:
	ENV=$(ENV) python app.py

service-local:
	ENV=dev RELOAD_APP=true python app.py

# The system under test (../demo_backend). Run it in its own terminal.
DEMO_PROFILE ?= fast
demo-backend:
	cd .. && DEMO_PROFILE=$(DEMO_PROFILE) python -m demo_backend

# ~15 minutes per order — the "feel the real pain" mode.
demo-backend-realistic:
	cd .. && DEMO_PROFILE=realistic python -m demo_backend

# Reads .env.stage if present (see README "Environment Setup").
service-staging:
	ENV=stage python app.py

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

# Every test whose name matches TEST_NAME (all tests when empty).
test:
	pytest -k "$(TEST_NAME)" -v

# Offline unit tests — no network, no running QEP Service.
test-unit:
	pytest tests/unit/ -v

# The real 16-step flow against the demo backend, in-process — still
# offline, nothing to start. Skipped when ../demo_backend isn't there.
test-integration:
	pytest tests/integration/ -v

# Live tests — need the demo backend and the QEP Service running
# (`make demo-backend` + `make service-local`, or `make docker-test`).
test-api:
	pytest tests/api/ -v

# ── Docker ───────────────────────────────────────────────────────────

docker-build:
	docker compose build

# Start the demo backend + QEP Service in the background
docker-up:
	ENV=$(ENV) docker compose up -d qep-service

# Stop all containers
docker-down:
	docker compose down

# Start the QEP Service in the foreground (shows logs)
docker-service:
	ENV=$(ENV) docker compose up qep-service

# Run API tests inside Docker (QEP Service starts first via depends_on)
docker-test:
	ENV=$(ENV) TEST_NAME="$(TEST_NAME)" docker compose run --rm test
