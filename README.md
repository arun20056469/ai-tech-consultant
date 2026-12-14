# AI Tech Consultant

A capstone monorepo for a SaaS support team. One shared, cited product knowledge base powers two downstream workflows: customer-email drafting and meeting-to-scope-of-work.

| Task | Service | Stack | Port (local) |
|---|---|---|---|
| 1 — Knowledge Brain | `apps/knowledge-brain` | Python, FastAPI, SQLite, hybrid retrieval | 8000 |
| 2 — Inbox Agent | `apps/inbox-agent` | strict TypeScript, Express, Zod | 3000 |
| 3 — Meeting-to-SOW | `apps/meeting-to-sow` | Python, FastAPI, SQLite | 8100 |
| Console | `apps/web` | static HTML/CSS/JS | 8080 via Caddy |

Tasks 2 and 3 call Task 1 only through its HTTP API.

## Status

54 unit/integration tests pass, the 25-check end-to-end suite passes 25/25, and 79 of 80 evaluation cases pass (98.8%; one documented typo limitation). The default mode is deterministic and offline, so no model key is required for the demo. With `ANTHROPIC_API_KEY`, Claude synthesis can be enabled; approval gates remain in application code.

## Quick start

```bash
cp .env.example .env
docker compose up --build -d
```

Open <http://localhost:8080>. API docs: <http://localhost:8080/kb/docs> and <http://localhost:8080/sow/docs>. Stop with `docker compose down`. For a 24/7 public deployment behind automatic HTTPS, see [deploy/DEPLOY.md](deploy/DEPLOY.md).

## Tests

```bash
make test
make e2e
```

## Submission documents

- [README](ai_tech_consultant_docs/README.md) — scope, setup, configuration, limitations
- [DESIGN](ai_tech_consultant_docs/DESIGN.md) — architecture, decisions, failure modes, next steps
- [EVALS](ai_tech_consultant_docs/EVALS.md) — 80 cases, dimensions, latency, known failure
- [AI_LOG](ai_tech_consultant_docs/AI_LOG.md) — tool usage, five requests, one rejected answer
- [Demo script](ai_tech_consultant_docs/demo-script.md) — 10-minute walkthrough

Evidence reports: [`evidence/e2e-report.md`](evidence/e2e-report.md) and [`evidence/evals-report.md`](evidence/evals-report.md).

## Safety

`AUTO_SEND_ENABLED=false` by default. A proposal cannot be exported until a named human approves it, and applying changed scope resets approval. Prompt-injection text is treated as data and never executed. `.env` and runtime databases are ignored by git.
