import { createApp } from "./app";
import { config } from "./config";
import { HttpKnowledgeClient } from "./knowledgeClient";
import { InboxService } from "./service";
import { Store } from "./store";

async function main(): Promise<void> {
  const store = new Store(config.dataFile);
  const service = new InboxService(store, new HttpKnowledgeClient());
  await service.init();

  const app = createApp(service);
  const server = app.listen(config.port, () => {
    // eslint-disable-next-line no-console
    console.log(`inbox-agent listening on :${config.port} (knowledge: ${config.knowledgeBaseUrl})`);
  });

  const shutdown = () => {
    server.close(() => process.exit(0));
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}

main().catch((error: unknown) => {
  // eslint-disable-next-line no-console
  console.error("failed to start inbox-agent", error);
  process.exit(1);
});
