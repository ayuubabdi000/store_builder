# Implementation Plan: Store Builder MVP

**Branch**: `001-store-builder-mvp` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-store-builder-mvp/spec.md`

**Status**: Approved to start on 2026-12-23. The stack and all performance numbers are proposals until reviewed.

## Summary

Store Builder turns a business brief into a deployed storefront. The plan uses the assignment's proposed
stack with two changes: MongoDB replaces PostgreSQL, and two open models running on Kaggle replace OpenRouter
for the MVP. Four design choices carry most of the weight:

1. **One API codebase, two processes.** A web process answers requests. A worker process runs agent,
   sandbox, and deployment jobs, so slow work never blocks the user.
2. **A store is data, not a fork.** Each store version is a universal storefront commit, a
   configuration, and a set of accepted frontend changes.
3. **Agents propose, application code decides.** Agents return structured proposals. Deterministic
   code validates, saves, builds, and deploys.
4. **The code agent never runs inside the sandbox or holds credentials.** It asks trusted code to read
   or write a file, and trusted code checks every request.

Background and alternatives for each choice are in [research.md](research.md). The commerce data model
and API responsibilities are in [platform.md](platform.md).

## Technical Context

**Language/Version**: Python 3.13 (API and worker), TypeScript on Node.js 24 LTS (workspace and
storefront)

**Primary Dependencies**: FastAPI, LangGraph with its MongoDB checkpointer, Pydantic, PyMongo, Next.js,
React

**Storage**: MongoDB, running as a replica set, for all records, job state, and store versions. No separate
queue or cache in the MVP.

**Testing**: pytest (API, agents, isolation), Playwright (end-to-end), axe (accessibility)

**Target Platform**: Linux containers for the API, worker, sandbox, and published storefronts.
Current desktop and mobile browsers.

**Project Type**: Web application with two frontends, one API, one worker, and a sandbox

**Performance Goals**: NFR-012 and NFR-013, all proposed targets until measured

**Constraints**: Frontend-only AI edits, strict store isolation, no secrets in prompts or sandboxes, at
most three attempts per agent step

**Scale/Scope**: A controlled demonstration: about 10 stores, 5 simultaneous users, and 2 jobs at once
(proposed)

Exact package versions will be pinned in lockfiles during project setup, after checking that they work
together. Versions seen on the plan date are listed in [research.md](research.md#versions).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How the plan meets it | Result |
|-----------|-----------------------|--------|
| I. Store Builder owns the commerce backend | Commerce is a module of the Store Builder API. All stores share one storefront codebase. | Pass |
| II. Frontend-only AI sandbox | A default-deny allowlist is enforced by trusted code before each write and again on the final diff. The sandbox holds no credentials. | Pass |
| III. Generated output is untrusted | Content passes schema and business checks. Code passes path, policy, type, and build checks before a user can accept it. | Pass |
| IV. Store isolation | Ownership checks in the API, plus one store-scoped data layer that every query must use, plus two-store tests. MongoDB does not enforce this itself, so the tests matter more. | Pass |
| V. Deterministic by default | AI is limited to the seven agents and image creation. Searches, prices, provisioning, builds, and deployment have no model calls. | Pass |
| VI. Specification before code | Requirements are traced in [Testing Strategy](#testing-strategy). One person owns every requirement and approved the start on 2026-12-23. | Pass |

**After design**: no principle is violated. The project owner approved the start
of implementation on 2026-12-23.

## Architecture

### System diagram

```mermaid
flowchart TB
    user(["User"])
    shopper(["Shopper"])

    subgraph TB1["1: Store Builder, trusted"]
        ws["User workspace<br/>Next.js"]
        api["Store Builder API<br/>FastAPI: auth, projects, jobs"]
        com["Commerce backend<br/>stores, products, cart, orders"]
        worker["Worker<br/>validation, provisioning, path checks"]
        sup["LangGraph supervisor<br/>plan, route, approval gates"]
        agents["Specialist agents<br/>Business, Brand, Product,<br/>Store Builder agent, Design, Code"]
        gw["Model gateway<br/>coding interface, image interface"]
        dep["Deployer<br/>tests, then moves the address"]
        shops["Shops gateway<br/>one web address per store"]
        prev["Preview gateway<br/>separate web origin"]
        db[("MongoDB<br/>users, stores, products, orders,<br/>jobs, checkpoints, versions")]
        repo[("Universal storefront<br/>Git repository")]
    end

    subgraph TB2["2: Sandbox, untrusted"]
        sb["Per-job sandbox<br/>frontend copy, build, preview server"]
        live["Live store<br/>one sandbox per published store"]
    end

    subgraph TB3["3: External providers"]
        market["Marketplace search<br/>Alibaba and 1688"]
        llm["Coding model service<br/>Qwen2.5-Coder-3B on Kaggle"]
        img["Image model service<br/>FLUX.2 klein 4B on Kaggle"]
    end

    user -->|"brief, edit request, approval"| ws
    ws -->|"authenticated requests"| api
    api -->|"commerce operations"| com
    api -->|"queued job"| db
    com -->|"store-scoped records"| db
    db -->|"claimed job"| worker
    worker -->|"job context"| sup
    sup -->|"delegated task"| agents
    agents -->|"structured proposal"| worker
    agents -->|"prompt and output schema"| gw
    gw -->|"prompt, no secrets"| llm
    worker -->|"search words or photo"| market
    market -->|"product listings"| worker
    worker -->|"image request"| gw
    gw -->|"image prompt or source image"| img
    worker -->|"validated records, diff, status"| db
    repo -->|"pinned commit"| worker
    worker -->|"files, checked writes"| sb
    sb -->|"changed files, check results"| worker
    ws -->|"owner opens preview"| prev
    prev -->|"proxied pages"| sb
    worker -->|"approved store version"| dep
    dep -->|"which version to show"| shops
    shops -->|"status, URL"| dep
    shopper -->|"visits live store"| shops
    shops -->|"approved source, page requests"| live
    live -->|"catalog, cart, test order"| com
```

The three outlined areas are the trust boundaries. The commerce backend is a module inside the Store Builder API, shown separately because it has its own
responsibilities. The worker, supervisor, agents, model gateway, and deployer run in the worker
process.

### Trust boundaries

| Boundary | What crosses it | Control |
|----------|-----------------|---------|
| Browser → Store Builder API | User input, approvals | Session check, workspace ownership check, input validation |
| Trusted services → sandbox | One store's frontend copy, checked file writes | No credentials sent. Path allowlist applied before writing. |
| Sandbox → trusted services | Changed files, check results | Treated as untrusted. Files are size-limited, and the diff is recalculated and rechecked outside the sandbox. |
| Trusted services → coding model service | Brief, brand, relevant frontend files | Encrypted connection and access token. No secrets, no other store's data, no shopper data |
| Coding model service → trusted services | Generated content or tool requests | Schema and business validation, per-agent tool permissions |
| Trusted services → image model service | Image description from approved brand and product data, or one of the store's own images | Same as above |
| Image model service → trusted services | One image file | Size limit, full decode, re-encoding without hidden data, owner approval |
| Trusted services → marketplace search | Search words, or a photo that the owner uploaded for searching | Provider key held only by the worker. The photo is re-encoded without hidden data, and shared through a secret link that expires. No customer or account data. |
| Marketplace search → trusted services | Listings and photo addresses | Schema check, treated as untrusted text. Photos are downloaded only from approved hosts, with size limits. |
| Shopper → shops gateway | Page requests | Only published stores answer. Cookies and addresses are not passed on, and responses get fixed security rules. |
| Live storefront → commerce backend | Public catalog reads, cart, test orders | Store resolved on the server, public fields only, rate limits |

### Artifacts passed between components

| Artifact | Produced by | Used by |
|----------|-------------|---------|
| Business brief and specification | User, Business agent | Brand, Product, and Store Builder agents |
| Brand profile | Brand agent, then user approval | Store Builder agent, Design agent, storefront |
| Product catalog | Product agent, then user approval | Store Builder agent, commerce backend, storefront |
| Product source records | Worker, from marketplace listings | Product review page. Never public. |
| Store images | Worker, through the image interface, then owner approval | Product catalog, store configuration, storefront |
| Store configuration | Store Builder agent, then validation | Provisioning, Design agent, storefront |
| Design instructions | Design agent | Code agent |
| Diff, summary, and check results | Worker (diff and checks), Code agent (summary) | User review |
| Store version | Worker, when the user accepts a change | Preview, deployer |
| Deployment record | Deployer | User workspace |

### Data stores

| Store | Holds | Notes |
|-------|-------|-------|
| MongoDB | Accounts, commerce data, store images, jobs, agent checkpoints, store versions, diffs, logs of key events | Source of truth |
| Git repository | Universal storefront code | Stores refer to a specific commit and never get their own fork |
| Sandbox disk | Temporary copy of one store's frontend | Deleted when the job and preview end |

## Component Responsibilities

| Component | Responsible for | Not responsible for |
|-----------|-----------------|---------------------|
| **User workspace** (Next.js) | Forms, review screens, job status, diff and preview display | Business rules, direct database access |
| **Store Builder API** (FastAPI) | Sign-in, authorization, projects, approvals, starting jobs, job status | Running slow work inside a request |
| **Commerce backend** (API module) | Stores, products, prices, carts, test orders | Agent logic |
| **Worker** | Running jobs, validating output, provisioning, path checks, diffs, versions | Approving anything on the user's behalf |
| **Supervisor and agents** (LangGraph) | Planning, content, design, and code proposals | Saving data directly, deploying |
| **Marketplace search** (worker module) | Text search, photo search, listing details, one replaceable adapter per provider | Choosing products, ordering, storing search photos for long |
| **Model gateway** | Calls to both model services, model selection, usage limits, usage records | Business validation |
| **Model services** (Kaggle, MVP only) | Running one model each and returning the result | Storing data, retries, deciding what to generate |
| **Sandbox** | Running builds, checks, and the preview server | Deciding which paths are allowed |
| **Preview gateway** | Showing a sandbox preview only to its owner | Public access |
| **Deployer** | Deployments, status, smoke test, the public address | Building unapproved versions |
| **Universal storefront** (Next.js) | Home, list, detail, cart, and test-order pages for any store | Holding secrets or authoritative prices |

## Technology Decisions

Two baseline components are replaced, both decided on 2026-12-23: MongoDB is used instead of PostgreSQL, and open
models running on Kaggle are used instead of OpenRouter. The last column records what this plan adds to or changes
from the baseline.

| Component | Decision | Why | Addition or clarification |
|-----------|----------|-----|---------------------------|
| Workspace | Next.js + TypeScript | Assignment baseline, shared skills with the storefront | None |
| API | FastAPI | Typed validation, same language as the agents | A worker process from the same codebase |
| Orchestration | LangGraph | Checkpoints and pause-for-approval are built in | MongoDB checkpointer |
| Text and code model | `Qwen/Qwen2.5-Coder-3B-Instruct`, 4-bit, on Kaggle (**changed from OpenRouter**) | Project decision. No external model API, key, or usage fee. | Serves all seven agents. Non-commercial license. Output is always validated again by Store Builder. |
| Image model | `black-forest-labs/FLUX.2-klein-4B`, on Kaggle | Creates and edits images with one model. Apache 2.0 license. | Called by the worker, not by an agent |
| Marketplace search | `MarketplaceSearch` interface with an API.SH adapter, and a fake for tests | One provider covers both marketplaces, and can still be replaced | Read-only. Not in the baseline, and requested by the project owner. |
| Database | MongoDB (**changed from PostgreSQL**) | Project decision. Briefs, brands, configurations, and orders fit naturally as documents. | Needs a replica set for transactions. Store isolation is enforced in application code. Also serves as the job queue. |
| Storefront | One Next.js codebase in this repository, under `storefront/` | One review process, and API and storefront change together | Extensions stored as patches per store |
| Sandbox | Hardened container behind a `SandboxProvider` interface | Works on developer machines and can be replaced | gVisor or a microVM required outside local development |
| Deployment | The project's own server, one sandbox per store (**changed from Vercel**) | Shoppers can reach it, and it uses the same sandbox as previews | A few stores per server |
| Sign-in | Email and password with server-side sessions | Simple, no extra provider | Password reset by email is not included |

## Agent Workflow

[agents.md](agents.md) defines the seven agents: their duties, inputs, outputs, handoffs, workflow, and LangGraph
design. This section covers only what the rest of the system needs.

### Flow

Business → Brand and Product in parallel → Store Builder agent → Design → Code. The supervisor starts each step, reviews
the content and the finished store, and sends problems back to the agent that owns the decision. The owner approves the
business specification, the brand and catalog, and the store. Creating, revising, and editing a store all use the same
graph. An edit starts from the finished results and reruns only what changes.

Provisioning runs before Design, so a working store in the standard design exists before any code is generated.
Deployment is not an agent workflow, so it is shown separately below.

### Agents and tool permissions

Permissions are enforced by a tool registry in application code. A tool that is not listed is not
offered to the model, and a call to it is denied and logged (FR-010).

| Agent | Structured output | Permitted tools |
|-------|-------------------|-----------------|
| Supervisor | `Plan`, `ReviewReport`, `RevisionRequest` | `read_job_state`, `delegate`, `request_revision`, `ask_owner` |
| Business | `BusinessSpec` | `read_brief` |
| Brand | `BrandProfile` | `read_business_spec`, `check_contrast` |
| Product | `Catalog`, `SourceRecord` | `read_business_spec`, `search_products_by_text`, `search_products_by_image`, `get_product_details`, `suggest_price`, `propose_catalog` |
| Store Builder agent | `StoreConfig` | `read_business_spec`, `read_brand`, `read_catalog`, `read_config_options` |
| Design | `DesignSpec`, or a clarifying question or refusal | `read_brand`, `read_config`, `list_files`, `read_file` |
| Code | `CodeChange` | `list_files`, `read_file`, `write_file`, `run_checks` |

The supervisor chooses only from the steps defined in `agents.md`. It cannot invent steps, skip an approval, or
start a deployment.

### Shared state

- Workflow state holds IDs, the current step, attempt counts, validation errors, and draft references.
- It never holds secrets or another store's data.
- Approved content is saved in Store Builder's own collections, which are the source of truth. LangGraph checkpoints
  are used only to resume a job.
- A paused LangGraph step runs again from its beginning when resumed. Approval steps therefore do
  nothing except wait, and every step that saves data is safe to repeat.
- Each job records the workflow version that started it, so a code change cannot silently resume it in a
  different workflow.

### Model gateway and structured output

- Agents call one internal interface: `generate(request)`, which holds the job ID, role, messages, output schema, and limits. The worker calls a
  separate one for images. Both are described in [Model Services](#model-services).
- The model for each agent is configuration, not code. In the MVP every agent uses the same coding model.
- The model service does not enforce the output schema. The prompt states the required structure, and Store
  Builder checks every response itself.
- Tokens, images, and GPU seconds are recorded per job. A job stops when it reaches its limit (NFR-014).

### Validation and retry

| Stage | Check | On failure |
|-------|-------|------------|
| Structure | Output matches its schema | Retry with the validation errors |
| Business rules | Required fields, price above zero, 6 to 12 products, valid colors, listing IDs that exist, claims found in the listing | Retry with the specific errors |
| Service error | Timeout, busy, or server error | Retry after a growing delay |
| Image | Decodes fully, correct size, not blank | Retry, then keep the placeholder |
| Not retryable | Refusal, invalid credential, usage limit reached | Stop immediately with a clear message |

Each time a step runs, it gets three attempts in total, whatever the cause (FR-009). A problem found later by another
agent or a review is a return, with its own limit of two for each agent and job (FR-048). Because of that shared limit,
the model gateway and HTTP client must not add hidden retries of their own.

### Which work uses AI

| AI | Deterministic code |
|----|--------------------|
| Turn a brief into a specification | Sign-in, permissions, form validation |
| Choose search terms and matching products | Run searches, remove unsuitable results, suggest prices |
| Write brand and product content | Save, version, and price data |
| Propose store configuration and design | Validate and provision the store |
| Interpret an edit request and write the change | Path checks, diff, build, preview |
| Create or change a store image | Build the image request, check and save the file |
| Summarize a change in plain language | Approvals, deployment, status, logs |

## Model Services

Store Builder uses two models for the MVP. They run in a Kaggle GPU notebook that the project owner starts by hand.
The agents and their responsibilities do not depend on which models are used.

| | Coding model service | Image model service |
|---|---|---|
| **Model** | `Qwen/Qwen2.5-Coder-3B-Instruct` | `black-forest-labs/FLUX.2-klein-4B` |
| **Used for** | Everything OpenRouter was planned to do: all text, structured output, and code for the seven agents | Brand images, product photos, hero images, promotional banners, and image editing |
| **Called by** | Agents, through the gateway | The worker, through the gateway |
| **Precision** | 4-bit. FP16 is used only for comparison. | FP16. The T4 is three to four times slower with the bfloat16 setting in the model's own example. |
| **GPU** | First T4 | Second T4 |
| **Measured** (T006) | About 13 seconds for a brand and 27 for six products, using 2 GB | 23 to 27 seconds per image, using about 9 GB |
| **License** | Qwen Research License: **non-commercial use only** | Apache 2.0 |

### Interfaces

Each interface has its own address, access token, limits, and adapter, so either model can be replaced alone.

| Interface | Operations | Adapters |
|-----------|------------|----------|
| `CodingModel` | `generate(request)` | `compatible` for an online service, `kaggle`, `stand_in` for development, and a fake for tests |
| `ImageModel` | `create(prompt, width, height, seed, limits)`, `edit(image, instruction, seed, limits)` | `kaggle` for the MVP, `stand_in` for development and tests, or `off` |

- `CODING_MODEL_PROVIDER` and `IMAGE_MODEL_PROVIDER` select the adapter. Moving to a hosted service later means
  adding an adapter and changing settings. No agent, workflow, or commerce code may mention Kaggle.
- Every adapter must pass the same contract tests.
- Requests carry a job ID and an access token. The services keep no prompts, images, or results.
- Adapters never retry. The shared limit of three attempts applies.
- Each service handles one request at a time. The gateway waits its turn, up to a time limit.

### Instructions that the tests showed matter

- **Code edits**: ask for the complete file and add "change only what is requested". This got 9 of 10 simple edits
  right, compared with 6 of 10 for find-and-replace steps. The Code agent's `write_file` tool therefore stays as planned.
- **Dropped code**: the model sometimes returns only the part it changed. The worker compares the new file with the old
  one and treats missing sections as a failed attempt.
- **Colors**: unreadable text colors were the usual mistake in brands. The specific error message fixed them on retry.
- **Images**: ask for no text and no labels. Otherwise the model draws nonsense words on products.

### Where images come in

1. After a brand or catalog draft exists, the owner can start an image job from its review page. It is an ordinary
   job, not an agent workflow.
2. Application code builds the image description from the brand and product data. For an edit, it sends the
   current image and the owner's request.
3. The worker checks the returned file, re-encodes it, and saves it as a draft (FR-042).
4. The owner keeps or discards it. A placeholder is used until an image is kept (FR-043).

Text generation never waits for images. Images are stored outside the commerce backend, which holds only a
reference to each one, as it already did.

### Connecting to an online text service

**Decided on 2026-12-25**: the owner uses an online service for text, because Kaggle did not work for them. The
`compatible` adapter keeps to the service's requests a minute, waits when the service asks for it, makes one attempt, and
logs only the short name of a problem. The service sees every brief and answer, so its privacy rules decide what may be
sent. The reasons and limits are in [research.md](research.md#3-model-access-and-structured-output).

### Connecting to Kaggle

The models were tested inside Kaggle. **Reaching them from the Store Builder backend has not been tested or settled.**
Kaggle's [acceptable use policy](https://www.kaggle.com/aup) prohibits "server farming" and activity unrelated to
data science, and it does not say whether a development backend may call a model in a notebook. Task T104 settles
this before the services are connected. The options, in order of preference:

1. **Kaggle Jupyter Server**: an option in the notebook editor's Run menu for connecting from outside. Its limits
   have not been checked.
2. **Tunnel**: the notebook opens an outgoing connection with an encrypted public address. Use it only if Kaggle
   confirms that it is allowed.
3. **Batch runs**: the worker submits a notebook run through Kaggle's official API and collects its results. This is
   the fallback. Each request would take minutes, because the models must load every time.

**Decided on 2026-12-23**: the owner chose the tunnel for their own short development sessions, without asking Kaggle
first. The risk is that Kaggle stops the notebook or limits the account. The notebook is in `model-services/`.

With any option, the interfaces stay the same.

- **Always**: short sessions, started and stopped by the owner, with a new random token each time.
- **Never**: keep-alive tricks, several accounts, or serving the public from Kaggle.

### Limits of Kaggle

| Limit | Effect on the MVP |
|-------|-------------------|
| About 30 GPU hours a week | Enough for development and demos, not for constant use |
| A session ends after 12 hours, or earlier when idle | The services are often off. Jobs then fail with a clear, retryable message. |
| The address and token change each session | The owner updates the address and token settings and restarts the worker |
| No uptime promise | **Kaggle is not production hosting.** Both models must move before anyone else relies on the product. |

Live stores do not call either model, so they keep working when Kaggle is off.

## Sandbox Boundary

### File policy

Everything is denied unless listed. Paths are resolved first, so `..`, absolute paths, and symbolic
links cannot escape.

| Path in `storefront/` | AI access | Reason |
|-----------------------|-----------|--------|
| `src/components/**` | Read and write | Reusable visual components |
| `src/sections/**` | Read and write | How each page section looks. Their order is configuration. |
| `src/styles/**` | Read and write | Styles and theme details. A store's own rules go into `store.css`, which is loaded last. The Code agent is told to leave the shared `globals.css` alone. |
| `src/app/**` | Read only | Routing and data loading |
| `src/lib/**` | Read only | Commerce API client and shared logic |
| `package.json`, lockfile, build and test configuration | Denied | Controls what code runs |
| `.env*`, `.git/**`, CI files, anything outside `storefront/` | Denied | Secrets, history, backend, database, authentication |

New files are allowed only as `.tsx`, `.ts`, or `.css` in the writable folders. Limits for one change
(proposed): 20 files and 200 KB.

### Code policy

An allowed file can still contain harmful code, so changed files are also checked for:

- Imports outside an approved list, including Node.js system modules
- Environment variable access, server actions, dynamic code execution, and raw HTML injection
- Network calls or external scripts that bypass the provided commerce client
- Styles that could hide or cover the test store notice: layers, addresses, and very high places on the page
- Names of the store's products, and prices, which must stay data
- Anything that asks for payment details. The test order form itself is in `src/app`, which no design can change.

The notice itself is in `src/lib`, so no change can remove it. After the build, one page of each kind is opened in the
sandbox. Each must work and contain the notice.

The storefront's protected configuration also sets a content security policy that limits connections to
the Store Builder API. The code policy reduces risk but cannot prove code is safe. Isolation is the main control.

### Runtime isolation

| Control | Setting |
|---------|---------|
| Lifetime | One sandbox per job, for one store, deleted afterwards |
| Identity | Non-root user, no added privileges, all optional capabilities removed |
| Filesystem | Read-only base image with dependencies preinstalled, one temporary work folder |
| Network | None at all. Files, page requests, and public catalog reads travel through one pipe that Store Builder controls. |
| Credentials | None. Store Builder reads the catalog for the sandbox, only ever for that one store. |
| Limits (proposed) | 2 CPU, 2 GB memory, 5 minutes per check run, 30 minutes per preview |
| Host isolation | gVisor or a microVM outside local development. A plain container shares the host kernel, so it is only acceptable on a developer's own machine. |

### Preview

The preview server runs the built store in the sandbox. The preview gateway checks that the viewer owns
the workspace, then forwards the page. It uses a separate web origin, so generated code cannot use the
workspace's session. An expired preview can be rebuilt from its recorded change.

The gateway is its own program, and each store version has its own web address below `PREVIEW_ORIGIN`. The workspace asks
for a signed link that works once within a minute, and the browser then keeps a cookie for 30 minutes. Every request
checks the signature, the owner's session, and the ownership again, so signing out closes the preview. Two previews run
at once, and a new one replaces the one that was used longest ago.

A check result comes from inside the sandbox, so harmful code could fake a pass. The isolation protects the platform, not
the result.

## Deployment Flow

```mermaid
flowchart LR
    gen["Generate change"] --> diff["Inspect diff"]
    diff --> check{"Validate<br/>and build"}
    check -->|"fail"| err["Show error<br/>nothing deployed"]
    check -->|"pass"| accept{{"User accepts change"}}
    accept --> ver[("Store version")]
    ver --> approve{{"User approves<br/>this version"}}
    approve --> upload["Start it in a sandbox,<br/>not yet public"]
    upload --> smoke{"Status ready and<br/>smoke test passes?"}
    smoke -->|"no"| keep["Report failure<br/>old version stays live"]
    smoke -->|"yes"| promote["Make live"]
    promote --> url["Report URL and status"]
```

Provisioning creates a store's first version after the same checks, so an uncustomized store enters this
flow at "Store version".

1. The API records the approval against one specific store version and queues a deployment job.
2. The deployer confirms that the version passed its checks and that the approval matches it.
3. It rebuilds the source from the recorded commit, configuration, and changes, and confirms its
   checksum matches the accepted version.
4. The shops gateway starts that version in its own sandbox, without a public address. The sandbox receives only
   the store's files and its public ID.
5. It polls for status. If the result is unknown, it shows "unknown, checking" and looks up the existing
   deployment before ever creating another.
6. A smoke test opens the home, list, and product pages and confirms the store ID and version.
7. It makes the deployment live, confirms the public URL, and only then reports success.

If the public URL then fails its test, it moves back to the earlier version. A job can be cancelled until step 7 begins.

**How a version proves what it is**: the deployer adds a small public file, `store-version.json`, with the store's
public ID and the version. It is not part of the version's checksum. The smoke test compares it first, so a sign-in page
or another store can never pass.

**How it stays off the public address**: the database says which version each address shows. A new version runs beside the
live one, and answers only the deployer, which proves itself with a signature. After the test, one change in the database
moves the address. The earlier version keeps running until the new one is confirmed, so moving back takes no time.

**Reproducibility**: a store version records the storefront commit, configuration, accepted patch,
checksum, and a catalog snapshot. The live store reads current product data from the commerce backend.
The snapshot is used only to rebuild or inspect a past version.

## Failure Handling

| Failure | Behavior | What the user sees |
|---------|----------|--------------------|
| Invalid model output | Up to three attempts, nothing invalid saved as content | Which step failed, with a retry button |
| Coding model service off or unreachable | Delayed retries, then stop | The AI service is off and saved work is safe |
| Image service off, or unusable image | Up to three attempts, then keep the placeholder | The image was not created, with a retry button |
| Marketplace search off, or too few results | Up to three attempts, then ask the owner | Choices: widen the plan, continue with fewer, or use samples |
| Initial design or code fails | Up to three attempts, then keep the standard design | The store works, and its own design was not applied |
| Worker stops mid-job | Its claim ends within 30 seconds (proposed), and another worker resumes from the last checkpoint. After three such stops, the job fails. | Status continues, or a clean failure |
| Provisioning interrupted | Repeat uses the same store and records | One working store |
| Check or build fails | Up to three attempts, then discard the draft | Failed check and a readable error |
| Protected change requested | Refused, and blocked again at the path check | Why it is not allowed |
| Deployment fails | Previous version stays live | Failure reason and a retry button |

Errors have a stable code and job ID. Full details go to structured logs with secrets removed, not to the
user.

## Testing Strategy

| Level | Covers | When it runs |
|-------|--------|--------------|
| Unit | Validation rules, path and code policy, totals | Every change |
| Contract | API responses, agent schemas, storefront's use of the API | Every change |
| Integration | Database, isolation, jobs, retries, resume | Every change |
| Security | Sandbox escape attempts, cross-store access, secret scan | Every change to those areas, and before release |
| End-to-end | The complete journey with a fake model and a fake deployment provider | Before merging |
| Live checks | Real models on Kaggle, and the real server, with the example store | Before a demo or release |
| Model evaluation | Example briefs and the 10 agreed edit requests | When a model or prompt changes |

Automated tests use a fake model with recorded good, invalid, and hostile responses. This makes failures
repeatable and does not use up GPU hours on every change. The same applies to a fake image model.

### Acceptance test map

| ID | Main test |
|----|-----------|
| **AX-01** | Submit briefs with each required field missing, then a valid one |
| **AX-02** | Generate brands for two stores and confirm structure and ownership |
| **AX-03** | Return invalid products from the fake model and confirm rejection, then three attempts at most |
| **AX-04** | Provision two stores from one commit, interrupt one, and retry |
| **AX-05** | Request every store-owned record type using the other store's identity and expect nothing |
| **AX-06** | Run a valid edit and compare the diff to the actual changed files |
| **AX-07** | Submit a change that breaks the build and confirm it cannot be accepted or deployed |
| **AX-08** | Open a preview as its owner, as another user, and signed out |
| **AX-09** | Publish a store on the server and load the URL, then simulate a failure with a store already live |
| **AX-10** | Have the fake model write to every protected path, including `..` and symbolic link tricks |
| **AX-11** | Place a test order with an altered price and a duplicate submission, and confirm one correct order |

Accessibility (NFR-009) and screen sizes (NFR-010) are checked in the end-to-end tests. Response times
(NFR-012, NFR-013) and deployment reliability (NFR-011) are measured in live checks and then used to
revise the proposed targets. Step-by-step validation is in [quickstart.md](quickstart.md).

## Delivery Sequence

Each stage ends with something that can be shown. Estimates and owners belong in `tasks.md`.

| Stage | Result | Stories |
|-------|--------|---------|
| 0. Risk checks | Small experiments prove the sandbox, hosting, and structured output choices | None |
| 1. Foundation | Sign-in, workspaces, brief, database isolation, job runner | 1 |
| 2. Content | Brand and catalog generation with approvals | 2 |
| 3. Storefront | Two different stores provisioned and previewed | 3 |
| 4. Deployment | An uncustomized store goes live | 5 |
| 5. Design and editing | A design for each store, and plain-language edits with checks and preview | 4 |
| 6. Orders | Cart and unpaid test orders | 6 |
| 7. Hardening | All acceptance tests pass, and targets are measured | All |

Deployment comes before design and editing because it completes a simple end-to-end path early. Until stage 5, new
stores use the standard design. Isolation and
sandbox tests are written with their features, not left to stage 7.

## Risks

| Risk | Likelihood | Impact | Response | First sign |
|------|------------|--------|----------|------------|
| Sandbox isolation is hard to set up in the hosting environment | Medium | High | Test in stage 0, and keep the provider replaceable | Stage 0 experiment fails |
| Generated code passes checks but is harmful | Low | High | Isolation, no secrets, code policy, content security policy, user review | Policy violations in logs |
| Edit quality is too low | Medium | High | Small design system, limited file set, model evaluation | Below 8 of 10 example edits |
| Store data leaks | Medium | High | One data layer that always adds the store filter, a check that blocks direct database use, and two-store tests | Any isolation test failure |
| MongoDB is not run as a replica set | Medium | Medium | Local setup and startup checks require one, because test orders need transactions | Startup check fails |
| Published stores use up the server's memory | Medium | High | At most five stores, 1 GB each, and they are the first to end when memory runs out | Stores that restart |
| The one server stops, and all stores with it | Medium | High | Stores start again by themselves. Backups are made every night. | The stores do not answer |
| Models return invalid structures | Medium | Medium | Validation, retries, configurable model | Rising retry rate |
| Weekly GPU hours run out | Medium | Medium | Per-job limits, fake models in tests, sessions stopped after use | Kaggle's quota display |
| Kaggle does not allow the connection, or changes its rules | Medium | High | Settle it in T104, with batch runs as the last fallback. Replaceable adapters. | A warning from Kaggle |
| The small coding model is too weak for some work | High | High | Short, focused prompts, validation, retries, and evaluation. A larger model can be chosen in settings. | Below 9 of 10 valid outputs, or 8 of 10 edits |
| The coding model's license forbids commercial use | Certain | High | Use it only for this non-commercial MVP. Replace it before any commercial use. | Plans to charge or sign up real customers |
| API.SH stops, changes, or costs more than expected | Medium | High | A replaceable adapter, a limit on searches per job, samples as a fallback | Failed searches, or free calls running out |
| Supplier photos or designs infringe someone's rights | Medium | High | Owner confirmation, original text, generated or placeholder photos | A complaint |
| Seven agents cause many model calls on a small model | Medium | Medium | Short prompts, fixed steps in code, reruns limited to affected work | Jobs near their usage limit |
| Generated images are misleading or unsuitable | Medium | Medium | Owner approval, sample notice, no text or logos requested | Discarded images |
| Universal storefront updates conflict with accepted changes | Medium | Medium | Stores stay on their recorded commit; no automatic upgrades in the MVP | Patch does not apply |
| Scope grows beyond what the owner can check | Medium | High | Build the smaller demo in `tasks.md` first; finish and try each stage before the next | Unchecked features pile up |
| No person reviews the AI-written code, so hidden faults are easier to miss | High | High | Tests written first, security tests, a separate AI review pass, and owner testing. Get an expert security review before real customers use it. | Bugs found after merging |

## Accepted Decisions

The project owner accepted these on 2026-12-23.

| # | Decision | If you decide otherwise |
|---|--------------------|-------------------------------|
| 1 | Stores run on Store Builder's own server | A hosting company adds an account, a token, and addresses that some shoppers cannot open |
| 2 | Owners can see test orders in a simple read-only list | Remove FR-041, one screen, and one API operation |
| 3 | Email and password sign-in without email-based reset | A hosted sign-in provider replaces the session module |
| 4 | Hardened Docker container on the owner's computer, and gVisor or stronger once hosted | A hosted sandbox service replaces the provider implementation and adds a vendor |
| 5 | Storefront lives in this repository | A separate repository needs its own releases and compatibility checks |
| 6 | Both models run on Kaggle for the MVP, with no external model API | A hosted service needs a new adapter, an account, and a budget |

**Database change**: the assignment asks for changes to the baseline to be recorded and justified. The change is
recorded here and in [research.md](research.md#11-database). The reason for choosing MongoDB still needs to be
added before the final review.

**Model change**: the assignment proposes OpenRouter or another provider-neutral adapter. The project now uses its
own adapters with two open models. The reasons and test results are in
[research.md](research.md#3-model-access-and-structured-output).

**Marketplace search**: the assignment excludes external commerce-platform integrations and market research agents. The
project owner added read-only product discovery on 2026-12-23. Stores still depend only on Store Builder's backend, and
no agent analyzes markets or trends.

**Deployment change**: the assignment names Vercel. The project owner replaced it with their own server on 2026-12-24.
A test with a real account worked, but the owner could not open any `*.vercel.app` address, on Wi-Fi or on mobile data.
Shoppers in the same places could not either. The server already ran every preview in a sandbox, so it could show
published stores in the same way. The cost is that one server holds only a few stores, and stops them all if it stops.
Details are in [research.md](research.md#9-publishing).

**Hosting**: published stores need a server that is always on. Photo search needs one too, because API.SH fetches the photo from a link. The project
owner chose their own Hostinger server with Dokploy on 2026-12-24.

**How the server is arranged** (`infra/server/`):

- **Control of Docker**: whoever controls Docker controls the whole server. Only the sandbox runner does. It has no
  secrets and no internet access, and starts only three fixed kinds of sandbox. The worker, the preview gateway, and the shops gateway ask it.
- **Database**: it is on a network without internet access. The programs, the migrations, and the backups each have their
  own user with only the rights they need.
- **Certificates**: Dokploy's web server gets them for the workspace and the API. Each preview and
  each published store has its own address, so Caddy gets a certificate the first time a real one is opened. One
  certificate for all would need a key to the owner's whole hosting account. The limit is 50 new addresses a week.
- **Published stores**: at most five, each with 1 GB of memory. A running store uses about half of that. If the server
  runs out of memory, sandboxes end first, so that the owner's other apps go on.
- **Storefront versions**: the server gets the newest storefront only, and keeps a copy of every one it has used, so
  that old store versions can still be rebuilt exactly.
- **Backups**: made every night, tested by restoring them, and kept for 14 days on the same server. A copy elsewhere is
  up to the owner.
- **Accounts**: only the emails that the owner lists can create one.

**Shared domain**: published stores, previews, and the owner's other apps are all below `garaadcommerce.tech`. Fixed
security rules keep a store's pages from contacting anything but the store itself. Before real customers, stores should
move to a domain of their own, because a browser treats names below one domain as related.

## Project Structure

### Documentation (this feature)

```text
specs/001-store-builder-mvp/
├── spec.md              # Product requirements
├── plan.md              # This file
├── agents.md            # The seven agents, handoffs, and workflow
├── research.md          # Decisions, alternatives, and sources
├── quickstart.md        # How to validate the finished MVP
├── platform.md          # Commerce data model and API responsibilities
├── tasks.md             # Tasks, owners, and estimates
└── checklists/
    └── requirements.md
```

Spec Kit normally also creates `data-model.md` and `contracts/`. The assignment puts that content in
`platform.md`, so this project keeps it there and avoids two versions of the same information.

### Source Code (repository root)

```text
apps/
├── api/
│   ├── src/store_builder/
│   │   ├── auth/            # Accounts, sessions
│   │   ├── workspaces/      # Workspaces, briefs, approvals
│   │   ├── commerce/        # Stores, products, carts, orders
│   │   ├── jobs/            # Queue, worker entry point, status
│   │   ├── agents/          # Workflows, agents, tool registry, schemas
│   │   ├── models_gateway/  # Coding and image interfaces, adapters, limits
│   │   ├── marketplace/     # Text and photo search, adapters, normalization
│   │   ├── images/          # Image jobs, checks, storage, and approval
│   │   ├── sandbox/         # Provider interface, path and code policy
│   │   ├── previews/        # Preview gateway
│   │   ├── deployments/     # Publishing, and the shops gateway
│   │   └── core/            # Configuration, database, logging, errors
│   ├── migrations/          # Collections, validators, and indexes
│   └── tests/               # unit/, contract/, integration/, security/
└── workspace/
    ├── src/
    └── tests/
storefront/
├── src/
│   ├── app/                 # Routes (AI read only)
│   ├── components/          # AI editable
│   ├── sections/            # AI editable
│   ├── styles/              # AI editable
│   └── lib/                 # Commerce client (AI read only)
└── tests/
model-services/              # Kaggle notebook that runs both models, for the MVP only
sandbox/                     # Sandbox image and check runner
infra/                       # Local development setup, and server/ for the hosted copy
experiments/                 # Temporary risk checks, removed before acceptance
docs/                        # Measurements and acceptance record
tests/
├── e2e/
└── evaluation/              # Example briefs and edit requests
```

**Structure Decision**: One repository with three deployable parts (API and worker, workspace,
storefront) plus the sandbox image. This matches the assignment's single shared repository. The sandbox
receives only a copy of `storefront/`, never the whole repository.

## Complexity Tracking

There are no constitution violations. These additions go beyond the simplest possible design:

| Addition | Why Needed | Simpler Alternative Rejected Because |
|----------|------------|--------------------------------------|
| Separate worker process | Jobs take minutes and must survive a closed browser or restart | Running jobs inside web requests would time out and lose work |
| Store-scoped data layer as well as API checks | A single missed filter would expose another store's data, and MongoDB would not stop it | Writing the store filter by hand in each query is easy to forget |
| Preview gateway on a separate origin | Generated code runs in the user's browser | Showing it on the workspace's origin could expose the user's session |
