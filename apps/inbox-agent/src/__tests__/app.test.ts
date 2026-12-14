import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

import request from "supertest";
import { beforeEach, describe, expect, it } from "vitest";

import { createApp } from "../app";
import { config } from "../config";
import { InboxService } from "../service";
import { Store } from "../store";
import type { KnowledgeClient, KnowledgeResult } from "../types";

const answered: KnowledgeResult = {
  answer: "Use Settings > Domains to add a custom domain.",
  status: "answered",
  confidence: 0.88,
  citations: [
    {
      article_id: "art_domain",
      title: "Connect a custom domain",
      url: "https://help.example/articles/custom-domains",
      section: "Add the domain",
      quote: "Open Settings > Domains.",
      image_refs: [],
    },
  ],
  escalation: { created: false, ticket_id: null },
  request_id: "req_domain",
};

const fakeKnowledge: KnowledgeClient = { query: async () => answered };

async function build() {
  const dir = await mkdtemp(path.join(tmpdir(), "inbox-api-"));
  const service = new InboxService(new Store(path.join(dir, "inbox.json")), fakeKnowledge, {
    ...config,
    emailsFile: path.join(process.cwd(), "..", "..", "shared", "fixtures", "emails.json"),
  });
  await service.init();
  return createApp(service);
}

describe("Inbox API", () => {
  let app: ReturnType<typeof createApp>;

  beforeEach(async () => {
    app = await build();
  });

  it("serves health", async () => {
    const response = await request(app).get("/health");
    expect(response.status).toBe(200);
    expect(response.body.status).toBe("ok");
  });

  it("lists the 50 fixtures", async () => {
    const response = await request(app).get("/api/emails");
    expect(response.status).toBe(200);
    expect(response.body.total).toBe(50);
  });

  it("creates a case, returns policy and stores feedback", async () => {
    const created = await request(app).post("/api/cases").send({ email_id: "E04" });
    expect(created.status).toBe(201);
    const record = created.body;
    expect(record.draft.body).toContain("Settings > Domains");
    expect(record.policy.auto_send_eligible).toBe(false);

    const feedback = await request(app)
      .post(`/api/cases/${record.case_id}/feedback`)
      .send({ final_reply: record.draft.body, approved: true });
    expect(feedback.status).toBe(200);
    expect(feedback.body.edited).toBe(false);

    const metrics = await request(app).get("/api/metrics");
    expect(metrics.body.approved).toBe(1);
    expect(metrics.body.edited_replies).toBe(0);
  });

  it("rejects unknown emails with 404", async () => {
    const response = await request(app).post("/api/cases").send({ email_id: "NOPE" });
    expect(response.status).toBe(404);
  });

  it("validates the request body", async () => {
    const response = await request(app).post("/api/cases").send({});
    expect(response.status).toBe(400);
  });
});
