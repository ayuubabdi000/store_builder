# Commerce Platform: Store Builder MVP

**Date**: 2026-12-23 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

**Database**: MongoDB. The reasons and trade-offs are in [research.md](research.md#11-database).

**Status**: Approved to start on 2026-12-23. Field limits and retention periods are proposals.

## Purpose

Store Builder owns the commerce backend that every store uses. Stores do not depend on Shopify, Amazon, or any
other commerce platform. This document defines the data that backend holds, how stores are kept apart,
what each API is responsible for, and how one storefront codebase serves every store.

Four rules apply throughout:

1. **The store is the tenant.** Every commerce record belongs to exactly one store.
2. **The backend is the authority** for prices, totals, availability, and ownership. Values sent by a
   browser or an AI agent are requests, not facts.
3. **AI output enters as a draft.** It becomes visible to shoppers only after validation and approval.
4. **History is not rewritten.** Orders and store versions keep a copy of the values they were made with.

## Commerce Domain Model

The diagram shows how records relate. It is not a list of collections: cart items are stored inside their cart, and
order items inside their order.

```mermaid
erDiagram
    USER ||--o{ WORKSPACE : owns
    WORKSPACE ||--|| STORE : contains
    STORE ||--|| BRIEF : "described by"
    STORE ||--o{ BRAND_PROFILE : "has revisions of"
    STORE ||--o{ PRODUCT : sells
    PRODUCT ||--o| PRODUCT_SOURCE : "found as"
    STORE ||--o{ STORE_CONFIG : "has revisions of"
    STORE ||--o{ STORE_VERSION : "has versions"
    STORE ||--o{ JOB : runs
    STORE ||--o{ CHANGE_REQUEST : receives
    STORE ||--o{ DEPLOYMENT : publishes
    STORE ||--o{ CART : holds
    STORE ||--o{ ORDER : records
    STORE_CONFIG ||--o{ STORE_VERSION : "used by"
    CHANGE_REQUEST |o--o| STORE_VERSION : "creates when accepted"
    STORE_VERSION ||--o{ DEPLOYMENT : "deployed as"
    CART ||--o{ CART_ITEM : contains
    PRODUCT ||--o{ CART_ITEM : "added as"
    CART ||--o| ORDER : "submitted as"
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : "copied into"
```

`APPROVAL` and `EVENT` records also belong to a store. They are left out of the diagram because they can
refer to several kinds of record.

### Conventions

- IDs are random UUIDs. MongoDB's default IDs are not used, because they contain a time and a counter and are
  easier to guess.
- Money is a whole number of minor units plus a currency code. `1250` with `USD` means $12.50. Decimal
  fractions are never used for money.
- Times are stored in UTC.
- Every store-owned collection has a required `store_id`.
- Collection validators check required fields, types, and allowed values. The API checks everything first, so the
  validators are a safety net.
- MongoDB does not check links between records. The data layer confirms that a linked record exists in the same store
  before saving.

## Store and Tenant Structure

| Level | Meaning | Rule |
|-------|---------|------|
| **User** | A person with a Store Builder account | Can own several workspaces |
| **Workspace** | Private area for one project | Exactly one owner in the MVP |
| **Store** | The tenant boundary | Exactly one per workspace, created with it |
| **Shopper** | A visitor to a live store | Has no account, and is known only through a cart or test order |

### Accounts and projects

| Entity | Main fields | Rules |
|--------|-------------|-------|
| **User** | `id`, `email`, `password_hash`, `created_at` | Email is saved in lower case and is unique. The password is never stored or logged. |
| **Session** | `id`, `user_id`, `token_hash`, `expires_at` | Sign-out deletes it on the server |
| **Workspace** | `id`, `owner_id`, `name`, `created_at` | Name is 1 to 80 characters |
| **Store** | `id`, `workspace_id`, `public_id`, `status`, `currency`, `current_version_id`, `live_deployment_id`, `public_access` | `workspace_id` and `public_id` are unique. `currency` is fixed once a catalog is approved. |
| **Brief** | `store_id`, `description`, `category`, `target_customers`, `business_name`, `style`, `currency`, `submitted_at`, `summary`, `summary_confirmed_at` | The first three content fields are required. Description is 20 to 2,000 characters. Drafts are saved incomplete and checked on submission. Any later change clears `submitted_at` and the summary. It is refused while a job is unfinished. `summary` holds the `BusinessSpec` in [agents.md](agents.md#main-outputs), with an ID and revision that change on every correction. |

`public_id` identifies a store to its storefront. It is not a secret and grants access only to public
catalog data.

### Brand and configuration

| Entity | Main fields | Rules |
|--------|-------------|-------|
| **Brand profile** | `id`, `store_id`, `revision`, `status`, `name`, `tagline`, `description`, `tone`, `colors`, `font`, `details` | A version is never edited: every change adds a revision as a new `draft`, and older drafts become `replaced`. `details` holds the reason, style words, and model. Status is `draft`, `approved`, or `replaced`. Only one is approved per store, enforced by a unique index. Colors must be valid, and text must be readable against its background. |
| **Store configuration** | `id`, `store_id`, `revision`, `schema_version`, `settings` | Must match the configuration schema in [Universal Repository Strategy](#universal-repository-strategy) |

### Work and history

| Entity | Main fields | Rules |
|--------|-------------|-------|
| **Job** | `id`, `store_id`, `requested_by`, `kind`, `status`, `workflow_version`, `steps`, `attempts`, `usage`, `plan`, `handoffs`, `waiting_for`, `waiting_key`, `questions`, `answer`, `error_code`, `claim_id`, `claimed_until`, `created_at`, `finished_at` | At most one unfinished job per store, enforced by a unique index that covers only unfinished jobs (FR-012) |
| **Change request** | `id`, `store_id`, `job_id`, `base_version_id`, `request`, `summary`, `patch`, `check_results`, `status` | Can be accepted only if its checks passed and its base is still the store's current version |
| **Store version** | `id`, `store_id`, `number`, `storefront_commit`, `config_id`, `patch`, `catalog_snapshot`, `checksum`, `created_at` | Never changed after creation |
| **Approval** | `id`, `store_id`, `user_id`, `subject_type`, `subject_id`, `decision`, `created_at` | Refers to one exact revision or version, so it cannot carry over to a later one |
| **Deployment** | `id`, `store_id`, `version_id`, `approval_id`, `provider_id`, `status`, `url`, `error_code` | The version, approval, and deployment must all belong to the same store |
| **Store image** | `id`, `store_id`, `job_id`, `kind`, `product_id`, `status`, `current`, `alt`, `width`, `height`, `data`, `source_image_id`, `from_supplier`, `is_example`, `kept_at`, `created_at` | `kind` is `brand`, `product`, `hero`, or `banner`. Status is `draft`, `kept`, or `discarded`. `data` is a re-encoded WebP file of at most 1 MB (proposed), and is deleted when the image is discarded. Each place has at most one draft and one `current` image, and earlier `kept` images can be used again. Only `kept` images are public. `from_supplier` marks a supplier's photo and anything made from it. They are discarded if the owner takes back their permission. |
| **Product source** | `id`, `store_id`, `product_id`, `marketplace`, `provider`, `listing_id`, `url`, `supplier_name`, `cost_minor`, `cost_currency`, `min_quantity`, `exchange_rate`, `photo_rights_confirmed_at`, `found_at` | **Never public.** At most one per product. Kept when the product is archived. |
| **Product candidate** | `id`, `store_id`, `job_id`, `marketplace`, `listing_id`, `details`, `expires_at` | Search results waiting for a choice. Deleted after 7 days (proposed). |
| **Search photo** | `id`, `store_id`, `job_id`, `data`, `expires_at` | Re-encoded, with hidden data removed. Deleted after 24 hours (proposed). Never listed publicly. The search service reads it through a secret link that works for 15 minutes (proposed). |
| **Event** | `id`, `store_id`, `user_id`, `job_id`, `type`, `details`, `created_at` | Add-only. Contains no secrets or shopper contact details. |

## Product Data

| Field | Type | Rules | Public |
|-------|------|-------|--------|
| `id` | ID | Set by the backend | Yes |
| `store_id` | ID | Set by the backend, never accepted from the client or an agent | No |
| `slug` | Text | Made from the name, unique within the store | Yes |
| `name` | Text | 1 to 120 characters | Yes |
| `description` | Text | 1 to 2,000 characters, plain text only | Yes |
| `price_minor` | Whole number | Greater than 0 | Yes |
| `currency` | Currency code | Must match the store's currency | Yes |
| `category` | Text | 1 to 60 characters | Yes |
| `image` | Image reference and alternative text | From Store Builder's approved image set, not an arbitrary address. The set holds the placeholders and the images this store's owner has kept. | Yes |
| `attributes` | List of names and values | At most 20, plain text, such as Material: Cotton | Yes |
| `options` | List of names and allowed values | At most 3 options, such as Size: S, M, L | Yes |
| `variants` | List of `id`, option values, `price_minor`, `availability` | At most 50. Empty when the product has no options. Each combination appears once. A variant's price replaces the product's price. | Yes |
| `availability` | `available` or `unavailable` | Quantities are not tracked | Yes |
| `status` | `draft`, `approved`, or `archived` | Only `approved` products are public | No |
| `source` | `generated`, `found`, or `manual` | Used for the review notice (FR-019) | No |
| `position` | Whole number | Display order | No |

**How products change**

- **Generated**: the Product agent proposes products, code validates them, and valid ones are saved as
  `draft`. One invalid product causes a retry of the whole response, so a partial catalog is never saved.
- **Found**: the same rules apply to marketplace finds. Each also gets a private product source record. Its suggested
  price is the supplier price in the store's currency × the owner's multiplier, raised to the bottom of the planned price
  range if lower. Code calculates it in whole minor units.
- **Approved**: the owner approves the catalog. The backend checks that it has at least one product and that
  every product is valid.
- **Edited**: the owner's edits to an approved product apply at once and reach the storefront without a new
  deployment (FR-024). They pass the same validation as generated products.
- **Regenerated**: new products arrive as `draft` and do not replace approved ones until the owner approves.
- **Removed**: the product becomes `archived`. It disappears from the store but remains available to past
  orders.

The 6 to 12 product rule applies to generation (FR-016), unless the owner names a number from 1 to 12. An owner can later have fewer or more, up to a
proposed limit of 100.

## Cart and Order Data

Orders are **unpaid tests**. The model has no payment, card, shipping, tax, or discount fields.

### Cart

| Entity | Main fields | Rules |
|--------|-------------|-------|
| **Cart** | `id`, `store_id`, `token_hash`, `status`, `revision`, `items`, `expires_at` | Status is `open` or `ordered`. The database deletes it 7 days after its last change (proposed). |
| **Cart item**, inside the cart | `product_id`, `variant_id`, `quantity` | One entry per product and variant, and at most 100 entries. `variant_id` is required when the product has variants. Quantity is 1 to 20. Holds no price. |

A random cart token lets the shopper return to a cart. It is in a cookie that no page code can read, and only its hash is stored. Totals are calculated from
current product prices each time the cart is read.

### Order

| Entity | Main fields | Rules |
|--------|-------------|-------|
| **Order** | `id`, `store_id`, `cart_id`, `number`, `is_test`, `customer_name`, `customer_email`, `details_until`, `currency`, `items`, `total_minor`, `created_at` | `is_test` is always true, enforced by the collection validator. `cart_id` is unique. `number` is unique within the store. |
| **Order item**, inside the order | `product_id`, `variant_id`, `product_name`, `variant_label`, `unit_price_minor`, `quantity`, `line_total_minor` | Name and price are copied, so later product edits do not change the order |

### Placing a test order

1. The shopper's browser sends the cart token, name, email, and the `price_check` value from the cart it displayed.
   `price_check` is a fingerprint of the items, prices, and availability the shopper saw.
2. The backend reads current prices and availability, and calculates the total.
3. If anything differs from what the shopper saw, no order is created. The shopper sees the updated cart, and confirms again.
4. If a product is unavailable, no order is created, and the product is named.
5. Otherwise one MongoDB transaction changes the cart from `open` to `ordered` and saves the order with its items. If two
   requests arrive together, only one can make that change. The other one looks again, and finds the order.
6. Submitting the same cart again returns the existing order. A unique index on `cart_id` prevents a second one.

Any price or total sent by the browser is ignored (FR-038). The confirmation page states that this is a test
order and that nothing will be charged or shipped.

**Shopper details**: only a name and email are collected. They are visible only to the store's owner, never
sent to a model, and deleted after 30 days (proposed). The order stays without them. Copies of the database on the server
are kept for 14 nights, so they can hold a deleted name for up to two weeks longer.

## Record States

| Record | States | Key rule |
|--------|--------|----------|
| **Store** | `draft` → `provisioned` → `live` | `provisioned` needs an approved brand and catalog. `live` needs a successful deployment. |
| **Job** | `queued` → `running` → `succeeded` or `failed`; or `running` → `waiting_for_approval` → `queued`. Any unfinished job can become `cancelled`. | Finished jobs never restart. A worker can save content only while it holds the job, so a cancelled job changes nothing. A retry is a new job. A worker that is told to stop puts its job back to `queued`. |
| **Change request** | `generating` → `checking` → `ready` → `accepted` or `discarded`; or `failed`, `refused`, `no_change` | Only `ready` can be accepted, and only while the store is still the version that the change started from. A new store's own design is a change too, which its job accepts |
| **Deployment** | `queued` → `building` → `verifying` → `live` → `replaced`; or `failed` | `status_unknown` is a temporary state that leads back to checking, never straight to success |
| **Cart** | `open` → `ordered` | Only `open` carts can change. Old ones are deleted. |

`live_deployment_id` changes only after a new deployment is confirmed, so a failure leaves the store pointing
to the previous live version (FR-035).

## API Responsibilities

The backend has two separate API surfaces. They use different credentials and return different fields.

| Surface | Used by | Identity | Can reach |
|---------|---------|----------|-----------|
| **Workspace API** `/api/v1` | User workspace | Signed-in session | The signed-in owner's own records |
| **Storefront API** `/storefront/v1` | Live stores and sandbox previews | Store `public_id`, plus a cart token for carts | One store's public catalog, and one cart |

Agents have no API access. They use the internal tools listed in
[plan.md](plan.md#agents-and-tool-permissions), and the worker calls backend functions with the job's store
already fixed.

### Workspace API

Paths under a workspace start with `/workspaces/{workspace_id}`.

| Area | Operations | Requirements |
|------|------------|--------------|
| Accounts | `POST /auth/register`, `POST /auth/sign-in`, `POST /auth/sign-out`, `GET /auth/me` | FR-001 |
| Workspaces | `GET /workspaces`, `POST /workspaces`, `GET …` | FR-002, FR-003 |
| Brief | `GET …/brief`, `PUT …/brief`, `POST …/brief/submit`, `GET …/brief/summary`, `PUT …/brief/summary`, `POST …/brief/summary/confirm`, `POST …/brief/summary/change` | FR-004 to FR-006 |
| Jobs | `POST …/jobs`, `GET …/jobs`, `GET …/jobs/{job_id}`, `POST …/jobs/{job_id}/answers`, `POST …/jobs/{job_id}/cancel` | FR-007, FR-011, FR-012, FR-050 |
| Brand | `GET …/brand`, `PUT …/brand`, `POST …/brand/approve` | FR-013 to FR-015 |
| Products | `GET …/products`, `POST …/products`, `PATCH …/products/{product_id}`, `DELETE …/products/{product_id}`, `POST …/products/sizes`, `POST …/catalog/approve` | FR-016 to FR-019 |
| Product search | `GET …/product-searches`, `POST …/product-searches` with words, `POST …/product-searches/photo`, `GET …/product-searches/{job_id}`, `POST …/product-searches/{job_id}/add`, `POST …/products/{product_id}/photo-rights`, and `GET /api/v1/search-photos/{token}` for the search service | FR-044 to FR-047 |
| Store images | `GET …/images`, `POST …/images`, `POST …/images/missing`, `POST …/images/supplier-photo`, `GET …/images/{image_id}/file`, `POST …/images/{image_id}/change`, `POST …/images/{image_id}/keep`, `POST …/images/{image_id}/discard` | FR-042, FR-043 |
| Changes | A job of the kind `edit_store` asks for one. `GET …/changes`, `GET …/changes/{change_id}`, `POST …/changes/{change_id}/accept`, `POST …/changes/{change_id}/discard` | FR-025 to FR-030 |
| Store | `GET …/store` says whether the store is created, and what is still missing | FR-021 |
| Previews | `POST …/previews`, with a `change_id` for a change that is ready, returns an owner-only address that works once, within a minute | FR-029, FR-031 |
| Versions | `GET …/versions` | FR-030, FR-032 |
| Deployments | `POST …/versions/{version_id}/deploy`, `GET …/deployments` | FR-032 to FR-035 |
| Test orders | `GET …/orders`, read-only | FR-041 |

- An edit or approval names the revision on screen, so a newer one is never overwritten or approved by mistake.
- `POST …/jobs` starts generation, regeneration of the brand or products, provisioning, or an edit. It
  returns at once with a job ID, and the workspace then checks the job's status. Images and product searches
  start the same way from their own routes.
- Calling `deploy` is the approval. It records who approved which version before queuing the deployment.

### Storefront API

Paths start with `/stores/{public_id}`.

| Operation | Returns | Requirements |
|-----------|---------|--------------|
| `GET …` | Public store name and currency | FR-023 |
| `GET …/products`, `GET …/products/{slug}` | Approved products, public fields only | FR-023, FR-024 |

**Carts and orders** are answered under `/shop-api` at a published store's own address. The program that shows stores
(`deployments/gateway.py`) answers them itself and never passes them to the store's code in the sandbox. That code, which
an agent may have written, therefore sees no cart token, name, or email address.

| Operation | Returns | Requirements |
|-----------|---------|--------------|
| `GET /shop-api/cart` | Items, current prices, total, `price_check` | FR-037, FR-038 |
| `PUT /shop-api/cart/items`, `DELETE /shop-api/cart/items`, each with a product and variant | Updated cart. The first `PUT` starts a cart. | FR-037 |
| `POST /shop-api/orders` | Test order confirmation | FR-038 to FR-040 |

- `GET …/images/{image_id}` returns a kept image. It belongs to the image module, not the commerce backend, and
  follows the same public and private rules as the catalog. A product's image is public only while its product is.
- The cart token travels in the `__Host-cart` cookie, never in the address, so it does not appear in web logs.
- One store accepts 600 cart changes and 30 orders a minute (proposed), and requests of at most 5 KB.
- There is no operation to list or look up orders.
- Requests are rate limited by store and by client. At published stores, the web server names the client. If it cannot, only
  the limits for the store count.
- Changes are accepted only from the store's own address. This limits misuse from other websites, but is not treated as
  access control.

**When the catalog is public**: a store's catalog is private until its owner approves the first deployment.
Access then opens so that the new deployment can be tested, and it closes again if that first deployment
fails. Before that, a preview gets the catalog only through Store Builder's own proxy, which reads one store and needs
no credential.
Previews show products but cannot create carts or orders. The store's `public_access` field records whether it is open.
During the test of a first deployment, `testing_until` opens the catalog instead, for at most five minutes. A crash can
therefore never leave an unpublished store open.

**How a storefront reads it**: the storefront's own server calls the Storefront API and passes on pictures. A shopper's
browser contacts only the store, so its security policy needs no other address. `STORE_API_URL` and `STORE_PUBLIC_ID`
say which store it shows. One
address may make 1,500 requests a minute, and one store may receive 3,000. The first number is high because a published
store reads the catalog from its own server, so one address stands for many shoppers. The counts are kept in the
memory of the one API program. A second copy of it would need shared counts.

### Shared API behavior

- Each error has a stable `code`, a plain `message`, `work_saved`, `next_action`, and a `job_id` when there is
  one (FR-036). It never contains a stack trace or secret.
- Requesting another user's record returns "not found", so the response does not reveal that it exists.
- Unknown fields are rejected in the Workspace API. The Storefront API ignores them, including any price.
- Requests that change data in the Workspace API are protected against cross-site request forgery.
- The API description is generated from the code and checked in contract tests.

## Store Isolation

Store separation is enforced by application code. MongoDB does not enforce it in shared collections, so layers 2 and 3
and the isolation tests carry most of the protection.

| Layer | Control |
|-------|---------|
| 1. API | The store is found from the session and workspace, or from `public_id`. A `store_id` sent by a client is never used. |
| 2. Data layer | All store data is reached through one data layer that is opened for a single store. It adds `store_id` to every read, write, and aggregation, and refuses to run without one. |
| 3. No direct access | An automated check blocks any use of the database driver outside the data layer. |
| 4. Database rules | Validators reject store-owned records without a `store_id`. The application's database user can read and write data but cannot change collections, validators, or indexes. |
| 5. Background work | A job's store is fixed when the job is created and cannot be changed by an agent. |

**Controlled exceptions**: signing in, listing a user's own workspaces, finding a store by `public_id`, and
claiming the next job all happen before a store is known. Each uses one narrow data-layer function that
returns only what that step needs, and no other code may skip the store filter.

LangGraph's checkpoint collections do not have a `store_id` field. Only the worker can read them, always by job
ID, and checkpoints hold references instead of content where possible. The owner's questions, answers, and change requests are
kept in them until the job ends. They are deleted when the job finishes or is cancelled.

**How it is tested**: an automated test creates two stores with every type of record. It then requests each
record using the other store's identity through both APIs, and through the data layer with the wrong store
set. The tests also fail if a store-owned collection lacks a `store_id` rule or index, or if any code outside the data
layer uses the database driver directly (NFR-003).

## Universal Repository Strategy

There is one storefront codebase, in `storefront/`. Stores differ in four layers:

| Layer | Contains | Changed by | Needs a new deployment |
|-------|----------|------------|------------------------|
| 1. Universal code | Pages, components, commerce client | Store Builder developers, through review | Yes |
| 2. Store configuration | Brand, layout options, page text | Store Builder agent or owner, after validation | Yes |
| 3. Accepted changes | One patch to the allowed frontend files, starting with the store's own design | Code agent, after checks and owner acceptance | Yes |
| 4. Live catalog | Products, prices, availability | Owner, through the commerce backend | No |

### Store configuration

| Section | Settings |
|---------|----------|
| `brand` | Name, tagline, description, color set, font from an approved list |
| `navigation` | Menu labels and order, from existing pages |
| `collections` | Name, address, and product IDs or a category for each |
| `home` | Which sections appear, their order, headings, featured product IDs, and optional hero and banner image references |
| `catalog` | Default sort order, and filters from product attributes and options |
| `pages` | About text and shopper notices |
| `commerce` | Currency display, delivery area text, and test-order checkout. Payment options do not exist. |
| `footer` | Short text |

`brand` is copied from the approved brand profile by code. Layout, such as products per row, is a design decision and is
part of the store's accepted changes.

The configuration is data, never code. It has a `schema_version` and is checked against a schema before it is
saved. The worker writes it into the store's build at a path the AI cannot edit, and the store's `public_id`
and the API address are supplied as public settings.

### Building a store version

1. Take the universal storefront at the version's recorded commit.
2. Add the store configuration.
3. Apply the store's patch, which holds all accepted changes combined.
4. Run the path, policy, type, and build checks.
5. Calculate a checksum of the source and compare it with the recorded one.

The checksum covers every file name and its contents, with the same line endings on every computer. A patch may only touch
normal `.tsx`, `.ts`, and `.css` files in the editable folders. Building needs Git and the project's history.

### Rules for change

- A new store starts from the latest reviewed storefront release.
- An existing store stays on its recorded commit. The MVP has no automatic upgrades, because a universal update
  could conflict with accepted changes.
- When a configuration changes, a new store version is created and must pass every check again.
- A useful change made for one store never flows back automatically. A developer must add it to the universal
  code through normal review.
- The Storefront API must keep working for every deployed storefront commit. During the MVP, fields can be added
  but not removed or given a new meaning within `/storefront/v1`.

## Security Boundaries

| Actor | Can read | Can change | Can never reach |
|-------|----------|------------|-----------------|
| **Store owner** | Own workspace, store, and test orders | Own brief, brand, products, approvals | Other owners' data, any Store Builder credential |
| **Shopper** | One store's public catalog and their own cart | Their own cart, one test order per cart | Drafts, other carts, any order list |
| **Model services** | The text or image sent with one request | Nothing. They return a result. | Database, secrets, orders, shopper details, the sandbox |
| **Marketplace search service** | Search words, or a secret link to one search photo | Nothing. It returns listings. | Database, secrets, orders, shopper details |
| **AI agents** | Only what their tools return for the job's store | Nothing directly. They return proposals, and the Code agent requests checked file writes. | Database, migrations, authentication, secrets, orders, shopper details |
| **Sandbox** | One store's frontend copy and public catalog fields | Files in its temporary folder | Internal services, credentials, other stores |
| **Live storefront** | Public catalog, the shopper's cart | Carts and test orders, through the Storefront API | Workspace API, database, deployment credential |
| **Worker** | The current job's store | That store's records, through backend functions | Other stores during that job |
| **Deployer** | Approved store versions | Deployment records and the public address | User passwords, shopper details |
| **Migration process** | Collections, validators, and indexes | Collections, validators, and indexes | Not available to the API, worker, or agents while running |

The worker, agents, and deployer share a process in the MVP, so their separation is enforced in code. The
sandbox is separated by isolation, and the database by its own access rules. Moving the deployer into its own
process would strengthen this and is worth considering before a public launch.

### Text safety

Names, descriptions, briefs, and edit requests are untrusted, whether written by a person or by AI. They are
stored as plain text, displayed as text and never as HTML, and passed to models as content instead of
instructions.

## Requirement Coverage

| Topic | Requirements | Defined in |
|-------|--------------|------------|
| Workspaces and brief | FR-001 to FR-006 | Store and Tenant Structure |
| Jobs and history | FR-007 to FR-012, FR-050, NFR-006, NFR-008 | Work and history, Record States |
| Brand | FR-013 to FR-015 | Brand and configuration |
| Products | FR-016 to FR-019, FR-024 | Product Data |
| Product discovery | FR-044 to FR-047 | Work and history, Product Data |
| Agent handoffs and initial design | FR-048, FR-049 | [agents.md](agents.md), Universal Repository Strategy |
| Store images | FR-042, FR-043 | Work and history, API Responsibilities |
| Provisioning and storefront | FR-020 to FR-023 | Universal Repository Strategy |
| Changes, previews, deployments | FR-025 to FR-036 | Record States, API Responsibilities |
| Cart and orders | FR-037 to FR-041 | Cart and Order Data |
| Access and isolation | NFR-001 to NFR-005 | Store Isolation, Security Boundaries |

**Provisioning twice** is safe because a workspace can have only one store, a product keeps its ID, and the
first store version is created only if none exists (FR-022).

## Accepted Decisions

| # | Decision | Why it matters |
|---|----------|----------------|
| 1 | Owners can see test orders in a read-only list | Without it, orders could be checked only in the database. |
| 2 | Shopper names and emails are deleted after 30 days | They are personal data, even in a demonstration |
| 3 | Edits to approved products go live at once | Fast and simple, but there is no separate review step for the owner's own edits |
| 4 | Currency cannot change once a catalog is approved | Avoids mixed currencies and price conversion |
| 5 | Shared collections with separation enforced in code | Simple, but a mistake in the data layer could expose data. One database per store is stronger but needs more setup. |
| 6 | Existing stores do not receive universal storefront updates | Keeps stores stable, but a security fix would need a manual process |
