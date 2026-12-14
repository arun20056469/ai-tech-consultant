/** Shared domain types for the Inbox Agent. */

export type Intent =
  | "how_to"
  | "bug"
  | "billing"
  | "refund"
  | "complaint"
  | "quote"
  | "follow_up"
  | "account"
  | "security"
  | "legal"
  | "other";

export type Urgency = "low" | "normal" | "high" | "critical";

export type SafetyFlag =
  | "refund_request"
  | "legal_risk"
  | "security_incident"
  | "privacy_request"
  | "prompt_injection"
  | "complaint"
  | "pricing_commitment";

export interface EmailMessage {
  id: string;
  from: string;
  subject: string;
  body: string;
  received_at: string;
  thread_id?: string;
}

export interface Classification {
  intent: Intent;
  urgency: Urgency;
  safety_flags: SafetyFlag[];
  confidence: number;
  rationale: string;
}

export interface KnowledgeCitation {
  article_id: string;
  title: string;
  url: string;
  section: string;
  quote: string;
  image_refs: string[];
}

export interface KnowledgeResult {
  answer: string;
  status: "answered" | "needs_human" | "no_evidence";
  confidence: number;
  citations: KnowledgeCitation[];
  escalation: { created: boolean; ticket_id: string | null };
  request_id: string;
}

export interface KnowledgeClient {
  query(question: string, topK?: number): Promise<KnowledgeResult>;
}

export interface Draft {
  draft_id: string;
  subject: string;
  body: string;
  citations: KnowledgeCitation[];
  knowledge_status: KnowledgeResult["status"];
  confidence: number;
  model: string;
  created_at: string;
}

export interface PolicyDecision {
  cohort: string;
  auto_send_eligible: boolean;
  auto_send_enabled: boolean;
  unchanged_streak: number;
  required_reviews: string[];
  reasons: string[];
  checked_at: string;
}

export interface InboxCase {
  case_id: string;
  email: EmailMessage;
  classification: Classification;
  knowledge: KnowledgeResult;
  draft: Draft;
  policy: PolicyDecision;
  final_reply: string | null;
  approved: boolean | null;
  edited: boolean | null;
  feedback_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface FeedbackEvent {
  feedback_id: string;
  case_id: string;
  cohort: string;
  approved: boolean;
  edited: boolean;
  reason: string | null;
  created_at: string;
}

export interface PersistedState {
  cases: InboxCase[];
  feedback: FeedbackEvent[];
  kill_switch: boolean;
}
