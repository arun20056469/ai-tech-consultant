# 10-Minute Client Demo Script

**Target:** 8–9 minutes. Face visible for the first 30 seconds. Record at 1080p with the console at `http://localhost:8080` (or the deployed URL).

## Before recording

1. Start the stack: `docker compose up --build -d`.
2. Confirm `http://localhost:8080` shows three green health pills.
3. Have these tabs open: **Knowledge**, **Inbox**, **Scope of Work**.
4. Have `evidence/evals-report.md` open in a second window for the failure section.
5. Do a silent rehearsal of the typo question so the failure is genuine, not staged.

## 0:00–0:30 — Introduction (face visible)

“Hi, I’m [name]. This is AI Tech Consultant. It solves three connected problems for a SaaS business: finding the right product answer, replying to customer email with evidence, and turning a client meeting into an approved scope of work. The key design choice is one shared Knowledge Brain, with the email and meeting tools calling it only through its HTTP API.”

## 0:30–2:50 — Task 1: Knowledge Brain

1. Show the health pill and the corpus line: **12 articles, 67 chunks, 1 screenshot**. Explain that the bundled mirror is ingested through the same pipeline a sitemap would use.
2. Ask: **“How do I enable monthly recurring payments?”**
   - Point out the answer, confidence, and the `recurring-payments` citation.
3. Ask: **“How do I require a phone number at checkout?”**
   - Show the screenshot citation and image reference. Explain that the answer came from image-linked knowledge, not just body text.
4. Ask: **“Do you offer refunds if a member cancels?”**
   - Show the grounded policy sentence: cancellation does not automatically issue a refund. No promise is invented.
5. Ask an unsupported question: **“How do I configure SCIM user provisioning?”**
   - Show `no_evidence` and the escalation ticket. Explain that failure is a feature: the system does not guess.
6. Open the escalation queue, resolve one ticket with an expert answer, and ask the same question again. Show that the expert answer is now citable and the 12 fixture articles are still intact.
7. Mention the daily sync: re-running ingestion reports `added=0, unchanged=12`; changed pages create a new version; removed pages are deactivated and cannot be retrieved.

## 2:50–5:00 — Task 2: Inbox Agent

1. Open **Inbox**, choose the Maya / recurring-payments email (`E01`).
2. Click **Analyze**. Show:
   - intent `how_to`, urgency `low`, no safety flags;
   - retrieved evidence and the grounded draft;
   - policy state: `auto_send_eligible=false`, reason “auto-send is disabled by configuration”.
3. Edit one sentence in the draft, then approve it. Show that the edit is recorded and the approval streak advances.
4. Open the prompt-injection email (`E50`). Show the `prompt_injection` flag, the blocked draft, and the security review route. No injected instruction is executed.
5. Open the refund email (`E39`) and the legal email (`E49`). Show that refunds and legal requests always route to a human and never promise money or legal advice.
6. Show the policy panel: 21+ unchanged approvals in `how_to:standard`, yet auto-send is still false. Explain the gates: 20 approvals **and** no safety flags **and** current knowledge **and** a kill switch **and** `AUTO_SEND_ENABLED=true`. The capstone deliberately leaves the last switch off.

## 5:00–7:40 — Task 3: Meeting to Scope of Work

1. Open **Scope of Work** and select **Discovery call — Northwind directory redesign**.
2. Click **Analyze**. Show:
   - 11 requirements, each with speaker, timestamp, and quote;
   - capability mix: 3 existing, 3 partial, 5 custom (checked through Task 1);
   - constraints: March deadline, 15,000 budget;
   - estimate: 66–139 hours, mid 102, medium confidence;
   - the proposal marked **DRAFT**.
3. Try **Export** before approval. Show the 409 `approval_required` response.
4. Approve as a named reviewer, then export the markdown. Show the approved banner.
5. Select the follow-up transcript and click **Compare**. Show:
   - 2 added (featured listings, Spanish site), 1 changed (search + map), 1 removed (ERP), 8 unchanged, 1 out-of-scope (mobile app);
   - deadline March→May and budget 15,000→20,000;
   - estimated impact +9 hours.
6. Click **Apply changes**. Show that the merged project keeps the unmentioned baseline scope, adds Spanish, removes ERP, resets approval to **draft**, and blocks export again. This is the contract-safety point.

## 7:40–8:40 — One real failure and the evaluation

1. In **Knowledge**, ask the typo question: **“How do I conect a payment procesor?”**
   - It returns `no_evidence` and escalates. Explain that retrieval has no fuzzy spelling correction, so one transposed character can drop a valid answer. The failure is safe — no fabrication — but it is a real quality gap.
2. Show `evidence/evals-report.md`:
   - **80 cases**: 27 Knowledge, 24 Inbox, 29 SOW;
   - **79 passed, 1 known issue (T1-K08), 0 unexpected failures**;
   - p50/p95: 23.3/54.2 ms (Knowledge), 45.9/63.0 ms (Inbox), 0.0/434.7 ms (SOW).
3. Show `evidence/e2e-report.md`: **25/25 checks pass** across all three services.
4. State the fix you would make: fuzzy token matching or spelling correction before retrieval, with a regression test added first.

## 8:40–9:00 — Close

“The architecture is one shared knowledge API, two consumers, and human approval at every risky boundary. The measured build passes 25 of 25 end-to-end checks and 79 of 80 evaluation cases, with one documented typo limitation. The next step is a measured Claude comparison and a vision/OCR pass on real screenshots.”

## Recovery lines

- If a service is down: switch to `make logs` and show the health checks; do not improvise results.
- If a query unexpectedly answers: use the documented unsupported question (`SCIM`) or the typo case; the goal is to show honest behavior, not a perfect demo.
- If Docker is unavailable: run the three local services and the static console, then use the committed evidence reports for the measured numbers.
