# Deployment Guide

The verified local stack is `docker compose up --build -d` at <http://localhost:8080>. For a **24/7 public link**, use a Linux VPS or a container PaaS. The repository is <https://github.com/arun20056469/ai-tech-consultant>.

## Option A — Linux VPS with Docker (recommended for 24/7)

Minimum: 2 vCPU, 4 GB RAM, 20 GB disk, Ubuntu 22.04/24.04, a domain you control.

1. Point the domain's `A` record at the VPS public IP. Allow inbound TCP 22, 80, 443.
2. Install Docker Engine and the Compose plugin:
   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker "$USER" && newgrp docker
   ```
3. Clone and configure:
   ```bash
   git clone https://github.com/arun20056469/ai-tech-consultant.git
   cd ai-tech-consultant
   cp .env.example .env
   # Optional: set ANTHROPIC_API_KEY, KNOWLEDGE_API_KEY, SOW_API_KEY.
   # Keep AUTO_SEND_ENABLED=false.
   ```
4. Start behind Caddy with automatic HTTPS:
   ```bash
   DOMAIN=consultant.example.com docker compose \
     -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
5. Verify:
   ```bash
   curl -fsS https://consultant.example.com/kb/health
   curl -fsS https://consultant.example.com/inbox/health
   curl -fsS https://consultant.example.com/sow/health
   ```
   Open `https://consultant.example.com`.

The named volumes (`kb-data`, `inbox-data`, `sow-data`, `caddy-data`, `caddy-config`) survive restarts and rebuilds. Back them up with `docker run --rm -v ai-tech-consultant_kb-data:/data -v "$PWD":/backup alpine tar czf /backup/kb.tgz /data` (repeat per volume).

Update: `git pull && DOMAIN=... docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`.

Logs: `docker compose logs -f --tail=100`. Restart policy is `unless-stopped`, so the stack returns after a reboot.

## Option B — Railway, Render, or Fly.io

These hosts run containers but do not run a multi-service Compose file as-is. Use one of these patterns:

1. **Four services:** deploy `apps/knowledge-brain`, `apps/inbox-agent` (build context is the repo root), and `apps/meeting-to-sow` as separate web services, then serve `apps/web` as a static site. Set:
   - Inbox: `KNOWLEDGE_API_BASE_URL=https://<kb-host>`, `EMAILS_FILE=/app/shared/fixtures/emails.json`, `PORT=3000`, `AUTO_SEND_ENABLED=false`.
   - SOW: `KNOWLEDGE_API_BASE_URL=https://<kb-host>`, `MTS_DB_PATH=/data/meeting.db`.
   - KB: `KB_DB_PATH=/data/knowledge.db`.
   - UI: point `apps/web/config.js` at the three public service URLs, or append `?kb=...&inbox=...&sow=...`.
   - Attach a persistent disk at `/data` to each service, or data resets on redeploy.
   - Run the seed once: `POST https://<kb-host>/v1/ingest` with `{"source":"fixtures"}`.
2. **One all-in-one image:** build a single container that runs the three services and Caddy behind one port, then deploy that image. This is the cheapest paid option and gives same-origin paths.

Free tiers can sleep after inactivity. If the review requires an always-awake link, use a paid instance (typically $5–$7/month per small service) or keep the VPS option.

## Secrets

Set secrets in the host's environment/secret manager, never in git. `.env` is ignored. Admin keys are optional locally; set them for any shared deployment. Keep `AUTO_SEND_ENABLED=false` unless a reviewed pilot explicitly changes the policy.

## Health and rollback

- Health: `/kb/health`, `/inbox/health`, `/sow/health`, and `/` for the console.
- Rollback: check out the previous commit and rerun the same Compose command. Data volumes are unchanged.
- If Caddy cannot issue a certificate, confirm DNS and that ports 80/443 are open.
