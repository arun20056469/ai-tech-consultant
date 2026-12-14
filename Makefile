# AI Tech Consultant capstone — common commands
# Windows: run from Git Bash, or use the documented PowerShell equivalents.

PYTHON ?= .venv/Scripts/python.exe
COMPOSE ?= docker compose
BASE ?= http://localhost:8080

.PHONY: help up down logs clean seed test test-kb test-inbox test-sow e2e dev-kb dev-inbox dev-sow web

help:
	@echo "up        Build and start the full stack on http://localhost:8080"
	@echo "down      Stop the stack (volumes are kept)"
	@echo "clean     Stop the stack and delete its volumes"
	@echo "seed      Re-ingest the help-center fixtures"
	@echo "test      Run all unit tests"
	@echo "e2e       Run the end-to-end proof against $(BASE)"
	@echo "logs      Follow service logs"

up:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

clean:
	$(COMPOSE) down -v

logs:
	$(COMPOSE) logs -f --tail=100

seed:
	curl -sS -X POST $(BASE)/kb/v1/ingest -H "content-type: application/json" -d '{"source":"fixtures"}'
	@echo

test: test-kb test-inbox test-sow

test-kb:
	$(PYTHON) -m pytest apps/knowledge-brain -q

test-inbox:
	cd apps/inbox-agent && npm test

test-sow:
	$(PYTHON) -m pytest apps/meeting-to-sow -q

e2e:
	$(PYTHON) scripts/e2e.py --base $(BASE)

dev-kb:
	cd apps/knowledge-brain && ../../$(PYTHON) -m uvicorn app.api.main:app --reload --port 8000

dev-inbox:
	cd apps/inbox-agent && npm run dev

dev-sow:
	cd apps/meeting-to-sow && ../../$(PYTHON) -m uvicorn app.api.main:app --reload --port 8100

web:
	cd apps/web && ../../$(PYTHON) -m http.server 5173
