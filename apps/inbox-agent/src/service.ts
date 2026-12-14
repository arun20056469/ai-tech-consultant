import { classifyEmail } from "./classifier";
import type { AppConfig } from "./config";
import { config as defaultConfig } from "./config";
import { buildKnowledgeQuestion, draftReply } from "./drafter";
import { fallbackKnowledgeResult } from "./knowledgeClient";
import { evaluatePolicy, policySummary, unchangedStreak } from "./policy";
import { loadEmails, Store } from "./store";
import type {
  EmailMessage,
  FeedbackEvent,
  InboxCase,
  KnowledgeClient,
  KnowledgeResult,
} from "./types";

export interface FeedbackInput {
  final_reply: string;
  approved: boolean;
  reason?: string | null;
}

function normalise(text: string): string {
  return text.replace(/\r\n/g, "\n").replace(/[ \t]+/g, " ").replace(/\n+/g, "\n").trim().toLowerCase();
}

function id(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

export class InboxService {
  private emails: EmailMessage[] = [];

  constructor(
    private readonly store: Store,
    private readonly knowledge: KnowledgeClient,
    private readonly appConfig: AppConfig = defaultConfig,
  ) {}

  async init(): Promise<void> {
    await this.store.init();
    this.emails = await loadEmails(this.appConfig.emailsFile);
  }

  listEmails(): EmailMessage[] {
    return [...this.emails];
  }

  getEmail(emailId: string): EmailMessage | undefined {
    return this.emails.find((email) => email.id === emailId);
  }

  async createCase(emailId: string): Promise<InboxCase> {
    const email = this.getEmail(emailId);
    if (!email) throw new Error(`unknown email: ${emailId}`);

    const classification = classifyEmail(email);
    let knowledge: KnowledgeResult;
    try {
      knowledge = await this.knowledge.query(buildKnowledgeQuestion(email));
    } catch {
      knowledge = fallbackKnowledgeResult(
        "The knowledge service is temporarily unavailable, so this email needs human review.",
      );
    }

    const draft = draftReply(email, classification, knowledge, this.appConfig);
    const policy = evaluatePolicy(
      classification,
      knowledge,
      this.store.snapshot().feedback,
      this.store.killSwitch,
      this.appConfig,
    );
    const now = new Date().toISOString();
    const record: InboxCase = {
      case_id: id("case"),
      email,
      classification,
      knowledge,
      draft,
      policy,
      final_reply: null,
      approved: null,
      edited: null,
      feedback_reason: null,
      created_at: now,
      updated_at: now,
    };
    await this.store.saveCase(record);
    return record;
  }

  listCases(): InboxCase[] {
    return [...this.store.snapshot().cases];
  }

  getCase(caseId: string): InboxCase | undefined {
    return this.store.snapshot().cases.find((item) => item.case_id === caseId);
  }

  async submitFeedback(caseId: string, input: FeedbackInput): Promise<InboxCase> {
    const record = this.getCase(caseId);
    if (!record) throw new Error(`unknown case: ${caseId}`);
    if (!input.final_reply.trim()) throw new Error("final_reply is required");

    const edited = normalise(record.draft.body) !== normalise(input.final_reply);
    const updated: InboxCase = {
      ...record,
      final_reply: input.final_reply,
      approved: input.approved,
      edited,
      feedback_reason: input.reason ?? null,
      updated_at: new Date().toISOString(),
    };
    await this.store.saveCase(updated);

    const event: FeedbackEvent = {
      feedback_id: id("fb"),
      case_id: record.case_id,
      cohort: record.policy.cohort,
      approved: input.approved,
      edited,
      reason: input.reason ?? null,
      created_at: new Date().toISOString(),
    };
    await this.store.saveFeedback(event);
    return updated;
  }

  getPolicy(): Record<string, unknown> {
    return policySummary(this.store.snapshot().feedback, this.store.killSwitch, this.appConfig);
  }

  async setKillSwitch(enabled: boolean): Promise<Record<string, unknown>> {
    await this.store.setKillSwitch(enabled);
    return this.getPolicy();
  }

  getMetrics(): Record<string, unknown> {
    const cases = this.store.snapshot().cases;
    const feedback = this.store.snapshot().feedback;
    const byIntent: Record<string, number> = {};
    const byStatus: Record<string, number> = {};
    for (const item of cases) {
      byIntent[item.classification.intent] = (byIntent[item.classification.intent] ?? 0) + 1;
      byStatus[item.knowledge.status] = (byStatus[item.knowledge.status] ?? 0) + 1;
    }
    const edited = feedback.filter((event) => event.edited).length;
    return {
      cases: cases.length,
      feedback_events: feedback.length,
      approved: feedback.filter((event) => event.approved).length,
      rejected: feedback.filter((event) => !event.approved).length,
      edited_replies: edited,
      edit_rate: feedback.length ? Number((edited / feedback.length).toFixed(3)) : 0,
      escalations: cases.filter((item) => item.knowledge.escalation.created).length,
      by_intent: byIntent,
      by_knowledge_status: byStatus,
      cohorts: this.store.snapshot().feedback.reduce<Record<string, number>>((acc, event) => {
        acc[event.cohort] = unchangedStreak(event.cohort, feedback);
        return acc;
      }, {}),
    };
  }

  classifyOnly(email: EmailMessage) {
    return classifyEmail(email);
  }
}
