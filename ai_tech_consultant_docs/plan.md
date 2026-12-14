# AI Tech Consultant — 4-Day Execution Plan

## 1. Mission

Build one reusable AI Tech Consultant for software and SaaS businesses. It must:

1. Answer product questions using a fresh, multimodal knowledge base.
2. Read customer emails and prepare grounded replies that improve from human edits.
3. Convert meeting transcripts into an approved scope, estimate, and proposal, including change tracking.

**Core rule:** Tasks 2 and 3 call Task 1 through its HTTP API. They must not import Task 1 internals or duplicate its retrieval logic.

## 2. Scope and delivery strategy

Build a dependable end-to-end vertical slice before adding advanced features. The first demonstrable path is:

`Help-center sitemap → crawl and index → ask question with citations → email draft → transcript scope and estimate`

### Must-have

- Sitemap discovery, polite crawling, retries, resumable batches, content hashing and daily incremental sync.
- Article text and image extraction; image descriptions linked to source article and image URL.
- Hybrid retrieval (keyword + vector), top-k selection, reranking where evaluation supports it, citations, and an explicit insufficient-evidence response.
- FastAPI knowledge API with documented request/response schemas.
- Human escalation when the Knowledge Brain cannot answer; expert answer can be added as reviewed knowledge.
- TypeScript inbox workflow: classify email, retrieve facts via Task 1 API, draft in company tone, capture sent reply and edits.
- A conservative auto-send eligibility policy: at least 20 consecutive unchanged human-approved drafts for the same narrowly defined intent, plus quality/safety gates. Start in draft-only mode.
- Python meeting workflow: transcript ingestion/chunking, requirement extraction, product-setting lookup through Task 1, gap questions, estimates, proposal, and human approval.
- Follow-up transcript comparison: added, changed, removed, unchanged, and out-of-scope requirements.
- At least 20 eval cases per task, model comparisons, and measured quality/cost/latency.
- README, DESIGN, EVALS, AI_LOG, demo script, and one-command local startup.

### Defer unless the core is stable

- Full Gmail/Outlook integration; begin with an email upload/paste interface and a local mailbox fixture.
- Automatic sending of customer emails.
- Fine-tuning, complex knowledge graphs, autonomous agents with unrestricted tools, multi-tenant billing, production SSO, and elaborate analytics.
- Perfect OCR for every possible image. Support common screenshots and report extraction failures.

## 3. Architecture and repository contract

Suggested monorepo:

```text
ai-tech-consultant/
├── apps/
│   ├── knowledge-brain/             # Python + FastAPI (Task 1)
│   │   ├── app/
│   │   │   ├── api/                  # routes and schemas
│   │   │   ├── ingestion/            # sitemap, crawler, parser, image pipeline
│   │   │   ├── retrieval/            # lexical/vector retrieval, ranking
│   │   │   ├── memory/               # articles, chunks, images, feedback, versions
│   │   │   ├── jobs/                 # initial crawl and daily sync
│   │   │   └── evaluation/
│   │   └── tests/
│   ├── inbox-agent/                  # TypeScript strict mode (Task 2)
│   │   ├── src/
│   │   │   ├── api/
│   │   │   ├── agents/               # classify, retrieve, draft, policy
│   │   │   ├── learning/             # feedback, intent cohorts, rollback
│   │   │   ├── knowledge-client/     # Task 1 API client only
│   │   │   └── evaluation/
│   │   └── tests/
│   └── meeting-to-sow/               # Python (Task 3)
│       ├── app/
│       │   ├── agents/               # extract, clarify, solution, estimate, proposal
│       │   ├── transcript/           # ingest, normalize, chunk, compare
│       │   ├── knowledge_client/     # Task 1 API client only
│       │   └── evaluation/
│       └── tests/
├── shared/
│   ├── contracts/                    # OpenAPI snapshot / JSON schemas
│   └── fixtures/                     # synthetic emails and meeting transcripts
├── docs/
│   ├── plan.md
│   ├── README.md
│   ├── DESIGN.md
│   ├── EVALS.md
│   ├── AI_LOG.md
│   └── demo-script.md
├── docker-compose.yml
├── .env.example
└── Makefile
```

Use one database service (PostgreSQL with pgvector is a practical option) for article metadata, chunks, embeddings, feedback, escalation tickets, and version history. Keep raw crawled assets in a local data directory for the demo; use object storage in production. Redis/Celery or a simple persisted job table can handle scheduled ingestion. Do not add infrastructure unless it solves a measured need.

## 4. Four-day schedule

### Day 1 — Knowledge Brain foundation

**Outcome:** A user can ask a question against a small but real crawl and receive cited answers.

- [ ] Create monorepo, environment files, linting, formatting, type checks, tests, Docker Compose.
- [ ] Inspect the Brilliant Directories sitemap and record page counts and URL patterns.
- [ ] Implement polite sitemap fetch, URL normalization, allowlist, robots/terms review, rate limit, timeout, retry with backoff.
- [ ] Persist crawl jobs and per-URL status so a stopped crawl resumes safely.
- [ ] Parse article title, headings, body, canonical URL, last-modified/ETag when available, and image references.
- [ ] Chunk by headings and token budget; preserve article and section metadata.
- [ ] Implement embeddings plus keyword search; persist hashes and source metadata.
- [ ] Expose `/health`, `/v1/ingest`, `/v1/query`, and `/v1/feedback`.
- [ ] Add 8–10 initial knowledge questions and inspect citations manually.

**Day 1 gate:** At least one end-to-end query returns answer, source URL, relevant passage, and honest abstention for an unsupported question.

### Day 2 — Multimodal ingestion and freshness

**Outcome:** Images are represented, and changed pages update without reprocessing everything.

- [ ] Download article images respectfully with size/type limits and deduplication.
- [ ] Generate image captions/visual descriptions using a vision-capable Claude model or a measured alternative.
- [ ] Store image description, image URL/hash, article ID, caption model, and processing status.
- [ ] Add image descriptions to retrieval while keeping the original image as a traceable source.
- [ ] Compare sitemap URL set and content hashes against stored versions.
- [ ] Process only new/changed pages; mark removed pages inactive so they cannot be retrieved.
- [ ] Schedule daily sync; add failed-item retry and crawl summary.
- [ ] Add human escalation queue and expert-answer review/ingestion flow.
- [ ] Expand Task 1 evaluation to 20 cases; record quality, latency, and cost.

**Day 2 gate:** Demonstrate new, updated, unchanged, and removed page behavior; demonstrate one screenshot-dependent answer or clearly document a failure.

### Day 3 — Inbox Agent and Meeting-to-SOW vertical slices

**Outcome:** Both downstream tasks call Task 1 over HTTP and produce structured, reviewable outputs.

**Inbox Agent (TypeScript):**
- [ ] Define strict schemas for email input, intent, retrieved evidence, draft, feedback, and send decision.
- [ ] Classify intent: how-to, bug, billing/refund, complaint, quote, project request, follow-up, other.
- [ ] Call Task 1 `/v1/query`; do not import its Python code or vector store.
- [ ] Draft in configurable company voice; cite internal evidence in the review UI.
- [ ] Capture original draft, human-edited final reply, approval status, and reason.
- [ ] Generate at least 50 synthetic realistic emails across intents and edge cases.
- [ ] Build a conservative cohort policy for repeated unchanged drafts; keep auto-send disabled by default.

**Meeting-to-SOW (Python):**
- [ ] Normalize and chunk long transcripts with speaker/time metadata.
- [ ] Extract requirements, constraints, assumptions, decisions, open questions, and risks into JSON.
- [ ] Query Task 1 to identify existing product settings/features before proposing custom development.
- [ ] Create task breakdown, estimates with rationale/ranges, dependencies, and confidence.
- [ ] Generate scope, exclusions, assumptions, and client proposal.
- [ ] Compare follow-up transcript with baseline and label each change.
- [ ] Require human approval before proposal export or client delivery.
- [ ] Prepare three role-play meeting transcripts, including one follow-up that changes the first.

**Day 3 gate:** One email draft and one complete SOW flow work end-to-end; both visibly call the Knowledge Brain API.

### Day 4 — Evaluation, hardening, documentation, demo

**Outcome:** Reproducible submission with honest measured results.

- [ ] Reach 20+ test cases for each task (60+ total); include hidden-test-like cases.
- [ ] Compare at least two Claude model options; compare a non-Claude model only if useful and permitted by the brief.
- [ ] Measure quality, cost per operation, p50/p95 latency, failure rate, and retry rate.
- [ ] Test prompt injection in help articles, emails, and transcripts; treat retrieved content as untrusted data.
- [ ] Test API timeout, malformed output, rate limit, missing evidence, duplicate pages, image failure, and database restart.
- [ ] Verify removed articles never appear in answers.
- [ ] Add human approval, audit log, retry limits, and rollback for learned policy changes.
- [ ] Run all services with one command; write setup instructions from a clean environment.
- [ ] Complete README (1 page), DESIGN (3–5 pages), EVALS (2–3 pages), AI_LOG (1 page).
- [ ] Record a demo under 10 minutes, face visible for first 30 seconds, include one success and one failure.
- [ ] Verify Git commits span all four days and remove secrets/data that should not be committed.

**Day 4 gate:** A clean clone can start the system, run tests, and reproduce the demo without manual code edits.

## 5. API contract — Task 1

Keep the API small and stable. Publish OpenAPI docs and sample curl requests.

### `POST /v1/query`

Request:
```json
{
  "question": "How do I configure recurring payments?",
  "top_k": 6,
  "filters": {"status": "active"},
  "conversation_id": "optional-id"
}
```

Response:
```json
{
  "answer": "Grounded answer or explicit insufficient-evidence message.",
  "status": "answered",
  "confidence": 0.82,
  "citations": [
    {
      "article_id": "article-123",
      "title": "Configure recurring payments",
      "url": "https://example.com/article",
      "section": "Payment settings",
      "quote": "Relevant supporting passage",
      "image_refs": []
    }
  ],
  "escalation": {"created": false, "ticket_id": null},
  "request_id": "req-id"
}
```

`status` should be one of `answered`, `needs_human`, or `no_evidence`. Confidence is a calibrated/internal score, not a guarantee. Do not return a confident answer when evidence is weak.

### Other endpoints

- `GET /health` — service and dependency health.
- `POST /v1/ingest` — start or resume an ingestion job (admin-protected).
- `GET /v1/ingest/{job_id}` — progress and failures.
- `POST /v1/feedback` — answer rating, correction, expert response, or escalation resolution.
- `GET /v1/articles/{article_id}` — active article metadata and version history (admin-protected).

## 6. Agent responsibilities and safety

### Knowledge Brain
- Crawler: discovers URLs and fetches politely.
- Parser: extracts content and image references.
- Vision processor: describes screenshots and links them to articles.
- Indexer: chunks and stores searchable records.
- Retriever/answerer: retrieves evidence and produces cited answer.
- Evaluator: checks grounding, abstention, freshness, latency, and cost.
- Human escalation: stores unanswered question and reviewed expert response.

### Inbox Agent
- Classifier → Knowledge API client → Reply drafter → Policy checker → Human review → Feedback learner.
- Never invent refund policy, pricing, commitments, delivery dates, or legal promises.
- Complaints, refunds, security issues, legal requests, sensitive data, and low-confidence cases always require human review.
- Auto-send only after 20 consecutive unchanged approved drafts in the same narrowly defined intent cohort **and** passing quality, safety, and recency gates. One bad outcome, material policy change, or drift signal suspends auto-send and returns the cohort to review.

### Meeting-to-SOW
- Transcript analyst → Requirement normalizer → Product capability checker (Task 1 API) → Clarification agent → Estimator → Proposal writer → Human approval.
- Distinguish confirmed requirements from assumptions and unresolved questions.
- Estimates must include rationale, range, confidence, and dependencies; do not present model-generated hours as commitments.
- Follow-up comparison must preserve the original baseline and produce a change log.
- No proposal is sent without explicit human approval.

## 7. Model strategy and measurement

Claude is the primary model family. Do not select a model by reputation alone.

Benchmark at least two Claude options for each materially different workload:
- Knowledge answer generation and image understanding.
- Email intent classification and reply drafting.
- Transcript extraction, long-context synthesis, and proposal generation.

Use the same fixed eval set, prompts, retrieval results, and output schema for fair comparison. Record model ID, prompt version, date, input/output tokens, price source, latency, retries, quality scores, and cost. Use a smaller/cheaper model for classification only if it meets the quality threshold. Use a stronger model for complex long transcripts if measured gains justify cost. Do not invent benchmark numbers.

## 8. Definition of done

- [ ] Three tasks run in their required languages.
- [ ] Tasks 2 and 3 call Task 1 through its documented API.
- [ ] Knowledge Brain has resumable initial crawl, daily incremental sync, image descriptions, citations, abstention, and human feedback.
- [ ] Inbox Agent has 50+ synthetic emails, draft/edit/send feedback capture, and safe auto-send gating.
- [ ] Meeting workflow has three role-play transcripts and a changed follow-up meeting.
- [ ] 20+ evals per task, model comparisons, quality/cost/speed metrics.
- [ ] Human approval gates and audit trail are visible.
- [ ] README, DESIGN, EVALS, AI_LOG, demo video are complete.
- [ ] One-command startup and clean-clone verification pass.
- [ ] Every claim in the write-up is supported by a test, log, or measured result.
