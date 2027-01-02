# Configuration

Settings are environment variables. Copy `.env.example` to `.env`, which Git ignores, and add your own values there.
Never put a real value into code, documentation, or a commit.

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
| `OWN_ADDRESSES` | API, worker, stores | No | `on` lets stores have web addresses of their own. `off` until it was tried, see [infra/server/README.md](../infra/server/README.md). |
| `TRAFFIC` | Stores | No | `on` remembers finished pages for 10 seconds and photos for 60, so that a busy store stays fast. `off` at first. See [015](../specs/015-traffic-and-plans/spec.md). |
| `PAYMENT_PROVIDER` | API, worker | No | How owners pay for their plan beside paying by hand: `off`, `chainpayments`, or `pretend` with an invented page. `pretend` is refused in production. See [007](../specs/007-chainpayments/spec.md). |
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
| `OPERATOR_NAME`, `OPERATOR_COUNTRY`, `OPERATOR_EMAIL` | Workspace | No | Who runs Upstoro, for the contact page and the legal texts |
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
