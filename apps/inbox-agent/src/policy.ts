import { cohortKey, isSensitive } from "./classifier";
import type { AppConfig } from "./config";
import { config as defaultConfig } from "./config";
import type {
  Classification,
  FeedbackEvent,
  KnowledgeResult,
  PolicyDecision,
} from "./types";

export const REQUIRED_STREAK = 20;

export function unchangedStreak(cohort: string, feedback: FeedbackEvent[]): number {
  let streak = 0;
  for (let index = feedback.length - 1; index >= 0; index -= 1) {
    const event = feedback[index];
    if (!event || event.cohort !== cohort) continue;
    if (event.approved && !event.edited) {
      streak += 1;
    } else {
      break;
    }
  }
  return streak;
}

export function evaluatePolicy(
  classification: Classification,
  knowledge: KnowledgeResult,
  feedback: FeedbackEvent[],
  killSwitch: boolean,
  appConfig: AppConfig = defaultConfig,
): PolicyDecision {
  const cohort = cohortKey(classification);
  const streak = unchangedStreak(cohort, feedback);
  const sensitive = isSensitive(classification);
  const reasons: string[] = [];
  const requiredReviews = ["human_review"];

  if (!appConfig.autoSendEnabled) reasons.push("auto-send is disabled by configuration");
  if (killSwitch) reasons.push("kill switch is engaged");
  if (sensitive) {
    reasons.push(`sensitive category (${classification.safety_flags.join(", ")})`);
    requiredReviews.push("specialist_review");
  }
  if (classification.safety_flags.includes("prompt_injection")) {
    reasons.push("possible prompt injection in the email");
    requiredReviews.push("security_review");
  }
  if (knowledge.status !== "answered") {
    reasons.push(`knowledge status is ${knowledge.status}`);
  }
  if (knowledge.confidence < 0.6) {
    reasons.push(`knowledge confidence ${knowledge.confidence.toFixed(2)} is below 0.60`);
  }
  if (streak < REQUIRED_STREAK) {
    reasons.push(`cohort ${cohort} has ${streak}/${REQUIRED_STREAK} consecutive unchanged approvals`);
  }

  const eligible =
    appConfig.autoSendEnabled &&
    !killSwitch &&
    !sensitive &&
    knowledge.status === "answered" &&
    knowledge.confidence >= 0.6 &&
    streak >= REQUIRED_STREAK;

  if (eligible) reasons.push("all gates passed; auto-send may be enabled for this cohort by a human");

  return {
    cohort,
    auto_send_eligible: eligible,
    auto_send_enabled: false,
    unchanged_streak: streak,
    required_reviews: [...new Set(requiredReviews)],
    reasons,
    checked_at: new Date().toISOString(),
  };
}

export function policySummary(
  feedback: FeedbackEvent[],
  killSwitch: boolean,
  appConfig: AppConfig = defaultConfig,
): Record<string, unknown> {
  const cohorts = new Map<string, { approvals: number; rejections: number; edits: number }>();
  for (const event of feedback) {
    const entry = cohorts.get(event.cohort) ?? { approvals: 0, rejections: 0, edits: 0 };
    if (event.approved) entry.approvals += 1;
    else entry.rejections += 1;
    if (event.edited) entry.edits += 1;
    cohorts.set(event.cohort, entry);
  }
  return {
    auto_send_enabled: appConfig.autoSendEnabled,
    kill_switch: killSwitch,
    required_streak: REQUIRED_STREAK,
    human_review_required_by_default: true,
    cohorts: [...cohorts.entries()].map(([cohort, stats]) => ({
      cohort,
      ...stats,
      unchanged_streak: unchangedStreak(cohort, feedback),
      eligible: false,
    })),
  };
}
