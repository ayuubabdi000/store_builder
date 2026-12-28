# The website where owners work. Build from the project folder.
FROM node:24-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/workspace/package.json apps/workspace/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY apps/workspace .
# Without them, addresses.mjs puts them in when the website starts.
ARG API_URL=http://api.invalid:8000
ARG PREVIEW_ORIGIN=https://preview.invalid
RUN API_URL="$API_URL" PREVIEW_ORIGIN="$PREVIEW_ORIGIN" npm run build && npm prune --omit=dev

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node /app ./
USER node
CMD ["sh", "-c", "node addresses.mjs && exec node node_modules/next/dist/bin/next start --port 3000"]
