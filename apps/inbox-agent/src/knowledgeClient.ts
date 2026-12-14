import { config } from "./config";
import type { KnowledgeClient, KnowledgeResult } from "./types";

/** HTTP client for Task 1. The only way this service is allowed to know facts. */
export class HttpKnowledgeClient implements KnowledgeClient {
  constructor(
    private readonly baseUrl: string = config.knowledgeBaseUrl,
    private readonly apiKey: string = config.knowledgeApiKey,
    private readonly timeoutMs: number = config.requestTimeoutMs,
  ) {}

  async query(question: string, topK = 4): Promise<KnowledgeResult> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const response = await fetch(`${this.baseUrl}/v1/query`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          ...(this.apiKey ? { "x-api-key": this.apiKey } : {}),
        },
        body: JSON.stringify({ question, top_k: topK }),
        signal: controller.signal,
      });
      if (!response.ok) {
        throw new Error(`knowledge API ${response.status}`);
      }
      return (await response.json()) as KnowledgeResult;
    } finally {
      clearTimeout(timer);
    }
  }
}

export function fallbackKnowledgeResult(message: string): KnowledgeResult {
  return {
    answer: message,
    status: "needs_human",
    confidence: 0,
    citations: [],
    escalation: { created: false, ticket_id: null },
    request_id: "unavailable",
  };
}
