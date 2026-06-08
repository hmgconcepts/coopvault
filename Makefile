# CoopVault — Makefile
# Author: Adewale Samson Adeagbo — github.com/cssadewale
# Usage: make <command>

.PHONY: help install migrate seed start stop logs clean test lint build

help:
	@echo ""
	@echo "  CoopVault — Development Commands"
	@echo "  ================================="
	@echo "  make install    Install all dependencies"
	@echo "  make migrate    Run database migrations"
	@echo "  make seed       Seed the database with sample data"
	@echo "  make start      Start full stack with Docker"
	@echo "  make stop       Stop all Docker services"
	@echo "  make logs       Stream API logs"
	@echo "  make clean      Remove containers and volumes"
	@echo "  make lint       Run backend linter"
	@echo "  make build      Build frontend for production"
	@echo "  make secret     Generate a new SECRET_KEY"
	@echo ""

install:
	@echo "Installing backend dependencies..."
	cd backend && pip install -r requirements.txt
	@echo "Installing frontend dependencies..."
	cd frontend && npm install
	@echo "Installing mobile dependencies..."
	cd mobile && npm install
	@echo "Done."

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python seed.py

start:
	docker compose up -d
	@echo ""
	@echo "CoopVault is running:"
	@echo "  API:      http://localhost:8000/docs"
	@echo "  Frontend: http://localhost:5173"
	@echo "  Flower:   http://localhost:5555"
	@echo ""

stop:
	docker compose down

logs:
	docker compose logs -f api

clean:
	docker compose down -v --remove-orphans
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true

lint:
	cd backend && flake8 app/ --max-line-length=120 --exclude=__pycache__

build:
	cd frontend && npm run build

secret:
	@python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))"
