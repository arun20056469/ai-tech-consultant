# Design — AI Tech Consultant

## 1. Business problem

Small software and service businesses lose time in three places: finding product answers, answering repeated customer email, and turning unstructured client conversations into precise work. Those workflows depend on the same product facts but are usually handled in separate tools by separate people.

This system creates one shared Knowledge Brain and two consumers. The boundary is deliberate: product facts are indexed and cited once, while email and meeting workflows own their own policies and approval rules. A business can replace the help-center source, company voice, mailbox adapter, or transcript source without rewriting the core retrieval and review logic.

## 2. Users and outcomes

| User | Need | System outcome |
|---|---|---|
| Support specialist | Find a correct answer quickly | Cited answer, or a clear abstention and escalation |
| Customer success manager | Reply consistently and follow up | Editable grounded draft plus an audit trail of edits |
| Consultant / project manager | Turn discussion into actionable work | Typed requirements, traceable estimate, proposal, change log |
| Human expert | Correct knowledge gaps safely | Reviewed answer becomes a versioned knowledge document |
| Reviewer / owner | Keep automation under control | Visible approval gates and a kill switch that defaults off |

## 3. Architecture

```mermaid
flowchart TD
    A[Help-center fixture mirror or sitemap] --> B[Polite fetcher and parser]
    B --> C[Article chunks and screenshot records]
    C --> D[(SQLite: articles, versions, chunks, images)]
    D --> E[Hybrid BM25 + hashing-vector retrieval]
    E --> F[Extractive answerer or optional Claude]
    F --> G[Citation, coverage and safety checks]
    G --> H[FastAPI Knowledge API]
    H --> I[Web console]
    H --> L[Inbox Agent TypeScript]
    H --> M[Meeting-to-SOW Python]
    L --> N[Human review: approve, edit, reject]
    N --> O[Feedback and cohort policy]
    O --> L
    M --> P[Human approval]
    P --> Q[Proposal export and change log]
    R[Unanswered question] --> S[Escalation queue]
    S --> T[Expert answer ingestion]
    T --> D
```

All three services run in one Docker Compose stack behind Caddy. Caddy serves the static console and routes same-origin paths `/kb`, `/inbox`, and `/sow` to the services, which avoids browser CORS concerns in the demo. In local development the services run on ports 8000, 3000 (or 3001), and 8100.

**Service boundary:** Task 1 owns ingestion, parsing, storage, retrieval, answer generation, citations, and escalation. Tasks 2 and 3 call the documented HTTP API through small typed clients. They do not import Python modules from Task 1 or access its database.

## 4. Task 1 — Knowledge Brain

### Ingestion

1. Read a sitemap (or the bundled mirror), normalize URLs, and deduplicate fragments and query variants.
2. Fetch pages in bounded batches with a user agent, configurable delay, concurrency limit, timeout, and bounded retry/backoff.
3. Persist job and per-URL status, so an interrupted crawl can resume instead of restarting.
4. Parse title, headings, body, canonical URL, and image references. The fixture parser also supports explicit screenshot descriptions.
5. Chunk text by heading and word budget; retain article ID, version, section, source URL, and content hash.
6. Store image URL/hash, description, article/version, and processing status.
7. Compute a deterministic hashing embedding and build a lexical BM25-style index. Both are stored in SQLite.
8. On daily sync, compare the sitemap URL set and content hashes. Reprocess new/changed pages, leave unchanged pages untouched, and deactivate removed pages. Deactivation is an `active` flag plus a tombstone in version history, not a physical delete.
9. Expert answers are ingested through a **partial ingest** path. Only the expert document is added or updated; the rest of the corpus is untouched, so resolving a ticket cannot accidentally remove fixture articles.

The fixture mirror contains 12 articles, 67+ chunks, and one screenshot-backed article. A second sync is idempotent: `added=0`, `unchanged=12`.

### Retrieval and answering

Retrieval is hybrid: a BM25-style lexical score and a hashing-vector cosine score are normalized and combined. The top candidates are filtered to the active article version, then the answerer computes query-term coverage and a confidence score.

- `answered`: coverage is at least 0.45, or coverage is at least 0.35 with a vector score of at least 0.25. The answer is assembled from the strongest evidence sentences, with article title, section, URL, and image references.
- `needs_human`: related material exists but does not meet the threshold. An escalation ticket is created.
- `no_evidence`: nothing relevant exists. The answer states that clearly and creates an escalation.

Every answered response includes citations and `image_refs` when the evidence is screenshot-linked. Retrieved text is treated as untrusted data: instruction-like content is not executed, and prompt-injection text never appears in the answer. The optional Claude path uses the same evidence set and falls back to the extractive answer on error or timeout.

## 5. Task 2 — Inbox Agent

The TypeScript service uses a narrow typed client for `POST /v1/query`. Its pipeline is:

`email → deterministic classifier → Knowledge API query → grounded draft → policy gate → human review → feedback store`

The classifier returns a stable intent (`how_to`, `billing`, `refund`, `bug`, `account`, `quote`, `complaint`, `security`, `legal`, `follow_up`, `other`), an urgency, safety flags, a confidence, and a rationale. Sensitive categories always require human review, regardless of the score.

Drafts are built only from retrieved evidence. If the Knowledge Brain abstains, the draft asks for human review rather than inventing an answer. The original email, classification, evidence, draft, final reply, approval, edits, rejection reason, and timestamps are stored in a JSON store.

**Learning policy.** Learning happens from approved final replies, not unreviewed drafts. A cohort is the intent plus a sensitivity class, for example `how_to:standard` or `other:sensitive`. Auto-send requires all of:

- at least 20 consecutive unchanged human approvals in that cohort,
- no safety flags and no sensitive category,
- a current, answered knowledge result above the confidence floor,
- no kill switch and no configuration override,
- `AUTO_SEND_ENABLED=true`.

In this capstone `AUTO_SEND_ENABLED` stays false. The evaluation drives a cohort to 20 approvals and proves that eligibility alone still does not send. A rejection or edit resets the streak. A kill switch blocks every cohort until released.

## 6. Task 3 — Meeting to Scope of Work

The Python service uses explicit stages with typed records:

1. **Transcript normalization:** parse speaker labels, timestamps, and unlabeled lines; chunk long transcripts with overlap and retain source spans.
2. **Requirement extraction:** classify statements into requirements, constraints, decisions, risks, open questions, and scope notes. Meta/filler utterances and prompt-injection lines are ignored.
3. **Capability checking:** query Task 1 for each requirement and classify it as `existing`, `partial`, `custom`, or `unknown`. Existing settings are preferred over custom development when the evidence supports them.
4. **Estimation:** assign a type, complexity, and hours range to each requirement; sum to a low/mid/high range with confidence and assumptions.
5. **Proposal:** render scope, deliverables, exclusions, assumptions, timeline, and commercial placeholders. The draft is visibly marked as unapproved.
6. **Change analysis:** compare a follow-up transcript with the approved baseline and classify items as `added`, `changed`, `removed`, `unchanged`, or `out_of_scope`, with per-item hours impact and constraint changes.
7. **Human approval:** export is blocked with HTTP 409 until a named reviewer approves. Applying changes resets the project to `draft`, so changed scope cannot inherit the old approval.

**Diff semantics.** Baseline requirements that the follow-up does not mention are `unchanged`, not removed. Only explicit removal or replacement cues produce `removed` or `changed`. Applying a diff merges the follow-up into the baseline: unmentioned requirements are retained, explicit removals drop items, changed and added items replace or add, and constraints, decisions, questions, and risks are merged. The estimate is then recomputed from the merged scope.

The three seeded role-play transcripts cover a directory redesign, an ambiguous membership-portal workshop, and a follow-up that adds a Spanish site and featured listings, changes search, removes the ERP integration, changes the deadline from March to May, and raises the budget from 15,000 to 20,000. The measured baseline is 11 requirements, capability mix 3 existing / 3 partial / 5 custom, and a 66–139 hour range (mid 102).

## 7. Data and API contracts

Core records:

- **Article:** canonical URL, title, active flag, current version, content hash, crawl timestamps.
- **Chunk:** article/version ID, section, text, embedding, token count.
- **ImageAsset:** article/version ID, URL/hash, description, status.
- **Job / JobItem:** resumable crawl state and per-URL outcome.
- **QueryLog / Feedback / Escalation:** question, answer, rating, correction, expert resolution.
- **EmailCase:** message, classification, evidence, draft, final reply, approval, edits, reason.
- **MeetingProject:** transcript, typed state, estimate, proposal, approval.
- **ScopeChange:** baseline item, follow-up item, change type, source span, impact.

The shared contract is `POST /v1/query`, which returns `answer`, `status`, `confidence`, `citations`, `escalation`, and a request ID. The other public endpoints are `GET /health`, `GET /v1/stats`, `POST /v1/feedback`, `GET /v1/escalations`, `POST /v1/escalations/{id}/resolve`, `POST /v1/ingest`, and `GET /v1/ingest/{job_id}`. OpenAPI is generated by FastAPI at `/docs` for each Python service.

## 8. Model and offline strategy

The system is designed to run in two modes:

- **Offline deterministic (default, measured):** hashing embeddings, BM25-style lexical retrieval, extractive answers, rule-based classification/extraction, deterministic estimates. This makes the demo reproducible without a key and makes failures explainable.
- **Optional Claude synthesis:** when `ANTHROPIC_API_KEY` is present, retrieved evidence can be passed to a Claude model for answer synthesis. The application still enforces citations, abstention, escalation, and approval gates. A failure or timeout falls back to the extractive answer.

A live model comparison was not run because no API key was available in the build environment. The evaluation therefore measures the deterministic baseline honestly; it does not claim unmeasured model quality, cost, or speed.

## 9. Security, reliability, and human control

- Treat help-center pages, email bodies, and transcripts as untrusted input. Instruction-like text is data, never policy.
- Do not expose secrets, prompts, or customer data. `.env` is ignored; only `.env.example` is committed.
- Optional API keys protect admin endpoints (`/v1/ingest`, escalation resolution, transcript creation, approval).
- Bound request sizes and validate payloads with Pydantic/Zod; malformed input returns a structured 4xx.
- Crawler concurrency and delays are configurable; retries are bounded.
- Log request IDs, source IDs, and decisions without logging unnecessary personal data.
- Require human approval for email and proposal actions by default.
- Keep an audit trail for approvals, edits, rejections, and scope changes.
- Auto-send is off by default and the kill switch overrides eligibility.

## 10. Features dropped and why

| Deferred feature | Reason |
|---|---|
| Autonomous email sending | High customer and reputation risk; the capstone proves the gates, not production sending |
| Fine-tuning | Too little trusted feedback data; versioned examples and prompts are easier to inspect and roll back |
| Knowledge graph / cross-encoder reranker | Hybrid retrieval is simpler to implement and measure within the deadline |
| Full Gmail/Outlook OAuth | Provider edge cases would consume the schedule; fixtures and an upload API prove the workflow |
| Vision model for real screenshots | No key was available; the screenshot path is structural and fixture-described |
| Multi-agent orchestration framework | Explicit typed stages are easier to debug and explain in a live review |
| Multi-tenant billing, SSO, and RBAC | Important for production, not necessary to prove the core workflow |

## 11. What can break

- A sitemap can omit pages, change structure, or return transient errors.
- Too-fast crawling can overload the source; rate limits and resume support are required.
- Screenshots may contain tiny text or UI states that a model misreads; OCR and region citations are future work.
- Vector similarity can retrieve related but incorrect policy text; coverage thresholds and abstention reduce this risk.
- A page can change without a reliable timestamp; content hashes are the fallback.
- Removed pages can leak if stale vectors are not deactivated; the active-version join prevents this.
- Email and transcript content can contain prompt injection or sensitive data; it is treated as untrusted and sensitive categories route to humans.
- Transcripts can be incomplete, contradictory, or misattributed; the system flags contradictions and unlabeled speakers instead of silently choosing.
- Estimates can look precise despite missing requirements; the UI shows ranges, assumptions, and confidence.
- Human feedback can be noisy; cohort performance must be monitored before any automation.

## 12. Next steps

1. Add authenticated multi-tenant ingestion and per-tenant isolation.
2. Add a real mailbox adapter with secure attachment handling and outbound approval.
3. Add a vision/OCR pipeline and image-region citations for screenshots.
4. Run a measured Claude model comparison on the fixed eval set before changing defaults.
5. Add calibrated confidence, offline regression gates, and dashboards for freshness and drift.
6. Run a longer pilot before enabling any autonomous email category.
