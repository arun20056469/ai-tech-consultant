import { promises as fs } from "node:fs";
import path from "node:path";

import type { EmailMessage, FeedbackEvent, InboxCase, PersistedState } from "./types";

const EMPTY_STATE: PersistedState = { cases: [], feedback: [], kill_switch: false };

/** Tiny JSON-file store with a serialised write queue (single-process demo). */
export class Store {
  private state: PersistedState = { ...EMPTY_STATE, cases: [], feedback: [] };
  private loaded = false;
  private writeQueue: Promise<void> = Promise.resolve();

  constructor(private readonly filePath: string) {}

  async init(): Promise<void> {
    if (this.loaded) return;
    try {
      const raw = await fs.readFile(this.filePath, "utf8");
      const parsed = JSON.parse(raw) as Partial<PersistedState>;
      this.state = {
        cases: parsed.cases ?? [],
        feedback: parsed.feedback ?? [],
        kill_switch: parsed.kill_switch ?? false,
      };
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
      this.state = { ...EMPTY_STATE, cases: [], feedback: [] };
    }
    this.loaded = true;
  }

  snapshot(): PersistedState {
    return this.state;
  }

  get killSwitch(): boolean {
    return this.state.kill_switch;
  }

  async setKillSwitch(enabled: boolean): Promise<void> {
    this.state.kill_switch = enabled;
    await this.persist();
  }

  async saveCase(record: InboxCase): Promise<void> {
    const index = this.state.cases.findIndex((item) => item.case_id === record.case_id);
    if (index >= 0) {
      this.state.cases[index] = record;
    } else {
      this.state.cases.unshift(record);
    }
    await this.persist();
  }

  async saveFeedback(event: FeedbackEvent): Promise<void> {
    this.state.feedback.push(event);
    await this.persist();
  }

  private async persist(): Promise<void> {
    const payload = JSON.stringify(this.state, null, 2);
    const target = this.filePath;
    this.writeQueue = this.writeQueue.then(async () => {
      await fs.mkdir(path.dirname(target), { recursive: true });
      const tmp = `${target}.tmp`;
      await fs.writeFile(tmp, payload, "utf8");
      await fs.rename(tmp, target);
    });
    await this.writeQueue;
  }
}

export async function loadEmails(filePath: string): Promise<EmailMessage[]> {
  const raw = await fs.readFile(filePath, "utf8");
  const parsed = JSON.parse(raw) as EmailMessage[];
  if (!Array.isArray(parsed)) throw new Error("emails fixture must be an array");
  return parsed;
}
