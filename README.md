<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/logo/kit/upstoro-primary-reversed.svg">
  <img src="brand/logo/kit/upstoro-primary-color.svg" alt="Upstoro" height="56">
</picture>

Upstoro puts small shops online. Owners who sell in a shop or on WhatsApp bring their own photos and prices, and get a
store that they run themselves. For those who only have an idea, AI suggests the plan, brand, and products.

![The front page of Upstoro, which says: Put your shop online](docs/images/home.png)

**Status:** in development, before launch. See [what is still missing](docs/production-ready.md).

## Features

- **Two ways to begin:** from an existing shop with its own photos and prices, or from an idea
- **Guided creation:** plan, brand, products, and pictures, each approved by the owner
- **Changes in plain language:** every change is tested and shown before it is accepted
- **Store management:** orders, customers, stock, discounts, receipts, reviews, and helpers
- **Direct payments:** shoppers pay the owner. Upstoro never holds the money.
- **Hosting included:** each store has its own address, and can use its own domain

## Architecture

| Part | Folder | Technology |
|------|--------|------------|
| Workspace for owners | `apps/workspace` | Next.js, React, TypeScript |
| API, worker, and AI agents | `apps/api` | Python, FastAPI, LangGraph |
| Storefront | `storefront` | Next.js |
| Database | | MongoDB |
| Isolated builds and checks | `sandbox` | Docker |
| Deployment | `infra` | Docker Compose, Dokploy |

The AI may only change the design of a storefront. Orders, accounts, and payments run in the API, which it cannot reach.

## Getting started

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js 24, and Docker. Without any keys, built-in stand-ins
replace the AI and the product search.

```powershell
# Set up once. The first line replaces an existing .env.
Copy-Item .env.example .env
docker compose -f infra/compose.yaml up -d --wait
docker build -f sandbox/Dockerfile -t store-builder-sandbox:dev .
uv run --directory apps/api python -m migrations.run
npm --prefix apps/workspace ci
```

Run each of these in its own terminal, then open <http://localhost:3000>:

```powershell
uv run --directory apps/api uvicorn store_builder.app:create_app --factory --port 8000
uv run --directory apps/api python -m store_builder.jobs.worker
uv run --directory apps/api uvicorn store_builder.previews.gateway:create_gateway --factory --port 8001
npm --prefix apps/workspace run dev
```

To show published stores as well, set `DEPLOYMENT_PROVIDER=server` and start the stores program:

```powershell
uv run --directory apps/api uvicorn store_builder.deployments.gateway:create_shops --factory --port 8003
```

All settings are in [docs/configuration.md](docs/configuration.md).

## Tests

```powershell
uv run --directory apps/api pytest
npm --prefix apps/workspace test
npm --prefix tests/e2e ci
npm --prefix tests/e2e test
```

The browser tests need Google Chrome.

## Documentation

- [Product](PRODUCT.md) and [design system](DESIGN.md)
- [Specifications](specs), one folder for each feature
- [Cloud architecture](docs/cloud-architecture.md)
- [Server guide](infra/server/README.md)
- [Personal data](docs/personal-data.md)

## Credits

Parts of the interface are based on
[Thinkery, AI Research Workspace UI Kit](https://www.figma.com/community/file/1678891730877904639/thinkery-ai-research-workspace-ui-kit-light-dark)
by Mansi Oza ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), with changes. Icons are from
[Lucide](https://lucide.dev) (ISC). The font is DM Sans (SIL Open Font License).
