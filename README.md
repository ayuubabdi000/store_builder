# Store Builder

Store Builder is an AI-powered workspace for creating online stores. A user describes a business idea, and Store Builder
helps generate the brand and products, builds a storefront, changes it through plain-language requests, and
puts it online on your own server.

> **Status: built, and in its final checks.** This is a solo project built with an AI coding agent. Everything from a
> business brief to a live store with test orders works. [docs/acceptance.md](docs/acceptance.md) says what is proven,
> and what still needs people. It is a demonstration, and not ready for real customers.

## How it works

1. The user creates a workspace and submits a business brief.
2. AI agents propose a brand, and find products on Alibaba by text or photo. The user reviews and approves them.
3. Store Builder provisions a storefront from one universal codebase and shows a private preview.
4. The user requests design changes in plain language. Each change is made in an isolated sandbox, checked,
   and shown as a diff before the user accepts it.
5. The user approves deployment and receives a live URL.

**Core principle**: Store Builder owns the commerce backend. AI may change only approved storefront frontend files. It
can never change the backend, database, authentication, or secrets.

The MVP includes a cart and unpaid test orders. It excludes real payments, external commerce platforms, market
research agents, advanced analytics, and mobile apps. See the [full scope](specs/001-store-builder-mvp/spec.md#mvp-scope).

## Documentation

| Document | Contents |
|----------|----------|
| [PHASES.md](PHASES.md) | What is done, what is next, and a prompt for each step |
| [SCREENS.md](SCREENS.md) | Every screen, with prompts for seeing them in a design tool |
| [spec.md](specs/001-store-builder-mvp/spec.md) | Product, users, scope, requirements, and acceptance criteria |
| [plan.md](specs/001-store-builder-mvp/plan.md) | Architecture, technology, agents, sandbox, deployment, testing, and risks |
| [agents.md](specs/001-store-builder-mvp/agents.md) | What each of the seven agents does, their handoffs, workflow, and a full example |
| [platform.md](specs/001-store-builder-mvp/platform.md) | Commerce data, store isolation, APIs, and security boundaries |
| [tasks.md](specs/001-store-builder-mvp/tasks.md) | Tasks, owners, estimates, milestones, and definition of done |
| [research.md](specs/001-store-builder-mvp/research.md) | Why each technical choice was made, with sources |
| [quickstart.md](specs/001-store-builder-mvp/quickstart.md) | How to validate the finished MVP |
| [measurements.md](docs/measurements.md) | Speed, reliability, and the scores of the AI's work, compared with the targets |
| [acceptance.md](docs/acceptance.md) | Which acceptance criteria pass, and how that is known |
| [production-ready.md](docs/production-ready.md) | What is missing before real customers, and all limits |
| [five-testers.md](docs/five-testers.md) | A script for watching five people try it |
| [infra/server/README.md](infra/server/README.md) | How to run it on a server, step by step |
| [Constitution](.specify/memory/constitution.md) | Rules that every document and change must follow |

**Reviewing for the first time?** Read `spec.md`, then `agents.md` and `plan.md`.

## Design

The look of the workspace is based on
["Thinkery, AI Research Workspace UI Kit"](https://www.figma.com/community/file/1678891730877904639/thinkery-ai-research-workspace-ui-kit-light-dark)
by Mansi Oza, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Colors, sizes, and screens were changed, as
[HOW-IT-FITS.md](HOW-IT-FITS.md) explains. Icons are from [Lucide](https://lucide.dev) (ISC), and the fonts are Geist and
Inter (SIL Open Font License).

## Technology

| Part | Technology |
|------|------------|
| User workspace | Next.js, TypeScript |
| API and worker | FastAPI, Python |
| Agents | LangGraph |
| Text and code model | An online service that uses OpenAI's request format, or Qwen2.5-Coder-3B-Instruct on a Kaggle GPU |
| Image model | FLUX.2 [klein] 4B, at Cloudflare Workers AI or on a Kaggle GPU |
| Database | MongoDB |
| Storefront | One universal Next.js codebase |
| Sandbox | Isolated containers |
| Deployment | The same server, each store in its own sandbox |

## Repository layout

```text
README.md
specs/001-store-builder-mvp/     # Specification, plan, platform, tasks, and supporting documents
.specify/                # Spec Kit templates, scripts, and the constitution
.claude/skills/          # Spec Kit commands for Claude Code
apps/api/                # API, commerce backend, agents, and worker
apps/workspace/          # User workspace
storefront/              # Universal storefront
model-services/          # Kaggle notebook that runs both AI models, for the MVP only
sandbox/                 # Sandbox image and checks
infra/                   # Local development services
  server/                # Everything for a server with Dokploy, and its step-by-step guide
tests/                   # End-to-end tests and model evaluation
experiments/             # Early risk checks. Nothing uses them any more.
docs/                    # Measurements and acceptance record
```

[plan.md](specs/001-store-builder-mvp/plan.md#project-structure) has the detailed layout.

## Setup

### Working on the specification

The documents are Markdown and need no setup to read or edit. To use the Spec Kit commands, install:

- [Git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/)
- [Claude Code](https://claude.com/claude-code)
- PowerShell. Version 5.1 works with Spec Kit 1.5.1, but later releases will require version 7.

Then install the Spec Kit command-line tool and check it:

```powershell
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
```

```powershell
specify check
```

This project was set up with Spec Kit 1.5.1. It is already initialized, so do not run `specify init` again. Open
the repository folder in Claude Code and type `/speckit` to see the commands.

### Running the application

This runs everything on your own computer. Without a key for an AI service and a marketplace, a stand-in makes example
plans, brands, products, designs, and pictures, which the website labels.

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js 24 or later, and Docker. Run these from the repository
root.

Start the database:

```powershell
docker compose -f infra/compose.yaml up -d --wait
```

Copy the settings file the first time only, because this replaces an existing `.env`:

```powershell
Copy-Item .env.example .env
```

Build the container that checks and shows stores. Run this again when the packages in `storefront/package.json` or the
files in `sandbox/` change:

```powershell
docker build -f sandbox/Dockerfile -t store-builder-sandbox:dev .
```

Create the database structure. Run this again after each update:

```powershell
uv run --directory apps/api python -m migrations.run
```

Start the API, then open <http://localhost:8000/health>:

```powershell
uv run --directory apps/api uvicorn store_builder.app:create_app --factory --port 8000
```

The worker creates business plans and brands in the background. Start it in another terminal, and press Ctrl+C to stop it:

```powershell
uv run --directory apps/api python -m store_builder.jobs.worker
```

The preview gateway shows a store to its owner. Start it in another terminal:

```powershell
uv run --directory apps/api uvicorn store_builder.previews.gateway:create_gateway --factory --port 8001
```

Publishing only pretends, unless `.env` says `DEPLOYMENT_PROVIDER=server`. Then the shops program shows published stores
at addresses like `http://my-store-1a2b3c4d.shops.localhost:8003`. Start it in another terminal:

```powershell
uv run --directory apps/api uvicorn store_builder.deployments.gateway:create_shops --factory --port 8003
```

In a separate terminal, install and start the workspace, then open <http://localhost:3000>:

```powershell
npm --prefix apps/workspace ci
```

```powershell
npm --prefix apps/workspace run dev
```

The storefront works the same way with `--prefix storefront`, at <http://localhost:3001>. It shows one store, so it also
needs `STORE_API_URL` and `STORE_PUBLIC_ID`, and that store must be open to the public. After changing the store settings
in `store_config.py`, update `storefront/config.schema.json`:

```powershell
uv run --directory apps/api python -m store_builder.commerce.store_config
```

Run the API tests, with the database started and the container built:

```powershell
uv run --directory apps/api pytest
```

Run the browser tests, which need Google Chrome:

```powershell
npm --prefix tests/e2e ci
```

```powershell
npm --prefix tests/e2e test
npm --prefix tests/e2e run test:published   # a test order in a published store.
```

## Environment variables

**Never put real values in this file, in code, or in any commit.** Copy `.env.example` to `.env`, which Git
ignores, and add your own values there. Used so far: `APP_ENV`, `MONGODB_URI`,
`MONGODB_DATABASE`, `MONGODB_ADMIN_URI`, `WORKSPACE_ORIGIN`,
`WORKER_CONCURRENCY`, `CODING_MODEL_PROVIDER`, `CODING_MODEL_URL`, `CODING_MODEL_TOKEN`, `CODING_MODEL_NAME`, `CODING_MODEL_PER_MINUTE`, `JOB_USAGE_LIMIT`, `DESIGN_USAGE_LIMIT`, `IMAGE_MODEL_PROVIDER`,
`IMAGE_MODEL_URL`, `IMAGE_MODEL_ACCOUNT`, `IMAGE_MODEL_TOKEN`, `SEEING_MODEL_PROVIDER`, `PREVIEW_ORIGIN`, `PREVIEW_SIGNING_SECRET`, `SANDBOX_PROVIDER`, `SANDBOX_IMAGE`,
`SANDBOX_RUNTIME`, `SANDBOX_RUNNER`, `STOREFRONT_ARCHIVE`, `ALLOWED_EMAILS`, `LANGUAGES`, `TERMS_VERSION`, `REAL_ORDERS`, `OPERATOR_NAME`, `OPERATOR_COUNTRY`, `OPERATOR_EMAIL`, `LEGAL_DRAFTS`, `OPERATOR_ACCOUNT`, `OPERATOR_SECRET`, `OWNER_LIMITS`, `WATCH_KEY`, `PAYMENT_PROVIDER`, `CHAINPAYMENTS_ENVIRONMENT`, `CHAINPAYMENTS_API_KEY`, `CHAINPAYMENTS_WEBHOOK_SECRET`, `CHAINPAYMENTS_COINS`, `TEST_COPY`, `MOST_SHOPS`, `MOST_SANDBOXES`, `BACKUP_SIGN`, `MAIL_PROVIDER`, `MAIL_FOLDER`, `MAIL_HOST`, `MAIL_PORT`, `MAIL_USER`, `MAIL_PASSWORD`, `MAIL_FROM`, `LETTR_KEY`, `MAIL_REPORTS_PASSWORD`, `MAIL_PER_DAY`, `MAIL_PER_MONTH`, `NEWSLETTERS`, `MARKETPLACE_PROVIDER`, `MARKETPLACE_URL`, `MARKETPLACE_TOKEN`, `PUBLIC_API_URL`,
`DEPLOYMENT_PROVIDER`, `SHOPS_ORIGIN`, `SHOPS_ADDRESS`, and `API_URL`. The rest are the proposed names for later features.

| Name | Used by | Secret | Purpose |
|------|---------|--------|---------|
| `APP_ENV` | API, worker | No | `development`, `test`, or `production` |
| `MONGODB_URI` | API, worker | Yes | Database access with limited permissions |
| `MONGODB_DATABASE` | API, worker, migrations | No | Database name |
| `MONGODB_ADMIN_URI` | Migrations only | Yes | Database access that can change collections, validators, and indexes |
| `PREVIEW_SIGNING_SECRET` | API, worker, preview gateway, shops | Yes | Protects private preview links and versions that are still being tested. Has a local value if not set. Production needs its own, of at least 32 characters. |
| `WORKSPACE_ORIGIN` | API, preview gateway | No | Address of the user workspace |
| `PREVIEW_ORIGIN` | API, preview gateway, workspace (when it is built) | No | Separate address for previews. Each store gets its own name below it. Uses `http://preview.localhost:8001` if not set. |
| `STORE_API_URL` | Storefront | No | Address of the API that the store reads |
| `STORE_PUBLIC_ID` | Storefront | No | Which store to show. It is public. |
| `CODING_MODEL_PROVIDER` | Worker | No | `stand_in` (example texts, no AI), `kaggle`, or `compatible` (a service that uses OpenAI's request format). Uses `stand_in` if not set. Production accepts only `compatible`. |
| `CODING_MODEL_URL` | Worker | No | Address of the coding model service. Changes with each Kaggle session. For `compatible`, it usually ends with `/v1`. |
| `CODING_MODEL_TOKEN` | Worker | Yes | Access to the coding model service |
| `CODING_MODEL_NAME` | Worker | No | Only for `compatible`: the name of the model at that service |
| `CODING_MODEL_PER_MINUTE` | Worker | No | Only for `compatible`: most requests a minute. No limit if not set. |
| `IMAGE_MODEL_PROVIDER` | API, worker | No | `stand_in` (example shapes, no AI), `cloudflare`, `kaggle`, or `off`. Uses `stand_in` if not set, which production refuses. |
| `IMAGE_MODEL_URL` | Worker | No | Only for `kaggle`: address of the image model service. Changes with each session. |
| `IMAGE_MODEL_ACCOUNT` | Worker | No | Only for `cloudflare`: your account ID |
| `IMAGE_MODEL_TOKEN` | Worker | Yes | Access to the image model service |
| `SEEING_MODEL_PROVIDER` | API, worker | No | Suggests names from owners' photos: `off` (used if not set), `cloudflare` (with the account and token above), or `stand_in` (no AI, refused in production) |
| `MARKETPLACE_PROVIDER` | Worker | No | `fake` (recorded examples) or `apish`. Uses `fake` if not set, which production refuses. |
| `MARKETPLACE_URL` | Worker | No | Address of the marketplace search service. Uses API.SH's address if not set. |
| `MARKETPLACE_TOKEN` | Worker | Yes | Your API.SH key |
| `ACCOUNT_SECRET` | API | Yes | Offers owners a second step when signing in. At least 32 characters, and it must never change. |
| `OWN_ADDRESSES` | API, worker, stores | No | `on` lets stores have web addresses of their own. `off` until it was tried, see [infra/server/README.md](infra/server/README.md). |
| `TRAFFIC` | Stores | No | `on` remembers finished pages for 10 seconds and photos for 60, so that a busy store stays fast. `off` at first. See [015](specs/015-traffic-and-plans/spec.md). |
| `PAYMENT_PROVIDER` | API, worker | No | How owners pay for their plan beside paying by hand: `off`, `chainpayments`, or `pretend` with an invented page. `pretend` is refused in production. See [007](specs/007-chainpayments/spec.md). |
| `CHAINPAYMENTS_ENVIRONMENT` | API, worker | No | `test` or `live`. The real website needs `live`, and everything else needs `test`. |
| `CHAINPAYMENTS_API_KEY` | API, worker | Yes | Begins with `test_` or `crypt_`, and must fit the line above |
| `CHAINPAYMENTS_WEBHOOK_SECRET` | API | Yes | At least 32 characters, the same as in their settings. Without it, the API does not start with `chainpayments`. |
| `CHAINPAYMENTS_COINS` | API, worker | No | Such as `tron/usdt,polygon/usdc`. Only USDC and USDT on the networks that they document. |
| `TEST_COPY` | All on the server | No | `on` only on the test copy, whose address begins with `copy.` There, AI, search, pictures, and emails are pretended. |
| `MOST_SHOPS`, `MOST_SANDBOXES` | API, stores, sandbox runner | No | How many stores can be online at once (6), and how many checks and previews run at once (4). |
| `PUBLIC_API_URL` | API, worker | No | Public `https` address of the API. Real photo searches need it, because the search service fetches the photo from it. |
| `MODEL_CONFIG_PATH` | Worker | No | File that sets the model and limits for each agent and image kind |
| `WORKER_CONCURRENCY` | Worker | No | How many jobs run at once. Uses 2 if not set. |
| `JOB_USAGE_LIMIT` | Worker | No | Most model tokens one job may use, in and out. Uses 60,000 if not set. |
| `DESIGN_USAGE_LIMIT` | Worker | No | The same for a job that designs a store or changes how it looks, because it reads and writes whole files. Uses 250,000 if not set. |
| `SANDBOX_PROVIDER` | Worker, preview gateway | No | `docker` starts sandboxes itself. `runner` asks the sandbox runner, so that only that program controls Docker. Uses `docker` if not set. |
| `SANDBOX_IMAGE` | Worker, preview gateway | No | The container to use. Uses `store-builder-sandbox:dev` if not set. |
| `SANDBOX_RUNTIME` | Worker, preview gateway | No | A stronger container runtime, such as `runsc`. Production needs one. |
| `SANDBOX_RUNNER` | Worker, preview gateway | No | Address of the sandbox runner. Uses `127.0.0.1:8002` if not set. |
| `STOREFRONT_ARCHIVE` | Worker, preview gateway | No | Folder that keeps every storefront version a store was built from. Needed where the project's full Git history is missing, such as on a server. |
| `ALLOWED_EMAILS` | API | No | Who may create an account without a personal invitation, with commas between them. Everyone, if not set. |
| `LANGUAGES` | Workspace, API, and stores | No | `en`, or `en,so` to offer the account pages in Somali too |
| `OPERATOR_ACCOUNT` | API | No | The email address of the operator's own account. It has no limits. |
| `OPERATOR_SECRET` | API | Yes | Shared with the operator's authenticator app. Without it there is no overview. |
| `OWNER_LIMITS` | API | No | `on`, or `off` for tests |
| `REAL_ORDERS` | API | No | `on` or `off`. While it is `off`, as at the start, the operator cannot allow any store to take real orders. |
| `TERMS_VERSION` | API, stores, and workspace | No | The version of the legal texts that is approved. While it is empty, nobody sees or agrees to them. |
| `OPERATOR_NAME`, `OPERATOR_COUNTRY`, `OPERATOR_EMAIL` | Workspace | No | Who runs Store Builder, for the contact page and the legal texts |
| `LEGAL_DRAFTS` | Workspace | No | `show` shows the legal drafts, with a mark. Never on the real server. |
| `MAIL_PROVIDER` | API and worker | No | `off`, `pretend` (writes messages into `MAIL_FOLDER`, for tests), `lettr`, or `smtp` (any other service) |
| `WATCH_KEY` | API | Yes | Lets a private watcher see at `/status` which part has stopped. Others only learn that something has. |
| `BACKUP_SIGN` | API | No | A file that changes with every good backup. Not used if not set. |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USER`, `MAIL_PASSWORD`, `MAIL_FROM` | Worker | With `smtp` | What the email service shows you. The port is 587 if not set. |
| `LETTR_KEY` | Worker | **Yes** | With `lettr`, together with `MAIL_FROM`. The real website takes only a real key, and everything else only one that begins with `lttr_sandbox_`. |
| `MAIL_REPORTS_PASSWORD` | API | Yes | With `lettr`: proves that a report about an email comes from Lettr. At least 32 characters. Not used if not set. |
| `MAIL_PER_DAY`, `MAIL_PER_MONTH` | API, worker | No | With `lettr`: how many emails your plan allows. Uses 100 and 3000 if not set. 0 is no limit. |
| `NEWSLETTERS` | API, worker | No | `off` (used if not set) or `on` |
| `DEPLOYMENT_PROVIDER` | API, worker | No | `fake` (nothing goes online), `server` (this server shows the stores), or `off` (not connected yet). Uses `fake` if not set, which production refuses. |
| `SHOPS_ORIGIN` | API, worker, preview gateway, shops | No | Public address of published stores. Each one gets its own name below it. Uses `http://shops.localhost:8003` if not set. |
| `SHOPS_ADDRESS` | Worker | No | The shops program, reached from inside the server. Uses `http://127.0.0.1:8003` if not set. |
| `API_URL` | Workspace | No | Address of the API. Uses `http://127.0.0.1:8000` if not set. |
| `NEXT_PUBLIC_API_URL` | Storefront | No | Public address of the API |
| `NEXT_PUBLIC_STORE_ID` | Storefront | No | Public ID of the store |

Anything that starts with `NEXT_PUBLIC_` is visible in the browser and must never hold a secret. Sandboxes and
model prompts never receive any secret in this table.

If a secret is committed by mistake, replace it with the provider immediately. Deleting the commit is not enough.

## Development workflow

### Before implementation

1. Read the documents and raise questions or changes in a pull request.
2. Settle the open decisions, and choose the full MVP or the
   [smaller demo](specs/001-store-builder-mvp/tasks.md#smaller-demo).
3. Run the five risk experiments (T004 to T008) and record the results in `research.md`.
4. Review all the documents together, and record the sign-off (T003).

### For each task

1. Choose a task in `tasks.md` whose prerequisites are done.
2. Create a branch that includes the task ID, for example `t028-workspaces`.
3. Write the tests first, then the change.
4. Open a pull request that names the task and requirement IDs.
5. Run a separate AI review of the change. Automated checks must pass before merging.
   The project owner tries each finished feature.
6. Tick the task in `tasks.md`.

If a change affects the product or architecture, update `spec.md`, `plan.md`, or `platform.md` in the same pull
request. The [definition of done](specs/001-store-builder-mvp/tasks.md#definition-of-done) applies to every task.

### Spec Kit commands

| Command | Use it to |
|---------|-----------|
| `/speckit-clarify` | Find and settle unclear points in the spec |
| `/speckit-analyze` | Check that the spec, plan, and tasks agree |
| `/speckit-implement` | Carry out tasks, **only after sign-off** |

`/speckit-specify`, `/speckit-plan`, and `/speckit-tasks` create documents. They have already been used here, and
running them again could replace reviewed work.
