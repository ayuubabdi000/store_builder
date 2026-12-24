# The API, the worker, the preview gateway, and the sandbox runner. Build from the project folder.

# The shared storefront as a small Git history of its own. The author and date are fixed, so the
# same storefront always gets the same commit, however the project was copied to the server.
FROM alpine/git:v2.49.1 AS storefront
WORKDIR /source
COPY storefront storefront
RUN git init --quiet . && git add storefront && \
    GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z" \
    git -c user.name="Store Builder" -c user.email="server@localhost" commit --quiet -m "Storefront"

FROM python:3.13-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home app && mkdir -p /data/storefronts && chown app /data/storefronts
WORKDIR /app/apps/api
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 PATH="/app/apps/api/.venv/bin:$PATH"
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY apps/api/src src
COPY apps/api/migrations migrations
RUN uv sync --locked --no-dev
# Belongs to root, so the programs can read it but not change it. Git wants to be told that is fine.
COPY --from=storefront /source/.git /app/.git
RUN git config --system --add safe.directory /app
USER app

# Only this one gets the Docker program. It runs as root, because only root may talk to Docker.
FROM app AS runner
USER root
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker
CMD ["python", "-m", "store_builder.sandbox.runner"]

FROM app
