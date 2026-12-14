# AI Tool Usage Log

## Tool used

- **Tool:** OpenCode (CLI/desktop coding agent)
- **Models:** `opencode/deepseek-v4.1-flash-free` for planning, `opencode/big-pickle` for implementation
- **Session:** `ses_d8d2b308fffeJi29l2LNKF4O2S`, 2026-12-14
- **Note:** the brief was multi-part plus two short follow-ups; the entries below quote distinct requests from that real conversation. No prompt text was invented.

## Five useful requests

### 1. Execution plan

**Exact quote:** “create me the plan you have all the documents related to this project”

**Why it was useful:** forced a concrete architecture, repository layout, four-day schedule, API contract, and definition of done before code.

**What I checked or changed:** inspected the existing brief, replaced the plan’s Postgres/pgvector assumption with the zero-infrastructure SQLite design, and kept the rule that Tasks 2 and 3 call Task 1 only over HTTP.

### 2. GitHub submission

**Exact quote:** “you need tot upload it in github”

**Why it was useful:** made repository hygiene, commit history, and secret scanning part of the deliverable.

**What I checked or changed:** added `.gitignore` coverage for `.env`, databases, `node_modules`, and build output; kept fixtures and evidence committable; verified `gh` authentication before push.

### 3. Client demo video

**Exact quote:** “the company is asking for the video for testing end to end and getting the correct results its like client demo video”

**Why it was useful:** drove the script toward observable behavior — citations, abstention, approval, and one real failure — instead of slides.

**What I checked or changed:** rewrote the demo around the running console and the measured `T1-K08` typo failure, keeping the first 30 seconds on camera.

### 4. Live deployment links

**Exact quote:** “they are asking for live deployement links”

**Why it was useful:** forced a deployable topology: one Compose stack, Caddy as the single public entry point, same-origin `/kb`, `/inbox`, `/sow` paths.

**What I checked or changed:** added Compose, Caddy, health checks, a seed job, and a no-build static console. I did not claim a live URL until the stack was verified.

### 5. Start and continue the build

**Exact quote:** “ok now start building it” … “continue”

**Why it was useful:** authorized implementation and let work proceed through tests, fixes, and evidence capture without waiting for unspecified hosting or repository choices.

**What I checked or changed:** built all three services, ran unit tests after each change, ran the 80-case eval harness, fixed exposed failures, and captured both evidence reports.

## One AI answer I rejected

- **What the tool suggested:** the first “apply follow-up” implementation replaced the requirement list with the follow-up list, treating any unmentioned baseline item as removed.
- **Why I rejected it:** eval `T3-M28` showed this silently deleted agreed scope, such as the homepage redesign and required phone-number field. That is unsafe contract behavior.
- **What I did instead:** unmentioned baseline requirements now stay `unchanged`; only explicit removal or replacement cues produce `removed`/`changed`. `apply` merges additions, changes, constraints, decisions, questions, and risks, recomputes the estimate, and resets approval to `draft`.
- **Evidence:** `apps/meeting-to-sow/app/service.py` (`_merge_followup`), `apps/meeting-to-sow/tests/test_service.py` (`test_compare_with_apply_resets_approval`), eval `T3-M17`/`T3-M28`, and the E2E “Applying changes resets approval and re-scopes” check.

## Ownership statement

I reviewed and can explain the submitted code. AI-generated code was tested, adapted, and understood before inclusion. I can explain the service boundaries, API contracts, prompts, evaluation results, and known limitations in the live review.
