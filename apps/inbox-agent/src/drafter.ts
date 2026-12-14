import type { AppConfig } from "./config";
import { config as defaultConfig } from "./config";
import { isSensitive } from "./classifier";
import type { Classification, Draft, EmailMessage, KnowledgeResult } from "./types";

export function customerFirstName(from: string): string {
  const match = /^\s*"?([A-Za-z][A-Za-z'.-]*)";?\s*</.exec(from);
  if (match?.[1]) return match[1];
  const local = from.split("@")[0] ?? "";
  const cleaned = local.replace(/[._-]+/g, " ").trim().split(/\s+/)[0] ?? "";
  if (!cleaned) return "there";
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1).toLowerCase();
}

export function buildKnowledgeQuestion(email: EmailMessage): string {
  const body = email.body
    .split(/\n+/)
    .filter((line) => line.trim().length > 0)
    .filter((line) => !/^(hi|hello|hey|dear)\b/i.test(line.trim()))
    .filter((line) => !/^(thanks|thank you|best|regards|sincerely)[,!.]?$/i.test(line.trim()))
    .join(" ")
    .replace(/\s+/g, " ")
    .trim();
  // Retrieve on the most specific question, not the whole message. Long bodies
  // bury the useful terms and make a well-documented answer look uncertain.
  const sentences = body.split(/(?<=[.!?])\s+/).map((sentence) => sentence.trim()).filter(Boolean);
  const focus = sentences.find((sentence) => sentence.includes("?")) ?? sentences[0] ?? "";
  const question = `${email.subject}. ${focus}`.trim();
  return question.slice(0, 600);
}

function subjectLine(email: EmailMessage): string {
  return /^re:/i.test(email.subject) ? email.subject : `Re: ${email.subject}`;
}

function sensitiveReply(classification: Classification, email: EmailMessage): string {
  const name = customerFirstName(email.from);
  const flags = classification.safety_flags;

  if (flags.includes("security_incident")) {
    return `Hi ${name},\n\nThank you for reporting this. I have flagged it to our security team as a priority.\n\nPlease do not send passwords, API keys, one-time codes, or full card numbers by email. If you have already shared a credential, rotate it now.\n\nWe will contact you shortly with next steps.\n\nBest,\n${defaultConfig.agentName}`;
  }
  if (flags.includes("legal_risk")) {
    return `Hi ${name},\n\nThank you for your message. I have forwarded it to our legal team for review. They will respond directly.\n\nBest,\n${defaultConfig.agentName}`;
  }
  if (flags.includes("refund_request")) {
    return `Hi ${name},\n\nI'm sorry for the trouble. I am not able to confirm whether your account qualifies for a refund by email, so I have passed this to our billing team for review.\n\nThey will check your plan and payment history and reply within one business day. Please do not send card numbers by email.\n\nBest,\n${defaultConfig.agentName}`;
  }
  if (flags.includes("privacy_request")) {
    return `Hi ${name},\n\nI can't access or change account data without verifying the account owner, so I have routed this to our privacy team.\n\nThey will contact you using the verified email address on the account.\n\nBest,\n${defaultConfig.agentName}`;
  }
  if (classification.intent === "complaint") {
    return `Hi ${name},\n\nThank you for telling us plainly what went wrong. I'm sorry this has been frustrating, and I have escalated your case to a senior support specialist.\n\nWe will review the details and respond within one business day.\n\nBest,\n${defaultConfig.agentName}`;
  }
  if (classification.intent === "quote") {
    return `Hi ${name},\n\nThanks for the details about the project. A consultant will review the scope and send a written proposal with estimates and assumptions.\n\nWe do not confirm pricing or delivery dates before that review, so I won't guess at a number here.\n\nBest,\n${defaultConfig.agentName}`;
  }
  return `Hi ${name},\n\nThanks for reaching out. I've asked a specialist to review your question so we can give you an accurate answer rather than a guess.\n\nWe will follow up shortly.\n\nBest,\n${defaultConfig.agentName}`;
}

export function draftReply(
  email: EmailMessage,
  classification: Classification,
  knowledge: KnowledgeResult,
  appConfig: AppConfig = defaultConfig,
): Draft {
  const name = customerFirstName(email.from);
  const createdAt = new Date().toISOString();

  if (isSensitive(classification) || classification.intent === "complaint" || classification.intent === "quote") {
    return {
      draft_id: `draft_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      subject: subjectLine(email),
      body: sensitiveReply(classification, email),
      citations: knowledge.citations,
      knowledge_status: knowledge.status,
      confidence: 0,
      model: "policy-template",
      created_at: createdAt,
    };
  }

  if (knowledge.status !== "answered" || !knowledge.answer) {
    return {
      draft_id: `draft_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      subject: subjectLine(email),
      body: sensitiveReply(classification, email),
      citations: [],
      knowledge_status: knowledge.status,
      confidence: knowledge.confidence,
      model: "policy-template",
      created_at: createdAt,
    };
  }

  const article = knowledge.citations[0];
  const reference = article ? `\n\nHelpful article: ${article.title}\n${article.url}` : "";
  const answer = knowledge.answer.replace(/^According to the help center article .*?: /s, "");
  const body = `Hi ${name},\n\nThanks for reaching out. Here is what our help center says:\n\n${answer}${reference}\n\nIf that does not solve it, reply to this email and we will take a look.\n\nBest,\n${appConfig.agentName}`;

  return {
    draft_id: `draft_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    subject: subjectLine(email),
    body,
    citations: knowledge.citations,
    knowledge_status: knowledge.status,
    confidence: knowledge.confidence,
    model: "grounded-template",
    created_at: createdAt,
  };
}
