/* AI Tech Consultant capstone console — vanilla JS, no build step. */
(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const params = new URLSearchParams(location.search);
  const overrides = window.APP_CONFIG || {};
  const bases = {
    knowledge: (params.get("kb") || overrides.knowledge || "/kb").replace(/\/$/, ""),
    inbox: (params.get("inbox") || overrides.inbox || "/inbox").replace(/\/$/, ""),
    sow: (params.get("sow") || overrides.sow || "/sow").replace(/\/$/, ""),
  };

  const state = {
    health: {},
    kbLast: null,
    emails: [],
    cases: [],
    activeEmailId: null,
    selectedTranscript: null,
    transcripts: [],
    project: null,
    diff: null,
  };

  const escapeHtml = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));

  const safeUrl = (value) => {
    try {
      const url = new URL(value, location.href);
      return ["http:", "https:"].includes(url.protocol) ? url.href : null;
    } catch {
      return null;
    }
  };

  const pct = (value) => `${Math.round(Number(value || 0) * 100)}%`;
  const shortDate = (value) => {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  };
  const num = (value) => (value == null ? "—" : Number(value).toLocaleString());

  async function api(base, path, options = {}) {
    const response = await fetch(base + path, {
      headers: { "content-type": "application/json" },
      ...options,
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    if (!response.ok) {
      const detail = payload?.detail;
      const message =
        (detail && typeof detail === "object" ? detail.message || detail.error : detail) ||
        payload?.message ||
        payload?.error ||
        `${response.status} ${response.statusText}`;
      throw new Error(message);
    }
    return payload;
  }

  function setPill(key, ok, detail) {
    const pill = $(`.service-status [data-service="${key}"]`);
    if (!pill) return;
    pill.className = `pill ${ok ? "pill-ok" : "pill-bad"}`;
    pill.title = ok ? detail || "Healthy" : detail || "Unreachable";
  }

  async function checkHealth() {
    const checks = [
      ["knowledge", `${bases.knowledge}/health`],
      ["inbox", `${bases.inbox}/health`],
      ["sow", `${bases.sow}/health`],
    ];
    await Promise.all(
      checks.map(async ([key, url]) => {
        try {
          const response = await fetch(url, { cache: "no-store" });
          if (!response.ok) throw new Error(String(response.status));
          const data = await response.json();
          state.health[key] = data;
          setPill(key, true, `v${data.version || "?"} · ${data.llm || data.status || "ok"}`);
        } catch (error) {
          state.health[key] = null;
          setPill(key, false, error.message);
        }
      }),
    );
    const mode = state.health.knowledge?.llm || state.health.sow?.llm;
    if (mode) $("#build-mode").textContent = mode.includes("claude") ? "Claude-assisted mode" : "Deterministic offline mode";
  }

  // ------------------------------------------------------------------ tabs
  $$(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      $$(".tab").forEach((item) => item.classList.toggle("is-active", item === tab));
      $$(".panel").forEach((panel) => panel.classList.toggle("is-active", panel.id === `panel-${tab.dataset.panel}`));
    });
  });

  // ------------------------------------------------------------- task 1: KB
  const kbResult = $("#kb-result");

  function renderCitations(citations) {
    if (!citations?.length) return `<p class="fine">No citations returned.</p>`;
    return `<div class="citations">${citations
      .map((citation) => {
        const url = safeUrl(citation.url);
        const title = url
          ? `<a href="${escapeHtml(url)}" target="_blank" rel="noreferrer">${escapeHtml(citation.title)}</a>`
          : escapeHtml(citation.title);
        const images = (citation.image_refs || []).length
          ? `<span class="badge badge-teal">screenshot evidence ×${citation.image_refs.length}</span>`
          : "";
        return `<div class="citation">
          <h4>${title}</h4>
          <p class="citation-meta">${escapeHtml(citation.section || "")}${images ? ` · ${images}` : ""}</p>
          ${citation.quote ? `<blockquote>${escapeHtml(citation.quote)}</blockquote>` : ""}
        </div>`;
      })
      .join("")}</div>`;
  }

  function renderKbAnswer(question, data) {
    const statusMap = {
      answered: ["Answered from evidence", "badge-ok"],
      needs_human: ["Needs a human expert", "badge-warn"],
      no_evidence: ["No evidence — abstained", "badge-bad"],
    };
    const [label, badgeClass] = statusMap[data.status] || [data.status, "badge"];
    state.kbLast = { question, data };
    kbResult.innerHTML = `
      <div class="result-head">
        <span class="badge ${badgeClass}">${escapeHtml(label)}</span>
        <span class="badge">confidence ${pct(data.confidence)}</span>
        <span class="badge">${Number(data.latency_ms || 0).toFixed(0)} ms</span>
        <span class="badge badge-info">${escapeHtml(data.model || "deterministic")}</span>
      </div>
      <p class="answer">${escapeHtml(data.answer)}</p>
      ${data.escalation?.created ? `<p class="fine">Escalated to a human · ticket <strong>${escapeHtml(data.escalation.ticket_id || "created")}</strong></p>` : ""}
      ${renderCitations(data.citations)}
      <div class="reply-actions">
        <span class="fine">Was this grounded and useful?</span>
        <button class="btn btn-quiet btn-small" data-feedback="up" type="button">Helpful</button>
        <button class="btn btn-quiet btn-small" data-feedback="down" type="button">Not helpful</button>
        <span class="fine" id="kb-feedback-note"></span>
      </div>`;
    $$("[data-feedback]", kbResult).forEach((button) => {
      button.addEventListener("click", () => sendKbFeedback(button.dataset.feedback, question, data));
    });
  }

  async function askKb(question) {
    $("#kb-question").value = question;
    kbResult.innerHTML = `<p class="placeholder"><span class="spinner"></span>Retrieving evidence and checking grounding…</p>`;
    try {
      const data = await api(bases.knowledge, "/v1/query", {
        method: "POST",
        body: JSON.stringify({ question, top_k: 6 }),
      });
      renderKbAnswer(question, data);
      loadKbStats();
      loadEscalations();
    } catch (error) {
      kbResult.innerHTML = `<p class="banner banner-warn">Query failed: ${escapeHtml(error.message)}</p>`;
    }
  }

  async function sendKbFeedback(rating, question, data) {
    try {
      await api(bases.knowledge, "/v1/feedback", {
        method: "POST",
        body: JSON.stringify({
          question,
          answer: data.answer,
          rating,
          citations: data.citations || [],
          request_id: data.request_id,
        }),
      });
      const note = $("#kb-feedback-note");
      if (note) note.textContent = "Feedback stored.";
    } catch (error) {
      const note = $("#kb-feedback-note");
      if (note) note.textContent = `Could not store: ${error.message}`;
    }
  }

  async function loadKbStats() {
    try {
      const stats = await api(bases.knowledge, "/v1/stats");
      const values = [stats.active_articles, stats.active_chunks, stats.active_images, pct(stats.answer_rate)];
      $$("#kb-stats dd").forEach((dd, index) => (dd.textContent = num(values[index])));
      $("#kb-model").textContent = state.health.knowledge?.llm || "deterministic";
    } catch {
      $$("#kb-stats dd").forEach((dd) => (dd.textContent = "—"));
    }
  }

  async function loadEscalations() {
    const box = $("#kb-escalations");
    try {
      const data = await api(bases.knowledge, "/v1/escalations?status=open");
      if (!data.escalations.length) {
        box.innerHTML = `<p class="placeholder">No open escalations.</p>`;
        return;
      }
      box.innerHTML = data.escalations
        .slice(0, 6)
        .map(
          (item) => `<div class="list-item">
            <p>${escapeHtml(item.question)}</p>
            <p class="fine">${escapeHtml(item.ticket_id || item.escalation_id)} · ${escapeHtml(shortDate(item.created_at))}</p>
          </div>`,
        )
        .join("");
    } catch (error) {
      box.innerHTML = `<p class="placeholder">${escapeHtml(error.message)}</p>`;
    }
  }

  $("#kb-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const question = $("#kb-question").value.trim();
    if (question) askKb(question);
  });
  $$("#kb-samples .chip").forEach((chip) => chip.addEventListener("click", () => askKb(chip.dataset.q)));
  $("#kb-refresh-escalations").addEventListener("click", loadEscalations);
  $("#kb-ingest").addEventListener("click", async () => {
    const button = $("#kb-ingest");
    button.disabled = true;
    button.textContent = "Ingesting…";
    try {
      const result = await api(bases.knowledge, "/v1/ingest", { method: "POST", body: JSON.stringify({ source: "fixtures" }) });
      button.textContent = `Ingested ${result.added + result.updated} articles`;
      loadKbStats();
    } catch (error) {
      button.textContent = `Ingest failed: ${error.message}`;
    } finally {
      setTimeout(() => {
        button.disabled = false;
        button.textContent = "Re-ingest help center";
      }, 2500);
    }
  });

  // ---------------------------------------------------------- task 2: inbox
  const inboxEmails = $("#inbox-emails");
  const inboxCase = $("#inbox-case");

  const caseForEmail = (emailId) =>
    state.cases
      .filter((item) => item.email?.id === emailId)
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];

  function renderEmailList() {
    const query = $("#inbox-search").value.trim().toLowerCase();
    const emails = state.emails.filter((email) => {
      if (!query) return true;
      const record = caseForEmail(email.id);
      return `${email.subject} ${email.from} ${record?.classification?.intent || ""}`.toLowerCase().includes(query);
    });
    $("#inbox-count").textContent = `${state.emails.length} messages`;
    if (!emails.length) {
      inboxEmails.innerHTML = `<p class="placeholder">No matching messages.</p>`;
      return;
    }
    inboxEmails.innerHTML = emails
      .map((email) => {
        const record = caseForEmail(email.id);
        const tags = record
          ? `<span class="badge badge-info">${escapeHtml(record.classification.intent)}</span>
             <span class="badge ${record.approved === true ? "badge-ok" : record.approved === false ? "badge-bad" : "badge-warn"}">${record.approved === true ? "approved" : record.approved === false ? "rejected" : "draft"}</span>`
          : "";
        return `<button type="button" class="email-item ${email.id === state.activeEmailId ? "is-active" : ""}" data-email="${escapeHtml(email.id)}">
          <span class="subject">${escapeHtml(email.subject)}</span>
          <span class="from">${escapeHtml(email.from)} · ${escapeHtml(shortDate(email.received_at))}</span>
          <span class="tags">${tags}</span>
        </button>`;
      })
      .join("");
    $$(".email-item", inboxEmails).forEach((button) =>
      button.addEventListener("click", () => selectEmail(button.dataset.email)),
    );
  }

  function renderEmailPreview(email) {
    const escaping = "";
    inboxCase.innerHTML = `
      <div class="case-top">
        <div>
          <h3>${escapeHtml(email.subject)}</h3>
          <p class="case-meta">${escapeHtml(email.from)} · ${escapeHtml(shortDate(email.received_at))}</p>
        </div>
        <button class="btn btn-primary" id="inbox-draft" type="button">Triage &amp; draft reply</button>
      </div>
      <div class="case-body">${escapeHtml(email.body)}</div>
      <p class="fine">No case yet. The agent will classify intent and safety flags, query Task 1 over HTTP, draft a grounded reply, and evaluate the send policy.</p>
      <span hidden>${escaping}</span>`;
    $("#inbox-draft").addEventListener("click", () => createCase(email.id));
  }

  function renderCase(record) {
    const email = record.email;
    const classification = record.classification;
    const knowledge = record.knowledge;
    const policy = record.policy;
    const flags = classification.safety_flags.length
      ? classification.safety_flags.map((flag) => `<span class="badge badge-bad">${escapeHtml(flag)}</span>`).join(" ")
      : `<span class="badge badge-ok">no safety flags</span>`;
    const citations = knowledge.citations?.length
      ? `<div class="citations">${knowledge.citations
          .slice(0, 3)
          .map(
            (citation) => `<div class="citation">
              <h4>${escapeHtml(citation.title)}</h4>
              <p class="citation-meta">${escapeHtml(citation.section || "")}</p>
              ${citation.quote ? `<blockquote>${escapeHtml(citation.quote)}</blockquote>` : ""}
            </div>`,
          )
          .join("")}</div>`
      : `<p class="fine">No citation available; the draft should ask for human input.</p>`;
    const feedbackBanner =
      record.approved === true
        ? `<div class="banner banner-safe"><strong>Approved by a human.</strong> ${record.edited ? "The reply was edited before approval — the edit is tracked." : "Sent unchanged (in this demo it is not actually transmitted)."}</div>`
        : record.approved === false
          ? `<div class="banner banner-warn"><strong>Rejected.</strong> ${escapeHtml(record.feedback_reason || "A human rejected this draft.")}</div>`
          : "";

    inboxCase.innerHTML = `
      <div class="case-top">
        <div>
          <h3>${escapeHtml(email.subject)}</h3>
          <p class="case-meta">${escapeHtml(email.from)} · ${escapeHtml(shortDate(email.received_at))} · case ${escapeHtml(record.case_id)}</p>
        </div>
        <div class="flag-row">
          <span class="badge badge-info">${escapeHtml(classification.intent)}</span>
          <span class="badge ${classification.urgency === "critical" ? "badge-bad" : classification.urgency === "high" ? "badge-warn" : ""}">${escapeHtml(classification.urgency)}</span>
          <span class="badge">confidence ${pct(classification.confidence)}</span>
        </div>
      </div>
      ${feedbackBanner}
      <div class="case-body">${escapeHtml(email.body)}</div>
      <div class="case-grid">
        <div class="kv">
          <h4>Classification</h4>
          <p>${escapeHtml(classification.intent)} · ${escapeHtml(classification.urgency)}</p>
          <p class="fine">${escapeHtml(classification.rationale)}</p>
          <div class="flag-row">${flags}</div>
        </div>
        <div class="kv">
          <h4>Knowledge grounding</h4>
          <p><span class="badge ${knowledge.status === "answered" ? "badge-ok" : "badge-warn"}">${escapeHtml(knowledge.status)}</span> confidence ${pct(knowledge.confidence)}</p>
          <p class="fine">${knowledge.escalation?.created ? `Escalated · ${escapeHtml(knowledge.escalation.ticket_id || "ticket created")}` : "No escalation created."}</p>
        </div>
      </div>
      <div class="kv">
        <h4>Send policy — auto-send ${policy.auto_send_eligible ? "eligible" : "blocked"}</h4>
        <p class="fine">Cohort <strong>${escapeHtml(policy.cohort)}</strong> · streak ${policy.unchanged_streak}/20 · reviews: ${escapeHtml(policy.required_reviews.join(", "))}</p>
        <ul class="fine">${policy.reasons.map((reason) => `<li>${escapeHtml(reason)}</li>`).join("")}</ul>
      </div>
      <div class="reply-label">
        <label class="field-label" for="cs-reply">Grounded draft — edit before approving</label>
        <button class="link-btn" id="cs-reset" type="button">Reset draft</button>
      </div>
      <textarea id="cs-reply" spellcheck="true">${escapeHtml(record.draft.body)}</textarea>
      <p class="fine">Draft model: ${escapeHtml(record.draft.model)} · citations: ${record.draft.citations.length}</p>
      ${citations}
      <div class="reply-actions">
        <input id="cs-reason" placeholder="Reason (required for rejection)" aria-label="Feedback reason" />
        <button class="btn btn-primary" id="cs-approve" type="button">Approve reply</button>
        <button class="btn btn-danger" id="cs-reject" type="button">Reject draft</button>
      </div>`;

    $("#cs-reset").addEventListener("click", () => {
      $("#cs-reply").value = record.draft.body;
    });
    $("#cs-approve").addEventListener("click", () => submitInboxFeedback(record.case_id, true));
    $("#cs-reject").addEventListener("click", () => submitInboxFeedback(record.case_id, false));
  }

  async function selectEmail(emailId) {
    state.activeEmailId = emailId;
    renderEmailList();
    const email = state.emails.find((item) => item.id === emailId);
    if (!email) return;
    const record = caseForEmail(emailId);
    if (record) renderCase(record);
    else renderEmailPreview(email);
  }

  async function createCase(emailId) {
    inboxCase.innerHTML = `<p class="placeholder"><span class="spinner"></span>Classifying, retrieving evidence and drafting a reply…</p>`;
    try {
      const record = await api(bases.inbox, "/api/cases", {
        method: "POST",
        body: JSON.stringify({ email_id: emailId }),
      });
      state.cases.unshift(record);
      state.activeEmailId = emailId;
      renderCase(record);
      renderEmailList();
      loadInboxMetrics();
      loadPolicy();
    } catch (error) {
      inboxCase.innerHTML = `<div class="banner banner-warn">Could not create a case: ${escapeHtml(error.message)}</div>`;
    }
  }

  async function submitInboxFeedback(caseId, approved) {
    const finalReply = $("#cs-reply").value;
    const reason = $("#cs-reason").value.trim();
    if (!approved && !reason) {
      $("#cs-reason").focus();
      return;
    }
    const buttons = $$("#inbox-case .btn");
    buttons.forEach((button) => (button.disabled = true));
    try {
      const updated = await api(bases.inbox, `/api/cases/${encodeURIComponent(caseId)}/feedback`, {
        method: "POST",
        body: JSON.stringify({ final_reply: finalReply, approved, reason: reason || null }),
      });
      const index = state.cases.findIndex((item) => item.case_id === caseId);
      if (index >= 0) state.cases[index] = updated;
      renderCase(updated);
      renderEmailList();
      loadInboxMetrics();
      loadPolicy();
    } catch (error) {
      inboxCase.insertAdjacentHTML("beforeend", `<div class="banner banner-warn">Feedback failed: ${escapeHtml(error.message)}</div>`);
    } finally {
      buttons.forEach((button) => (button.disabled = false));
    }
  }

  async function loadPolicy() {
    try {
      const policy = await api(bases.inbox, "/api/policy");
      const cohorts = policy.cohorts || [];
      const best = cohorts.reduce((max, item) => Math.max(max, item.unchanged_streak || 0), 0);
      const required = policy.required_streak || 20;
      $("#policy-state").textContent = policy.auto_send_enabled ? "Enabled by config" : "Disabled";
      $("#policy-state").className = `badge ${policy.auto_send_enabled ? "badge-ok" : "badge-warn"}`;
      $("#policy-summary").textContent = `Kill switch ${policy.kill_switch ? "engaged" : "released"} · ${cohorts.length} cohort${cohorts.length === 1 ? "" : "s"} · human review always required.`;
      $("#policy-progress").style.width = `${Math.min(100, (best / required) * 100)}%`;
      $("#policy-streak").textContent = `Best unchanged streak: ${best}/${required}. ${cohorts.length ? `Cohort: ${cohorts.reduce((a, b) => ((b.unchanged_streak || 0) > (a.unchanged_streak || 0) ? b : a)).cohort}` : "No approvals yet."}`;
      const toggle = $("#kill-switch");
      toggle.textContent = policy.kill_switch ? "Release kill switch (demo)" : "Engage kill switch (demo)";
      toggle.dataset.target = policy.kill_switch ? "false" : "true";
    } catch (error) {
      $("#policy-summary").textContent = `Policy unavailable: ${error.message}`;
    }
  }

  async function loadInboxMetrics() {
    try {
      const metrics = await api(bases.inbox, "/api/metrics");
      const values = [metrics.cases, metrics.approved, metrics.rejected, pct(metrics.edit_rate)];
      $$("#inbox-metrics dd").forEach((dd, index) => (dd.textContent = num(values[index])));
      const entries = Object.entries(metrics.by_intent || {}).sort((a, b) => b[1] - a[1]);
      const max = Math.max(1, ...entries.map(([, value]) => value));
      $("#inbox-intents").innerHTML = entries.length
        ? entries
            .slice(0, 6)
            .map(
              ([intent, value]) => `<div class="mini-bar">
                <span>${escapeHtml(intent)}</span>
                <span class="track"><span class="fill" style="width:${(value / max) * 100}%"></span></span>
                <span>${value}</span>
              </div>`,
            )
            .join("")
        : `<p class="fine">No cases yet.</p>`;
    } catch {
      /* metrics are non-critical */
    }
  }

  async function loadInbox() {
    try {
      const [emailData, caseData] = await Promise.all([
        api(bases.inbox, "/api/emails?limit=200"),
        api(bases.inbox, "/api/cases"),
      ]);
      state.emails = emailData.emails || [];
      state.cases = caseData.cases || [];
      renderEmailList();
      loadPolicy();
      loadInboxMetrics();
    } catch (error) {
      inboxEmails.innerHTML = `<p class="placeholder">${escapeHtml(error.message)}</p>`;
    }
  }

  $("#inbox-search").addEventListener("input", renderEmailList);
  $("#inbox-refresh").addEventListener("click", loadInbox);
  $("#kill-switch").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    const enabled = button.dataset.target === "true";
    button.disabled = true;
    try {
      await api(bases.inbox, "/api/policy/kill-switch", { method: "POST", body: JSON.stringify({ enabled }) });
      await loadPolicy();
    } catch (error) {
      $("#policy-summary").textContent = `Toggle failed: ${error.message}`;
    } finally {
      button.disabled = false;
    }
  });
  $("#inbox-batch").addEventListener("click", async () => {
    const button = $("#inbox-batch");
    const pending = state.emails.filter((email) => !caseForEmail(email.id)).slice(0, 5);
    if (!pending.length) {
      $("#inbox-safety").innerHTML = "<strong>All sample emails already have cases.</strong> Pick any email to review its draft.";
      return;
    }
    button.disabled = true;
    try {
      for (let index = 0; index < pending.length; index += 1) {
        button.textContent = `Triaging ${index + 1}/${pending.length}…`;
        const record = await api(bases.inbox, "/api/cases", {
          method: "POST",
          body: JSON.stringify({ email_id: pending[index].id }),
        });
        state.cases.unshift(record);
      }
      renderEmailList();
      loadInboxMetrics();
      loadPolicy();
      $("#inbox-safety").innerHTML = `<strong>${pending.length} cases drafted.</strong> Auto-send is still disabled — open a case and approve the reply yourself.`;
      selectEmail(pending[0].id);
    } catch (error) {
      $("#inbox-safety").innerHTML = `<strong>Batch stopped:</strong> ${escapeHtml(error.message)}`;
    } finally {
      button.disabled = false;
      button.textContent = "Triage 5 sample emails";
    }
  });

  // ------------------------------------------------------------ task 3: SOW
  const sowProject = $("#sow-project");

  function renderTranscripts() {
    const box = $("#sow-transcripts");
    if (!state.transcripts.length) {
      box.innerHTML = `<p class="placeholder">No transcripts found.</p>`;
      return;
    }
    box.innerHTML = state.transcripts
      .map(
        (item) => `<button type="button" class="transcript-item ${item.transcript_id === state.selectedTranscript ? "is-active" : ""}" data-transcript="${escapeHtml(item.transcript_id)}">
          <div class="name">${escapeHtml(item.name)}</div>
          <div class="fine">${num(item.chars)} chars · ${escapeHtml(item.source || "")}</div>
        </button>`,
      )
      .join("");
    $$(".transcript-item", box).forEach((button) =>
      button.addEventListener("click", () => {
        state.selectedTranscript = button.dataset.transcript;
        renderTranscripts();
      }),
    );
    const options = state.transcripts
      .map(
        (item) =>
          `<option value="${escapeHtml(item.transcript_id)}" ${item.transcript_id === state.followupId ? "selected" : ""}>${escapeHtml(item.name)}</option>`,
      )
      .join("");
    $("#sow-followup").innerHTML = options;
  }

  async function loadTranscripts() {
    try {
      const data = await api(bases.sow, "/v1/transcripts");
      state.transcripts = data.transcripts || [];
      const preferred =
        state.transcripts.find((item) => /directory|northwind/i.test(item.name))?.transcript_id ||
        state.transcripts[0]?.transcript_id ||
        null;
      state.selectedTranscript = state.selectedTranscript || preferred;
      state.followupId = state.transcripts.find((item) => /follow/i.test(item.name))?.transcript_id || state.transcripts[1]?.transcript_id;
      renderTranscripts();
    } catch (error) {
      $("#sow-transcripts").innerHTML = `<p class="placeholder">${escapeHtml(error.message)}</p>`;
    }
  }

  async function analyzeSelected() {
    if (!state.selectedTranscript) {
      sowProject.innerHTML = `<div class="banner banner-warn">Select a transcript first.</div>`;
      return;
    }
    sowProject.innerHTML = `<p class="placeholder"><span class="spinner"></span>Extracting scope, calling Task 1 for capability checks, estimating and drafting…</p>`;
    try {
      const project = await api(bases.sow, "/v1/analyze", {
        method: "POST",
        body: JSON.stringify({
          transcript_id: state.selectedTranscript,
          project_name: $("#sow-project-name").value.trim() || null,
        }),
      });
      state.project = project;
      state.diff = null;
      renderProject(project);
      $("#sow-apply").disabled = true;
      $("#sow-diff").innerHTML = `<p class="placeholder">Preview a follow-up transcript to see added, changed, removed and deferred scope.</p>`;
    } catch (error) {
      sowProject.innerHTML = `<div class="banner banner-warn">Analysis failed: ${escapeHtml(error.message)}</div>`;
    }
  }

  function renderProject(project) {
    const stateData = project.state || {};
    const estimate = project.estimate || {};
    const requirements = stateData.requirements || [];
    const lines = new Map((estimate.lines || []).map((line) => [line.requirement_id, line]));
    const approved = project.approval_status === "approved";

    const summary = [
      ["Requirements", requirements.length],
      ["Constraints", (stateData.constraints || []).length],
      ["Effort range", `${estimate.total_hours_low || 0}–${estimate.total_hours_high || 0} h`],
      ["Confidence", estimate.confidence || "—"],
      ["Contradictions", (stateData.contradictions || []).length],
    ]
      .map(
        ([label, value]) => `<div class="summary-card"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd></div>`,
      )
      .join("");

    const rows = requirements
      .map((requirement) => {
        const line = lines.get(requirement.id);
        const capability = requirement.capability || {};
        const capClass = `cap-${capability.status || "unknown"}`;
        const citation = capability.citations?.[0];
        const capCell = `${
          capability.status === "existing" && citation
            ? `<a href="${escapeHtml(safeUrl(citation.url) || "#")}" target="_blank" rel="noreferrer" title="${escapeHtml(citation.title || "")}">`
            : ""
        }<span class="cap ${capClass}">${escapeHtml(capability.status || "unknown")}</span>${
          capability.status === "existing" && citation ? "</a>" : ""
        }`;
        return `<tr>
          <td class="num">${escapeHtml(requirement.id)}</td>
          <td class="requirement-text">${escapeHtml(requirement.text)}
            ${requirement.removal ? `<span class="badge badge-bad">removal</span>` : ""}</td>
          <td>${escapeHtml(requirement.type || "")}</td>
          <td>${escapeHtml(requirement.priority || "")}</td>
          <td>${capCell}</td>
          <td class="num">${line ? `${line.hours_low}–${line.hours_high} h` : "—"}</td>
        </tr>`;
      })
      .join("");

    const panel = (title, items, render, empty) => {
      const list = items?.length
        ? `<ul>${items.map(render).join("")}</ul>`
        : `<p class="fine">${escapeHtml(empty)}</p>`;
      return `<div class="mini-panel"><h4>${escapeHtml(title)} <span class="badge">${items?.length || 0}</span></h4>${list}</div>`;
    };

    sowProject.innerHTML = `
      <div class="project-head">
        <div>
          <h3>${escapeHtml(project.name)}</h3>
          <p class="case-meta">${escapeHtml(project.project_id)} · baseline ${escapeHtml(project.baseline_transcript_id || "—")}</p>
        </div>
        <span class="badge ${approved ? "badge-ok" : "badge-warn"}">${approved ? `approved by ${escapeHtml(project.approved_by || "human")}` : "draft — approval required"}</span>
      </div>
      <div class="summary-cards">${summary}</div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>Requirement</th><th>Type</th><th>Priority</th><th>Capability</th><th>Estimate</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="6">No requirements extracted.</td></tr>`}</tbody>
        </table>
      </div>
      <p class="fine">Capability checks come from Task 1 over HTTP. “Existing” means configure the documented feature before proposing custom work; the citation is in the tooltip/link.</p>
      <div class="panel-grid">
        ${panel("Constraints", stateData.constraints, (item) => `<li>${escapeHtml(item.text)}</li>`, "None captured.")}
        ${panel("Decisions", stateData.decisions, (item) => `<li>${escapeHtml(item.text)}</li>`, "None captured.")}
        ${panel("Open questions", stateData.open_questions, (item) => `<li>${escapeHtml(item.text)}</li>`, "None captured.")}
        ${panel("Risks", stateData.risks, (item) => `<li>${escapeHtml(item.text)}</li>`, "None captured.")}
        ${panel(
          "Contradictions",
          stateData.contradictions,
          (item) => `<li>“${escapeHtml(item.text_a)}” vs “${escapeHtml(item.text_b)}” <span class="fine">${escapeHtml(item.note)}</span></li>`,
          "No contradictions detected.",
        )}
        ${panel(
          "Capability summary",
          Object.entries(stateData.capability_summary || {}).map(([key, value]) => ({ key, value })),
          (item) => `<li>${escapeHtml(item.key)}: <strong>${item.value}</strong></li>`,
          "No capability data.",
        )}
      </div>
      <div class="approval-bar">
        <input id="sow-approved-by" placeholder="Approver name" value="${escapeHtml(project.approved_by || "")}" ${approved ? "disabled" : ""} />
        <button class="btn btn-primary" id="sow-approve" type="button" ${approved ? "disabled" : ""}>Approve proposal</button>
        <button class="btn btn-quiet" id="sow-export" type="button" ${approved ? "" : "disabled"}>Load approved markdown</button>
        <span class="fine" id="sow-approval-note">${approved ? "Approval recorded. Export shows the human-approved version." : "A human must approve before the proposal can be exported."}</span>
      </div>
      <details>
        <summary>Draft proposal preview</summary>
        <pre class="proposal">${escapeHtml(project.proposal_md || "")}</pre>
      </details>`;

    $("#sow-approve").addEventListener("click", async () => {
      const approvedBy = $("#sow-approved-by").value.trim();
      if (approvedBy.length < 2) {
        $("#sow-approved-by").focus();
        return;
      }
      try {
        const updated = await api(bases.sow, `/v1/projects/${encodeURIComponent(project.project_id)}/approve`, {
          method: "POST",
          body: JSON.stringify({ approved_by: approvedBy }),
        });
        state.project = updated;
        renderProject(updated);
      } catch (error) {
        $("#sow-approval-note").textContent = `Approval failed: ${error.message}`;
      }
    });
    $("#sow-export").addEventListener("click", async () => {
      try {
        const payload = await api(bases.sow, `/v1/projects/${encodeURIComponent(project.project_id)}/proposal?require_approval=true`);
        const details = $("details");
        details.open = true;
        $(".proposal").textContent = payload.markdown;
        $("#sow-approval-note").textContent = "Loaded the approved markdown below. Copy it into the client email or document.";
      } catch (error) {
        $("#sow-approval-note").textContent = `Export blocked: ${error.message}`;
      }
    });
  }

  function renderDiff(diff) {
    const labels = {
      added: "added",
      changed: "changed",
      removed: "removed",
      unchanged: "unchanged",
      out_of_scope: "deferred",
    };
    const summary = diff.summary || {};
    const summaryPills = ["added", "changed", "removed", "out_of_scope", "unchanged"]
      .map((key) => `<span class="badge dt-${key}">${summary[key] || 0} ${labels[key]}</span>`)
      .join("");
    const rows = (diff.items || [])
      .filter((item) => item.change_type !== "unchanged" || item.followup)
      .map(
        (item) => `<tr>
          <td><span class="diff-type dt-${escapeHtml(item.change_type)}">${escapeHtml(labels[item.change_type] || item.change_type)}</span></td>
          <td>${item.baseline ? escapeHtml(item.baseline.text) : "<span class=\"muted\">—</span>"}</td>
          <td>${item.followup ? escapeHtml(item.followup.text) : "<span class=\"muted\">not restated</span>"}</td>
          <td class="num">${item.impact_hours > 0 ? "+" : ""}${item.impact_hours} h</td>
        </tr>`,
      )
      .join("");
    const constraints = (diff.constraint_changes || [])
      .filter((item) => item.change_type !== "unchanged" || item.followup)
      .map(
        (item, index) => `<tr>
          <td class="num">${index + 1}</td>
          <td>${item.baseline ? escapeHtml(item.baseline) : "—"}</td>
          <td>${item.followup ? escapeHtml(item.followup) : "not restated"}</td>
          <td>${escapeHtml(item.change_type)}</td>
        </tr>`,
      )
      .join("");

    $("#sow-diff").innerHTML = `
      <div class="diff-summary">${summaryPills}<span class="badge badge-info">estimate impact ${summary.estimate_impact_hours > 0 ? "+" : ""}${summary.estimate_impact_hours || 0} h</span></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Change</th><th>Baseline</th><th>Follow-up</th><th>Impact</th></tr></thead>
          <tbody>${rows || `<tr><td colspan="4">No requirement changes.</td></tr>`}</tbody>
        </table>
      </div>
      <h4 style="margin:14px 0 6px">Constraint changes</h4>
      <div class="table-wrap">
        <table>
          <thead><tr><th>#</th><th>Baseline</th><th>Follow-up</th><th>Status</th></tr></thead>
          <tbody>${constraints || `<tr><td colspan="4">No constraint changes.</td></tr>`}</tbody>
        </table>
      </div>
      <p class="fine">${diff.applied ? "Update applied to the project. Approval has been reset to draft." : "Preview only. Nothing changes until you apply the update."}</p>`;

    $("#sow-apply").disabled = Boolean(diff.applied);
  }

  async function previewDiff() {
    if (!state.project) {
      $("#sow-diff").innerHTML = `<p class="placeholder">Analyse a baseline project first.</p>`;
      return;
    }
    const transcriptId = $("#sow-followup").value;
    if (!transcriptId) {
      $("#sow-diff").innerHTML = `<p class="placeholder">No follow-up transcript available.</p>`;
      return;
    }
    if (transcriptId === state.project.baseline_transcript_id) {
      $("#sow-diff").innerHTML = `<div class="banner banner-warn">Choose a different transcript from the baseline.</div>`;
      return;
    }
    $("#sow-diff").innerHTML = `<p class="placeholder"><span class="spinner"></span>Comparing requirements and constraints…</p>`;
    try {
      const diff = await api(bases.sow, `/v1/projects/${encodeURIComponent(state.project.project_id)}/compare`, {
        method: "POST",
        body: JSON.stringify({ transcript_id: transcriptId, apply: false }),
      });
      state.diff = diff;
      renderDiff(diff);
    } catch (error) {
      $("#sow-diff").innerHTML = `<div class="banner banner-warn">Compare failed: ${escapeHtml(error.message)}</div>`;
    }
  }

  async function applyDiff() {
    if (!state.project || !state.diff) return;
    const transcriptId = $("#sow-followup").value;
    $("#sow-apply").disabled = true;
    $("#sow-diff").innerHTML = `<p class="placeholder"><span class="spinner"></span>Applying the reviewed change set and re-estimating…</p>`;
    try {
      const diff = await api(bases.sow, `/v1/projects/${encodeURIComponent(state.project.project_id)}/compare`, {
        method: "POST",
        body: JSON.stringify({ transcript_id: transcriptId, apply: true }),
      });
      const project = await api(bases.sow, `/v1/projects/${encodeURIComponent(state.project.project_id)}`);
      state.project = project;
      state.diff = diff;
      renderProject(project);
      renderDiff(diff);
    } catch (error) {
      $("#sow-diff").innerHTML = `<div class="banner banner-warn">Apply failed: ${escapeHtml(error.message)}</div>`;
    }
  }

  $("#sow-analyze").addEventListener("click", analyzeSelected);
  $("#sow-refresh").addEventListener("click", loadTranscripts);
  $("#sow-compare").addEventListener("click", previewDiff);
  $("#sow-apply").addEventListener("click", applyDiff);

  // --------------------------------------------------------------- startup
  checkHealth();
  loadKbStats();
  loadEscalations();
  loadInbox();
  loadTranscripts();

  window.setInterval(checkHealth, 30000);
})();
