import cors from "cors";
import express, { type NextFunction, type Request, type Response } from "express";
import { z } from "zod";

import { InboxService } from "./service";
import type { EmailMessage } from "./types";

const caseSchema = z.object({ email_id: z.string().min(1) });

const feedbackSchema = z.object({
  final_reply: z.string().min(1).max(50_000),
  approved: z.boolean(),
  reason: z.string().max(2_000).nullable().optional(),
});

const classifySchema = z.object({
  id: z.string().default("adhoc"),
  from: z.string().default("customer@example.com"),
  subject: z.string().min(1),
  body: z.string().min(1),
  received_at: z.string().optional(),
});

export function createApp(service: InboxService) {
  const app = express();
  app.use(cors());
  app.use(express.json({ limit: "1mb" }));

  app.get("/health", (_req, res) => {
    res.json({ status: "ok", service: "inbox-agent", version: "1.0.0" });
  });

  app.get("/api/emails", (req, res) => {
    const limit = Math.min(Number(req.query.limit ?? 100), 200);
    const emails = service.listEmails();
    res.json({ emails: emails.slice(0, limit), total: emails.length });
  });

  app.get("/api/emails/:id", (req, res) => {
    const email = service.getEmail(req.params.id);
    if (!email) return res.status(404).json({ error: "email_not_found" });
    return res.json(email);
  });

  app.post("/api/cases", async (req, res, next) => {
    try {
      const parsed = caseSchema.safeParse(req.body);
      if (!parsed.success) return res.status(400).json({ error: "invalid_request", details: parsed.error.flatten() });
      const record = await service.createCase(parsed.data.email_id);
      return res.status(201).json(record);
    } catch (error) {
      return next(error);
    }
  });

  app.get("/api/cases", (_req, res) => {
    res.json({ cases: service.listCases() });
  });

  app.get("/api/cases/:id", (req, res) => {
    const record = service.getCase(req.params.id);
    if (!record) return res.status(404).json({ error: "case_not_found" });
    return res.json(record);
  });

  app.post("/api/cases/:id/feedback", async (req, res, next) => {
    try {
      const parsed = feedbackSchema.safeParse(req.body);
      if (!parsed.success) return res.status(400).json({ error: "invalid_request", details: parsed.error.flatten() });
      const updated = await service.submitFeedback(req.params.id, parsed.data);
      return res.json(updated);
    } catch (error) {
      return next(error);
    }
  });

  app.post("/api/classify", (req, res) => {
    const parsed = classifySchema.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: "invalid_request", details: parsed.error.flatten() });
    const email: EmailMessage = {
      id: parsed.data.id,
      from: parsed.data.from,
      subject: parsed.data.subject,
      body: parsed.data.body,
      received_at: parsed.data.received_at ?? new Date().toISOString(),
    };
    return res.json(service.classifyOnly(email));
  });

  app.get("/api/policy", (_req, res) => {
    res.json(service.getPolicy());
  });

  app.post("/api/policy/kill-switch", async (req, res, next) => {
    try {
      const parsed = z.object({ enabled: z.boolean() }).safeParse(req.body);
      if (!parsed.success) return res.status(400).json({ error: "invalid_request" });
      const policy = await service.setKillSwitch(parsed.data.enabled);
      return res.json(policy);
    } catch (error) {
      return next(error);
    }
  });

  app.get("/api/metrics", (_req, res) => {
    res.json(service.getMetrics());
  });

  app.use((error: Error, _req: Request, res: Response, _next: NextFunction) => {
    const message = error.message ?? "internal_error";
    const status = message.startsWith("unknown ") ? 404 : 500;
    res.status(status).json({ error: status === 404 ? "not_found" : "internal_error", message });
  });

  return app;
}
