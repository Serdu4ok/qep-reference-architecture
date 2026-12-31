# Run from this directory: `make run`, `make test`, ...
# Recipes cd to the repo root so `demo_backend` imports as a package.

ROOT := ..
PORT ?= 8000

.PHONY: install run run-realistic run-instant test lint format \
        docker-build docker-run

install:
	pip install -r requirements-dev.txt

# ~10 s per full order lifecycle
run:
	cd $(ROOT) && DEMO_PROFILE=fast DEMO_PORT=$(PORT) \
		python -m demo_backend

# ~15 min per full order lifecycle — the "feel the real pain" mode
run-realistic:
	cd $(ROOT) && DEMO_PROFILE=realistic DEMO_PORT=$(PORT) \
		python -m demo_backend

run-instant:
	cd $(ROOT) && DEMO_PROFILE=instant DEMO_PORT=$(PORT) \
		python -m demo_backend

test:
	cd $(ROOT) && pytest demo_backend/tests -v

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

docker-build:
	docker build -t qep-demo-backend .

docker-run:
	docker run --rm -p $(PORT):8000 -e DEMO_PROFILE=fast qep-demo-backend
