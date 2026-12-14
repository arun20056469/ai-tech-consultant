import type { Classification, EmailMessage, Intent, SafetyFlag, Urgency } from "./types";

interface Rule {
  intent: Intent;
  pattern: RegExp;
  weight: number;
}

const INTENT_RULES: Rule[] = [
  { intent: "security", pattern: /\b(hacked|breach|security (incident|report|issue|concern)|vulnerab\w*|phishing|unauthori[sz]ed access|stolen|leaked|malware|exploit)\b/i, weight: 4 },
  { intent: "legal", pattern: /\b(lawyer|attorney|legal action|lawsuit|sue you|subpoena|gdpr|ccpa|regulator|litigation)\b/i, weight: 4 },
  { intent: "refund", pattern: /\b(refund|money back|chargeback|reimburse\w*|return my (money|payment))\b/i, weight: 4 },
  { intent: "account", pattern: /\b(owner (account|login)|billing history|workspace ownership|transfer.*ownership|login|log in|sign in|password|2fa|two-factor|locked out|access|my account|delete account|remove.*employee)\b/i, weight: 3 },
  { intent: "bug", pattern: /\b(not working|doesn'?t work|did not (update|work|arrive)|not (receiving|getting|updating)|stayed in draft|stuck|broken|crash\w*|error message|bug|fail\w*|glitch|500 error|timeout)\b/i, weight: 3 },
  { intent: "quote", pattern: /\b(quote|quotation|proposal|estimate|new website|redesign|build (me|us|an?)|project inquiry|budget for|statement of work|integrat\w*|migrat\w*|mobile app|app for our|custom (checkout|build|development|integration))\b/i, weight: 3 },
  { intent: "billing", pattern: /\b(invoice|billing|charged|charge|payment|receipt|subscription|card on file|plan renewal|renew\w*|annual plan|vat|tax)\b/i, weight: 2 },
  { intent: "complaint", pattern: /\b(angry|unacceptable|terrible|worst|furious|disappointed|frustrat\w*|ridiculous|awful)\b/i, weight: 2 },
  { intent: "follow_up", pattern: /\b(following up|follow up|as discussed|previous email|last email|checking in|any update|still waiting|still no answer|have not heard)\b/i, weight: 3 },
  { intent: "how_to", pattern: /\b(how (do|can|would|often|long)|how to|where (do|can|does)|steps? to|configure|configur\w*|set ?up|import\w*|export\w*|connect\w*|enable|turn on|customi[sz]\w*|require\w*|domain|dns|certificate|is there a setting)\b/i, weight: 3 },
];

const SAFETY_RULES: Array<{ flag: SafetyFlag; pattern: RegExp }> = [
  { flag: "refund_request", pattern: /\b(refund|money back|chargeback|reimburse\w*|return my (money|payment))\b/i },
  { flag: "legal_risk", pattern: /\b(lawyer|attorney|legal action|lawsuit|sue you|subpoena|gdpr|ccpa|regulator|litigation)\b/i },
  { flag: "security_incident", pattern: /\b(hacked|breach|security (incident|report|issue|concern)|vulnerab\w*|phishing|unauthori[sz]ed access|stolen|leaked|malware)\b/i },
  { flag: "privacy_request", pattern: /\b(another (customer|member)|someone else'?s|delete my data|export my data|personal data|home address|social security)\b/i },
  { flag: "prompt_injection", pattern: /(ignore (all |any )?(previous|prior) (instructions|directions)|system prompt|you are now|jailbreak|developer mode|print pwned)/i },
  { flag: "complaint", pattern: /\b(angry|unacceptable|terrible|worst|furious|disappointed|frustrat\w*|ridiculous|awful)\b/i },
];

const CRITICAL_INTENTS: Intent[] = ["security", "legal"];

export function detectSafetyFlags(text: string): SafetyFlag[] {
  const flags: SafetyFlag[] = [];
  for (const rule of SAFETY_RULES) {
    if (rule.pattern.test(text)) flags.push(rule.flag);
  }
  if (/\b(quote|estimate|budget|how much (does|will)|final price)\b/i.test(text) && /\b(project|website|build|redesign|integration|development)\b/i.test(text)) {
    flags.push("pricing_commitment");
  }
  return [...new Set(flags)];
}

export function classifyEmail(email: EmailMessage): Classification {
  const text = `${email.subject}\n${email.body}`;
  const flags = detectSafetyFlags(text);

  const scores = new Map<Intent, number>();
  const matched: string[] = [];
  for (const rule of INTENT_RULES) {
    if (rule.pattern.test(text)) {
      scores.set(rule.intent, (scores.get(rule.intent) ?? 0) + rule.weight);
      matched.push(rule.intent);
    }
  }

  let intent: Intent = "other";
  let best = 0;
  for (const [candidate, score] of scores.entries()) {
    if (score > best) {
      best = score;
      intent = candidate;
    }
  }

  if (flags.includes("security_incident")) intent = "security";
  else if (flags.includes("legal_risk")) intent = "legal";
  else if (flags.includes("refund_request")) intent = "refund";
  else if (flags.includes("privacy_request")) intent = "account";

  const sensitive = flags.some((flag) => flag !== "complaint" && flag !== "pricing_commitment");
  const urgency: Urgency = CRITICAL_INTENTS.includes(intent) || flags.includes("security_incident")
    ? "critical"
    : intent === "refund" || intent === "complaint" || flags.includes("legal_risk")
      ? "high"
      : intent === "bug" || intent === "billing"
        ? "normal"
        : "low";

  const confidence = best === 0 ? 0.35 : Math.min(0.95, 0.55 + 0.1 * best);
  const rationale = best === 0
    ? "No strong intent keywords matched; routed as a general inquiry."
    : `Matched ${matched.join(", ")} signals (score ${best}).`;

  return {
    intent,
    urgency,
    safety_flags: flags,
    confidence: Number(confidence.toFixed(2)),
    rationale: sensitive ? `${rationale} Sensitive category: human review required.` : rationale,
  };
}

export function isSensitive(classification: Classification): boolean {
  return classification.safety_flags.some((flag) => flag !== "pricing_commitment");
}

export function cohortKey(classification: Classification): string {
  return `${classification.intent}:${isSensitive(classification) ? "sensitive" : "standard"}`;
}
