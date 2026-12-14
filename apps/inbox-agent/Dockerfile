FROM node:22-slim AS build

WORKDIR /app
COPY apps/inbox-agent/package.json apps/inbox-agent/package-lock.json ./
RUN npm ci
COPY apps/inbox-agent/tsconfig.json ./
COPY apps/inbox-agent/src ./src
RUN npm run build

FROM node:22-slim

ENV NODE_ENV=production \
    PORT=3000 \
    INBOX_DATA_FILE=/data/inbox.json \
    EMAILS_FILE=/app/shared/fixtures/emails.json \
    AUTO_SEND_ENABLED=false

WORKDIR /app
COPY apps/inbox-agent/package.json apps/inbox-agent/package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
COPY shared ./shared

RUN mkdir -p /data
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD node -e "fetch('http://localhost:3000/health').then(r=>{if(!r.ok)process.exit(1)}).catch(()=>process.exit(1))"

CMD ["node", "dist/server.js"]
