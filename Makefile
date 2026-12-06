.PHONY: up down build test benchmark dev-backend dev-frontend clean

up:
	docker compose up --build

down:
	docker compose down

build:
	docker compose build

test:
	pytest -v

benchmark:
	python benchmarks/benchmark.py

dev-backend:
	uvicorn src.backend.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd src/frontend && npm run dev

clean:
	docker compose down -v
