# Checks and shows one store. Packages are installed here, so that a store needs no network, and
# a store's own files can never change which packages or programs are used.
FROM node:24-slim
WORKDIR /app
COPY storefront/package.json storefront/package-lock.json ./
RUN npm ci --include=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force
COPY sandbox/checks ./checks
# Store Builder puts a temporary folder here. Everything else is read-only.
RUN mkdir work && chown node:node work
USER node
CMD ["node", "checks/check.mjs"]
