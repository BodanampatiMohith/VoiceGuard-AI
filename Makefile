.PHONY: run stop test migrate seed build logs clean help

help:
	@echo "VoiceGuard - Available commands:"
	@echo "  make run      - Start all services"
	@echo "  make stop     - Stop all services"
	@echo "  make test     - Run all tests"
	@echo "  make migrate  - Run database migrations"
	@echo "  make seed     - Seed demo data"
	@echo "  make build    - Build Docker images"
	@echo "  make logs     - Tail service logs"
	@echo "  make clean    - Remove containers and volumes"

run:
	@cp -n .env.example .env 2>/dev/null || true
	docker-compose up --build -d
	@echo "VoiceGuard starting..."
	@echo "Backend:  http://localhost:8000"
	@echo "Frontend: http://localhost:3000"
	@echo "API Docs: http://localhost:8000/docs"

stop:
	docker-compose down

build:
	docker-compose build

migrate:
	docker-compose exec backend alembic upgrade head

seed:
	docker-compose exec backend python -m scripts.seed_data

test:
	docker-compose exec backend pytest tests/ -v --tb=short

logs:
	docker-compose logs -f --tail=100

clean:
	docker-compose down -v --remove-orphans
	docker system prune -f
