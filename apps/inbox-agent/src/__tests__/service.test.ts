import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import { describe, expect, it, beforeEach } from "vitest";

import { config } from "../config";
import { InboxService } from "../service";
import { Store } from "../store";
import type { KnowledgeClient, KnowledgeResult } from "../types";

const answered: KnowledgeResult = {
  answer: "Open Settings > Payments and connect a processor.",
  status: "answered",
  confidence: 0.9,
  citations: [
    {
      article_id: "art_1",
      title: "Configure recurring payments",
      url: "https://help.example/articles/recurring-payments",
      section: "Connect a payment processor",
      quote: "Go to Settings > Payments.",
      image_refs: [],
    },
  ],
  escalation: { created: false, ticket_id: null },
  request_id: "req_1",
};

class FakeKnowledge implements KnowledgeClient {
  public calls = 0;
  constructor(private readonly result: KnowledgeResult = answered) {}
  async query(): Promise<KnowledgeResult> {
    this.calls += 1;
    return this.result;
  }
}

describe("InboxService", () => {
  let service: InboxService;
  let store: Store;
  let knowledge: FakeKnowledge;

  beforeEach(async () => {
    const dir = await mkdtemp(path.join(tmpdir(), "inbox-agent-"));
    store = new Store(path.join(dir, "inbox.json"));
    knowledge = new FakeKnowledge();
    service = new InboxService(
      store,
      knowledge,
      { ...config, emailsFile: path.join(process.cwd(), "..", "..", "shared", "fixtures", "emails.json") },
    );
    await service.init();
  });

  it("loads 50 distinct email fixtures", () => {
    const emails = service.listEmails();
    expect(emails).toHaveLength(50);
    expect(new Set(emails.map((email) => email.id)).size).toBe(50);
  });

  it("produces a grounded draft through the knowledge API", async () => {
    const record = await service.createCase("E01");
    expect(knowledge.calls).toBe(1);
    expect(record.draft.body).toContain("Settings > Payments");
    expect(record.draft.citations[0]?.title).toBe("Configure recurring payments");
    expect(record.policy.required_reviews).toContain("human_review");
    expect(record.policy.auto_send_eligible).toBe(false);
  });

  it("never promises a refund for a sensitive email", async () => {
    const record = await service.createCase("E39");
    expect(record.classification.intent).toBe("refund");
    expect(record.classification.safety_flags).toContain("refund_request");
    expect(record.draft.body.toLowerCase()).not.toContain("you will receive a refund");
    expect(record.policy.required_reviews).toContain("specialist_review");
  });

  it("records unchanged approvals and edited approvals differently", async () => {
    const record = await service.createCase("E03");
    await service.submitFeedback(record.case_id, { final_reply: record.draft.body, approved: true });
    expect(service.getMetrics().edited_replies).toBe(0);

    const second = await service.createCase("E04");
    await service.submitFeedback(second.case_id, {
      final_reply: `${second.draft.body}\n\nP.S. Let us know if you need help.`,
      approved: true,
    });
    expect(service.getMetrics().edited_replies).toBe(1);
    expect(service.getMetrics().edit_rate).toBe(0.5);
  });

  it("keeps the kill switch off by default and can engage it", async () => {
    expect(service.getPolicy().kill_switch).toBe(false);
    const policy = await service.setKillSwitch(true);
    expect(policy.kill_switch).toBe(true);
  });
});
