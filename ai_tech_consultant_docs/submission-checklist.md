# Submission Checklist

## Repository and implementation

- [x] One GitHub repository with one folder per task: <https://github.com/arun20056469/ai-tech-consultant>.
- [x] Task 1 and Task 3 use Python; Task 2 uses strict TypeScript.
- [x] Tasks 2 and 3 call Task 1 over its HTTP API.
- [x] One command starts the full local system (`docker compose up --build -d`).
- [x] Tests cover main success paths, failures, retries, and safety cases.
- [ ] Git commits are spread across the four work days. *(five commits exist, all dated 2026-12-14; a reconstructed four-day timeline was explicitly declined)*
- [x] No API keys, personal data, or secrets are committed.

## Task 1 — Knowledge Brain

- [x] Full initial sitemap crawl is polite and resumable.
- [x] Article text and screenshot descriptions are indexed and linked.
- [x] Daily sync handles added, updated, unchanged, and removed pages.
- [x] Chat answers have citations and honest abstention.
- [x] Human escalation and expert feedback flow work.
- [x] API docs are usable by another developer (`/kb/docs`).

## Task 2 — Inbox Agent

- [x] At least 50 realistic synthetic customer emails (50 fixtures).
- [x] Intent classification and Knowledge Brain API retrieval.
- [x] Human-editable drafts and sent-reply feedback capture.
- [x] Learning behavior is measurable and reversible.
- [x] 20 unchanged approved drafts are not treated as the only auto-send safety gate.
- [x] Unsafe/uncertain categories remain human-reviewed.

## Task 3 — Meeting to SOW

- [x] At least three role-play meeting transcripts.
- [x] One follow-up transcript changes the first meeting.
- [x] Structured scope, task estimates, and client proposal.
- [x] Existing product settings checked through Task 1.
- [x] Long transcript handling and source traceability.
- [x] Follow-up diff identifies added, changed, removed, unchanged, and out-of-scope work.
- [x] Human approval required before client delivery.

## Written submission

- [x] README.md: one page maximum (575 words).
- [x] DESIGN.md: 3–5 pages, with diagram, choices, dropped features, failure modes, next steps (~2,100 words).
- [ ] EVALS.md: 2–3 pages, 20+ cases per task, model comparison, quality/cost/speed. *(80 cases and measured offline baseline complete; live Claude comparison not run because no API key was available — documented explicitly.)*
- [x] AI_LOG.md: one page maximum, five real requests and one rejected answer.
- [ ] Demo video: 10 minutes maximum, face visible for first 30 seconds, all tasks, one failure.
- [ ] 24/7 live deployment link. *(Docker/Caddy production stack is ready; a public tunnel passed 25/25 but is temporary. A persistent host or account credentials are still required.)*
- [x] Total written content is within the assignment's 6–10 page target (~4,640 words, ~9.3 pages at 500 words/page).
- [ ] Live-review readiness: explain code and make a small change without relying on AI to explain it.
