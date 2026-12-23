# Research: Store Builder MVP

**Date**: 2026-12-23 | **Plan**: [plan.md](plan.md)

This records why the plan chose each approach. Facts from outside sources are linked. Items under
[Still to prove](#still-to-prove) have not been tested.

## 1. Running long jobs

- **Decision**: A worker process claims jobs from a MongoDB collection, using one atomic update per claim.
- **Rationale**: Jobs take minutes and must survive restarts. MongoDB is already required, and the
  expected load is small.
- **Alternatives considered**: Running work inside API requests (lost on timeout). Redis with a queue
  library (another service to operate, worth revisiting if load grows).

## 2. Agent orchestration and approvals

- **Decision**: LangGraph with its MongoDB checkpointer. Approval steps only wait, and steps that save
  data are safe to repeat.
- **Rationale**: LangGraph's documentation says that when a paused step resumes, it runs again from its
  beginning, and that pausing needs a checkpointer
  ([LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)). Work placed
  before the pause would otherwise be repeated.
- **Check first**: MongoDB documents this checkpointer with its ordinary Python client
  ([MongoDB and LangGraph](https://www.mongodb.com/docs/atlas/ai-integrations/langgraph/)). Its current
  asynchronous use was not confirmed, so experiment T007 must test it.
- **Alternatives considered**: One free-form agent (harder to control and test). A hand-written state
  machine (viable, but it departs from the baseline and rebuilds checkpointing).

## 3. Model access and structured output

- **Decision**: An internal gateway with OpenRouter as the first provider. Request schema-constrained
  output, require endpoints that support it, and validate again in Store Builder.
- **Rationale**: On OpenRouter, support depends on the endpoint, not only the model. The
  `require_parameters` setting limits routing to endpoints that support the request
  ([structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs)). OpenRouter also
  recommends checking the result, because strictness varies
  ([OpenRouter blog](https://openrouter.ai/blog/insights/confidence-thresholds-for-model-escalation-routing/)).
- **Alternatives considered**: Calling one provider directly (ties the product to it). Parsing free text
  (unreliable).

## 4. Sandbox isolation

- **Decision**: A replaceable sandbox provider. Hardened containers for local development, and gVisor or a
  microVM anywhere shared or hosted.
- **Rationale**: Ordinary containers share the host's kernel. Sources consistently recommend stronger
  isolation for untrusted code, with outbound network access blocked by default
  ([Fly.io](https://fly.io/learn/firecracker-vs-gvisor/),
  [Docker](https://www.docker.com/blog/comparing-sandboxing-approaches-ai-agents/),
  [Vercel](https://vercel.com/i/microvm-vs-container)). These companies sell related products, so their
  comparisons are not neutral. gVisor is proposed first because Firecracker needs hardware
  virtualization support that many cloud machines do not offer.
- **Alternatives considered**: Plain containers everywhere (weak boundary). A hosted sandbox service (less
  to operate, but adds a vendor and cost; it is the fallback if gVisor proves difficult).

## 5. Where the code agent runs

- **Decision**: The agent runs in the worker. The sandbox only holds files and runs checks.
- **Rationale**: Model credentials stay out of the sandbox, and each write passes through trusted code.
- **Alternatives considered**: Running a complete coding agent in the sandbox (needs credentials and
  network access there, and path rules become harder to enforce).

## 6. Store customization

- **Decision**: A store version is a storefront commit, a configuration, and one accepted patch.
- **Rationale**: This keeps one universal codebase, gives exact diffs, and makes versions rebuildable.
- **Alternatives considered**: A repository or branch per store (drifts from the universal codebase).
  Configuration only (cannot meet AX-06).

## 7. Store isolation

- **Decision**: Keep all stores in shared collections with a required `store_id`. Check ownership in the API, and
  send every query through one data layer that always adds the store filter.
- **Rationale**: MongoDB recommends shared collections for most workloads
  ([multi-tenant guidance](https://www.mongodb.com/docs/search/deployment/multi-tenant-architecture/)). In that
  model the separation is only logical and must be enforced by the application
  ([Atlas guidance](https://www.mongodb.com/docs/atlas/build-multi-tenant-arch/)).
- **Trade-off**: This is weaker than the PostgreSQL design it replaces, where the database itself refused
  cross-store access. Blocking direct database use and testing every collection make up part of the difference.
- **Alternatives considered**: A database per store with its own database user (stronger, and practical for a small,
  stable number of stores, but needs a separate connection and setup for each). It is the fallback if you want
  the database itself to enforce separation.

## 8. Previews

- **Decision**: Serve previews from the sandbox through an owner-only gateway on a separate origin.
- **Rationale**: Users do not have Vercel accounts, and each Vercel preview would use the deployment
  quota.
- **Alternatives considered**: Protected Vercel previews with
  [shareable links](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection)
  (workable, and the fallback if the gateway proves difficult, but anyone with the link could view it).

## 9. Vercel deployment

- **Decision**: One Vercel project per store, created through the API from uploaded files. Test the
  deployment first, then make it live.
- **Rationale**: The API accepts uploaded files without a Git connection
  ([create a deployment](https://vercel.com/docs/rest-api/deployments/create-a-new-deployment)). A
  "ready" status means only that the build finished, so Store Builder must also confirm the live URL.
- **Limits**: Hobby allows 100 deployments a day, compared with 6,000 on Pro
  ([limits](https://vercel.com/docs/limits)). Vercel's terms limit Hobby to personal or non-commercial use
  ([terms](https://vercel.com/legal/terms)). The exact definition of commercial use was not confirmed on
  an official page.
- **Alternatives considered**: One multi-tenant deployment for all stores (cannot isolate per-store code
  changes). Git-based deployment (needs a repository or branch per store).

## 10. Sign-in

- **Decision**: Email and password with server-side sessions in secure cookies, using a maintained
  password-hashing library.
- **Rationale**: Meets FR-001 with no extra vendor, and sessions can be ended immediately.
- **Alternatives considered**: A hosted sign-in provider (better account recovery, but adds a dependency).
  Tokens stored in the browser (harder to revoke and easier to steal).

## 11. Database

- **Decision**: MongoDB instead of the assignment's proposed PostgreSQL. Decided on 2026-12-23.
- **What it helps**: Briefs, brand profiles, store configurations, and agent output are nested documents with
  changing fields. Carts and orders can hold their items in one document. LangGraph has a MongoDB checkpointer.
- **What it costs**: No database-enforced store separation or links between records. Transactions need a replica set;
  a standalone server does not support them
  ([transactions](https://www.mongodb.com/docs/manual/core/transactions-production-consideration/)).
- **How the plan responds**: Collection validators
  ([schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/specify-json-schema/)), unique and
  partial indexes ([partial indexes](https://www.mongodb.com/docs/manual/core/index-partial/)), a store-scoped data
  layer, and isolation tests.
- **Alternatives considered**: PostgreSQL (the baseline, with stronger built-in isolation and links).
- **Still needed**: The reason for the change, in the project owner's own words. The assignment requires one.

## Versions

These were the latest published versions on 2026-12-23. They have not been tested together. Pin exact
versions during setup.

| Package | Latest | Requires |
|---------|--------|----------|
| Next.js | 16.5.3 | Node.js 20.9 or later |
| React | 19.3.1 | |
| TypeScript | 7.1.2 | |
| FastAPI | 0.168.4 | Python 3.11 or later |
| LangGraph | 1.3.6 | Python 3.11 or later |
| LangGraph MongoDB checkpointer | 0.5.1 | Python 3.11 or later |
| PyMongo | Not checked | |
| Playwright Test | 1.66.1 | |
| axe for Playwright | 4.14.1 | |

Python 3.13 and Node.js 24 are proposed instead of the newest releases to lower the chance of missing
package support. Setup must confirm this.

## Still to prove

These are the stage 0 experiments. Each needs a short written result before the related stage begins.

| Question | Passes when | Needed before |
|----------|-------------|---------------|
| Can the storefront build run in a locked-down sandbox, and later under gVisor on the chosen host? | A build finishes within the limits, and escape tests are blocked | Stage 3 |
| Can a Vercel deployment be tested before it goes live, using only the API? | A deliberately broken deployment never replaces the live one | Stage 4 |
| Do candidate models return valid brand and product data? | At least 9 of 10 example runs are valid within three attempts | Stage 2 |
| Does an edit fit in the proposed file set? | At least 8 of 10 example edits need only the writable folders | Stage 5 |
| Does an interrupted, approval-waiting job resume correctly with the MongoDB checkpointer? | Restarting at each step creates no duplicates | Stage 2 |

### Results

| Task | Date | Result |
|------|------|--------|
| T004, sandbox | 2026-12-23 | **Passed with a hardened Docker container.** The sample storefront built in 7 seconds with no network, 1 GB of memory, and only temporary folders writable. All 10 escape checks were blocked, and an endless loop and excessive memory use were both stopped. **gVisor was not tested.** It must be tested on the chosen host before anyone else uses the product. |
| T007, resume | 2026-12-23 | **Passed.** A job was killed at each of four steps and resumed in a new process, with both synchronous and asynchronous use (10 of 10 cases). Finished steps did not run again. The interrupted step did run twice, so **every step must be safe to repeat**. |

The scripts are in `experiments/`.
