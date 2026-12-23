# Image that builds one store's frontend. Packages and build settings are fixed here, so
# the build runs with no network and generated code cannot change how it is built.
FROM node:24-slim
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY storefront/package.json storefront/package-lock.json ./
RUN npm ci --include=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force
COPY storefront/tsconfig.json storefront/next.config.ts storefront/store.config.json ./
COPY storefront/src ./src
COPY sandbox/build.sh /usr/local/bin/build-store
# Creates next-env.d.ts now, because /app is read-only when a store is built.
RUN chmod 755 /usr/local/bin/build-store && node_modules/.bin/next typegen && rm -rf .next && mkdir .next
USER node
CMD ["build-store"]
