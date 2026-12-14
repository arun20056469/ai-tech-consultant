# AI Tech Consultant

AI Tech Consultant is a capstone monorepo for a SaaS business. It turns one shared product knowledge base into three workflows:

1. **Knowledge Brain (Python / FastAPI, Task 1):** ingests a help-center sitemap or bundled mirror, indexes article text and screenshot knowledge, answers with citations, abstains when evidence is weak, and escalates gaps to a human expert.
2. **Inbox Agent (strict TypeScript / Express, Task 2):** classifies email, retrieves evidence from the Knowledge Brain over HTTP, drafts a grounded reply, and records human approvals, edits, and rejections. Auto-send is off by default.
3. **Meeting-to-SOW (Python / FastAPI, Task 3):** extracts requirements, constraints, decisions, risks, and questions from transcripts, checks existing capability through the Knowledge Brain API, estimates work, renders a proposal, and diffs a changed follow-up. A human must approve before export.

Tasks 2 and 3 call Task 1 only through its HTTP API; they never import its modules or read its database.

## Status

Implemented and tested: **54 unit/integration tests**, a **25/25 end-to-end suite**, and **79/80 evaluation cases** (98.8%; one documented typo limitation), all reproducible from this repository. See [`evidence/`](../evidence/) and [EVALS.md](EVALS.md).

The default mode is deterministic and offline, so the demo needs no API key. With `ANTHROPIC_API_KEY`, the Knowledge Brain can use Claude; safety and approval gates remain in application code.

## Architecture

```text
Help center (fixture mirror or sitemap)
                 |
                 v
      Knowledge Brain :8000
      SQLite + hybrid BM25/vector index
      citations | abstention | escalation
             /       \
        HTTP API      HTTP API
           /             \
   Inbox Agent :3000   Meeting-to-SOW :8100
   classify -> draft   extract -> estimate
   human feedback      proposal -> approval
           \             /
            v           v
          Web console (static UI, Caddy :8080)
```

## Quick start (Docker)

```bash
cp .env.example .env          # optional: add ANTHROPIC_API_KEY or admin keys
docker compose up --build -d
```

Open <http://localhost:8080>. Caddy serves the console and proxies `/kb`, `/inbox`, and `/sow`. API docs: <http://localhost:8080/kb/docs> and <http://localhost:8080/sow/docs>. Stop with `docker compose down`; re-seed with `make seed`.

## Local development

Python 3.11+ and Node.js 20+. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r apps\knowledge-brain\requirements.txt -r apps\meeting-to-sow\requirements.txt
cd apps\knowledge-brain
..\..\.venv\Scripts\python -m uvicorn app.api.main:app --port 8000
```

```powershell
# second terminal
Invoke-RestMethod -Method Post http://127.0.0.1:8000/v1/ingest `
  -ContentType 'application/json' -Body '{"source":"fixtures"}'
cd apps\inbox-agent; npm install; $env:PORT="3000"; npm run dev
```

```powershell
# third terminal
cd apps\meeting-to-sow
..\..\.venv\Scripts\python -m uvicorn app.api.main:app --port 8100
```

The console runs with `make web` at <http://localhost:5173>; API bases are configurable in `apps/web/config.js`.

## Tests and evidence

```bash
make test     # 10 KB + 21 Inbox + 23 SOW
make e2e      # 25 checks against http://localhost:8080
```

```bash
.venv\Scripts\python scripts\evals.py --kb-base http://127.0.0.1:8000 `
  --inbox-base http://127.0.0.1:3000 --sow-base http://127.0.0.1:8100
```

Reports: [`evidence/e2e-report.md`](../evidence/e2e-report.md) and [`evidence/evals-report.md`](../evidence/evals-report.md).

## Configuration

`ANTHROPIC_API_KEY` (empty by default) enables optional Claude synthesis. `AUTO_SEND_ENABLED` must stay `false`. `KNOWLEDGE_API_KEY`/`SOW_API_KEY` optionally protect admin endpoints. `KB_DB_PATH`, `MTS_DB_PATH`, and `INBOX_DATA_FILE` set storage paths. Never commit `.env` or real credentials.

## Known limitations

- The demo ingests a 12-article fixture mirror; the live sitemap crawler is implemented but was not run against the external source.
- Screenshot knowledge uses fixture descriptions, not a vision model.
- Offline answers are extractive. No live Claude comparison was run (no key available); the optional path is wired but unmeasured.
- Email and transcript data are synthetic; there is no Gmail/Outlook integration or real sending.
- The console has no login; SQLite/JSON stores are single-node and not multi-tenant.

## Submission documents

[DESIGN.md](DESIGN.md) · [EVALS.md](EVALS.md) · [AI_LOG.md](AI_LOG.md) · [demo-script.md](demo-script.md)
