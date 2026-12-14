import { describe, expect, it } from "vitest";

import { classifyEmail } from "../classifier";
import { config } from "../config";
import { evaluatePolicy, REQUIRED_STREAK, unchangedStreak } from "../policy";
import type { FeedbackEvent, KnowledgeResult } from "../types";

const knowledge: KnowledgeResult = {
  answer: "Ground answer",
  status: "answered",
  confidence: 0.9,
  citations: [],
  escalation: { created: false, ticket_id: null },
  request_id: "req",
};

function event(cohort: string, approved = true, edited = false): FeedbackEvent {
  return {
    feedback_id: `fb-${Math.random()}`,
    case_id: "case",
    cohort,
    approved,
    edited,
    reason: null,
    created_at: new Date().toISOString(),
  };
}

const alwaysOn = { ...config, autoSendEnabled: true };

describe("auto-send policy", () => {
  it("never auto-sends by default, even with a long streak", () => {
    const classification = classifyEmail({
      id: "1",
      from: "a@b.com",
      subject: "How do I import a CSV?",
      body: "Please explain.",
      received_at: "",
    });
    const cohort = "how_to:standard";
    const feedback = Array.from({ length: REQUIRED_STREAK }, () => event(cohort));
    const decision = evaluatePolicy(classification, knowledge, feedback, false, config);
    expect(decision.auto_send_eligible).toBe(false);
    expect(decision.reasons.join(" ")).toContain("disabled by configuration");
  });

  it("becomes eligible only after 20 consecutive unchanged approvals", () => {
    const classification = classifyEmail({
      id: "1",
      from: "a@b.com",
      subject: "How do I import a CSV?",
      body: "Please explain.",
      received_at: "",
    });
    const cohort = "how_to:standard";
    const nineteen = Array.from({ length: REQUIRED_STREAK - 1 }, () => event(cohort));
    expect(evaluatePolicy(classification, knowledge, nineteen, false, alwaysOn).auto_send_eligible).toBe(false);

    const twenty = [...nineteen, event(cohort)];
    const decision = evaluatePolicy(classification, knowledge, twenty, false, alwaysOn);
    expect(decision.unchanged_streak).toBe(REQUIRED_STREAK);
    expect(decision.auto_send_eligible).toBe(true);
  });

  it("resets the streak when a human edits a draft", () => {
    const cohort = "how_to:standard";
    const feedback = [
      ...Array.from({ length: 5 }, () => event(cohort)),
      event(cohort, true, true),
      ...Array.from({ length: 3 }, () => event(cohort)),
    ];
    expect(unchangedStreak(cohort, feedback)).toBe(3);
  });

  it("blocks sensitive cohorts regardless of streak", () => {
    const classification = classifyEmail({
      id: "1",
      from: "a@b.com",
      subject: "Refund request",
      body: "I want my money back.",
      received_at: "",
    });
    const feedback = Array.from({ length: 30 }, () => event("refund:sensitive"));
    const decision = evaluatePolicy(classification, knowledge, feedback, false, alwaysOn);
    expect(decision.auto_send_eligible).toBe(false);
    expect(decision.required_reviews).toContain("specialist_review");
  });

  it("honours the kill switch", () => {
    const classification = classifyEmail({
      id: "1",
      from: "a@b.com",
      subject: "How do I import a CSV?",
      body: "Please explain.",
      received_at: "",
    });
    const feedback = Array.from({ length: 25 }, () => event("how_to:standard"));
    const decision = evaluatePolicy(classification, knowledge, feedback, true, alwaysOn);
    expect(decision.auto_send_eligible).toBe(false);
    expect(decision.reasons.join(" ")).toContain("kill switch");
  });
});
