import path from "node:path";

function booleanEnv(name: string, fallback: boolean): boolean {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  return ["1", "true", "yes", "on"].includes(raw.toLowerCase());
}

export const config = {
  port: Number(process.env.PORT ?? 3001),
  knowledgeBaseUrl: process.env.KNOWLEDGE_API_BASE_URL ?? "http://localhost:8000",
  knowledgeApiKey: process.env.KNOWLEDGE_API_KEY ?? "",
  companyName: process.env.COMPANY_NAME ?? "BrightLaunch Support",
  agentName: process.env.AGENT_NAME ?? "The BrightLaunch Team",
  autoSendEnabled: booleanEnv("AUTO_SEND_ENABLED", false),
  dataFile: process.env.INBOX_DATA_FILE ?? path.join(process.cwd(), "data", "inbox.json"),
  emailsFile: process.env.EMAILS_FILE ?? path.join(process.cwd(), "..", "..", "shared", "fixtures", "emails.json"),
  anthropicApiKey: process.env.ANTHROPIC_API_KEY ?? "",
  anthropicModel: process.env.ANTHROPIC_MODEL ?? "claude-sonnet-4-5",
  llmEnabled: booleanEnv("LLM_ENABLED", true),
  requestTimeoutMs: Number(process.env.REQUEST_TIMEOUT_MS ?? 15000),
} as const;

export type AppConfig = typeof config;
