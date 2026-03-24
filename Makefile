SHELL := /bin/bash

.PHONY: bootstrap up up-api up-all down health run mcp-run setup-mcp wxocr-setup wxocr-test bg-up bg-down bg-status

bootstrap:
	uv sync

up:
	docker compose up -d qdrant

up-api:
	docker compose up -d --build api

up-all:
	docker compose up -d --build

down:
	docker compose down

health:
	bash scripts/check-health.sh

run:
	uv run python -m uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload

mcp-run:
	uv run python -m app.mcp_server

setup-mcp:
	bash scripts/setup-codex-mcp.sh

wxocr-setup:
	bash scripts/setup-wxocr-linux.sh

wxocr-test:
	bash scripts/test-wxocr-linux.sh

bg-up:
	bash scripts/start-local.sh

bg-down:
	bash scripts/stop-local.sh

bg-status:
	bash scripts/status-local.sh
