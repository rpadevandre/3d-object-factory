.PHONY: up down seed agents api test lint

up:
	docker compose up -d mongo redis qdrant

down:
	docker compose down

install:
	pip install -e ".[dev]"

seed:
	python scripts/seed.py

orchestrator:
	python -m factory.orchestrator.orchestrator

agents:
	python scripts/run_agents.py

api:
	uvicorn factory.api.main:app --reload --port 8000

demo:
	python scripts/demo_cycle.py

test:
	pytest -q

lint:
	ruff check src tests
