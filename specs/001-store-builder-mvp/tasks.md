# Tasks: Store Builder MVP

**Input**: Design documents from `/specs/001-store-builder-mvp/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [agents.md](agents.md), [platform.md](platform.md), [research.md](research.md), [quickstart.md](quickstart.md)

**Status**: Approved to start on 2026-12-23. The smaller demo (M6) is built first. This is a solo project. An AI coding agent writes the code, and the project owner makes the
decisions and tests the result. Estimates are proposals.

**Tests**: Included, because the assignment requires testable acceptance criteria. Write each story's tests
first and confirm that they fail before building the feature.

**Organization**: Tasks are grouped by user story, in the delivery order set by `plan.md`.

## Summary

| | |
|---|---|
| **Tasks** | 118 |
| **Full MVP** | About 13 hours of agent working time |
| **Smaller demo** (M6) | About 10 hours of agent working time |
| **Project owner** | About 8 hours of decisions, review, and testing, plus account setup |

Agent time is a rough estimate that has not been measured, and fixing unexpected problems could double it. The
calendar time will be longer. It depends on usage limits, account setup, and how quickly decisions are made. See
[Smaller demo](#smaller-demo) for what it leaves out.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Does not depend on another task in its phase, so it can be done in any order
- **[Story]**: The user story the task belongs to
- Tasks T104 and later were added after the first numbering, so they appear out of order
- The line under each task gives its work area, estimated time, prerequisites, and requirements

## Owners

One person owns every task and requirement. The AI coding agent carries out the work, except for tasks marked
"owner", which need the project owner.

| Work area | Covers | Requirement areas | Estimate | Owner |
|------|-----------------|-------------------|----------|-------|
| **Backend** (BE) | API, database, commerce, jobs | FR-001 to FR-006, FR-012, FR-050, FR-014, FR-015, FR-018 to FR-022, FR-024, FR-030, FR-032, FR-033, FR-035, FR-037 to FR-041, FR-047, NFR-001, NFR-002, NFR-006 to NFR-008 | 4.15 hours | ayuubabdi000 |
| **AI** (AI) | Agents, model gateway, model services, evaluation | FR-007 to FR-011, FR-013, FR-016, FR-017, FR-025, FR-027, FR-042 to FR-046, FR-048, FR-049, NFR-014 | 3.5 hours | ayuubabdi000 |
| **Frontend** (FE) | Workspace and universal storefront | FR-023, FR-029, FR-036, NFR-009, NFR-010 | 3.05 hours | ayuubabdi000 |
| **Platform and security** (PL) | Sandbox, previews, publishing, CI | FR-026, FR-028, FR-031, FR-034, NFR-003 to NFR-005, NFR-011 to NFR-013 | 2.75 hours | ayuubabdi000 |
| **Project lead** (LD) | Decisions, reviews, acceptance | None directly | 8.25 owner hours | ayuubabdi000 |

## Milestones

| Milestone | Ends with | Shows | Agent time | Running total |
|-----------|-----------|-------|--------|-------------|
| **M1** | Phase 1 | Documents agreed, risks tested, project ready | 1.1 hours | 1.1 hours |
| **M2** | Phase 2 | Secure foundation | 1.6 hours | 2.7 hours |
| **M3** | Phase 3 | Brief captured (AX-01) | 0.6 hours | 3.2 hours |
| **M4** | Phase 4 | Brand and catalog approved (AX-02, AX-03) | 3.8 hours | 7.0 hours |
| **M5** | Phase 5 | Two separate stores previewed (AX-04, AX-05) | 2.2 hours | 9.2 hours |
| **M6** | Phase 6 | **First complete demo**: brief to live store (AX-09) | 0.9 hours | 10.1 hours |
| **M7** | Phase 7 | Plain-language edits (AX-06 to AX-08, AX-10) | 1.8 hours | 11.8 hours |
| **M8** | Phase 8 | Test orders (AX-11) | 0.9 hours | 12.8 hours |
| **M9** | Phase 9 | **MVP accepted** | 0.7 hours | 13.4 hours |

Times cover agent work only, with the phases done in order. Milestones M1 and M9 also need the owner's time.

---

## Phase 1: Review Gate, Risk Checks, and Setup

**Purpose**: Agree on the documents, test the riskiest assumptions, and create the project.

The risk checks (experiments) are small, temporary, and may start before sign-off because they inform it.
Setup and everything after it waits for sign-off.

- [x] T001 [P] Settle every open decision and update `specs/001-store-builder-mvp/spec.md`, `plan.md`, and `platform.md`
  - LD · owner, about 1 hour · after nothing
- [x] T002 Choose the full MVP or the smaller demo first, and record the choice in `specs/001-store-builder-mvp/tasks.md`
  - LD · owner, about 0.25 hour · after T001
- [x] T003 Review all the documents together, then record sign-off and the ratification date in `.specify/memory/constitution.md`
  - LD · owner, about 2 hours · after T001, T002
- [x] T004 [P] Experiment: build a sample storefront in a hardened container with limits and blocked network in `experiments/sandbox/`, and record the result in `research.md`
  - PL · about 12 min · after nothing · NFR-004
- [x] T005 [P] Experiment: test a Vercel deployment before making it live, through the API only, in `experiments/vercel/`, and record the result in `research.md`. It passed, and Vercel was then replaced by our own server.
  - PL · about 9 min · after nothing · AX-09
- [x] T006 [P] Experiment: run both models on a Kaggle GPU, and get valid brand and product data, in `experiments/models/`, and record the result in `research.md`
  - AI · about 9 min · after nothing · FR-008
- [x] T007 [P] Experiment: restart a LangGraph job with the MongoDB checkpointer at each step, including while waiting for approval, in `experiments/resume/`, and record the result in `research.md`
  - AI · about 6 min · after nothing · NFR-007
- [ ] T008 [P] Experiment: check that 10 example edits fit the writable folders, in `experiments/edits/`, and record the result in `research.md`
  - FE · about 6 min · after nothing · FR-026
- [x] T111 [P] Experiment: check the seven-agent routing from `agents.md` with stand-in agents in LangGraph, in `experiments/agents/`, and record the result in `research.md`
  - AI · about 6 min · after nothing · FR-007, FR-048
- [x] T009 Create the folder structure from `plan.md`, plus `.gitignore` and `.env.example` with variable names only
  - PL · about 3 min · after T003 · NFR-005
- [x] T010 Set up the API project with pinned dependencies in `apps/api/pyproject.toml` and its lockfile
  - BE · about 3 min · after T009
- [x] T011 Set up the workspace app with pinned dependencies in `apps/workspace/package.json` and its lockfile
  - FE · about 3 min · after T009
- [x] T012 Set up the storefront app with pinned dependencies in `storefront/package.json` and its lockfile
  - FE · about 3 min · after T009
- [x] T013 Create the local MongoDB replica set and service setup in `infra/compose.yaml`
  - PL · about 3 min · after T009
- [x] T014 Add linting, type checks, tests, and secret scanning in `.github/workflows/ci.yml`
  - PL · about 6 min · after T010, T011, T012 · NFR-005

**Checkpoint**: The documents are signed off, the experiments have written results, and an empty project passes CI.

---

## Phase 2: Foundation

**Purpose**: Build what every story needs. No story work starts until this phase is complete.

- [x] T015 [P] Add configuration and structured logging that removes secrets in `apps/api/src/store_builder/core/config.py` and `apps/api/src/store_builder/core/logging.py`
  - BE · about 6 min · after T010 · NFR-005, NFR-006
- [x] T016 [P] Add the shared error format from `platform.md` in `apps/api/src/store_builder/core/errors.py`
  - BE · about 3 min · after T010 · FR-036
- [x] T017 Build the store-scoped data layer, startup replica set check, and separate application and migration users in `apps/api/src/store_builder/core/database.py` and `apps/api/migrations/run.py`
  - BE · about 12 min · after T015, T013 · NFR-003
- [x] T018 Create the users, sessions, workspaces, stores, briefs, jobs, and events collections with validators and indexes, following `platform.md`, in `apps/api/migrations/0001_foundation.py`
  - BE · about 9 min · after T017 · FR-002, FR-012, NFR-003
- [x] T019 Write the two-store isolation tests, and the checks for unprotected collections and direct database use, in `apps/api/tests/security/test_store_isolation.py` and `apps/api/tests/conftest.py`
  - PL · about 9 min · after T018 · NFR-002, NFR-003, AX-05
- [x] T020 Record jobs, approvals, denials, and deployments in `apps/api/src/store_builder/core/events.py`
  - BE · about 3 min · after T018 · NFR-006
- [x] T021 Implement registration, sign-in, sign-out, and sessions in `apps/api/src/store_builder/auth/`, with tests in `apps/api/tests/integration/test_auth.py`
  - BE · about 12 min · after T018, T016 · FR-001, NFR-001
- [x] T022 Implement the workspace ownership check used by every route in `apps/api/src/store_builder/workspaces/access.py`
  - BE · about 6 min · after T021 · NFR-002
- [x] T023 Implement job claiming, expiry, and one job per store in `apps/api/src/store_builder/jobs/queue.py` and `apps/api/src/store_builder/jobs/worker.py`
  - BE · about 12 min · after T018, T020 · FR-012, NFR-007
- [x] T024 Add routes to start jobs, read their status, and cancel them in `apps/api/src/store_builder/jobs/routes.py`
  - BE · about 3 min · after T023, T022 · FR-011, FR-012, FR-050
- [x] T025 [P] Create a fake model with good, invalid, and hostile responses in `apps/api/tests/fakes/`
  - AI · about 6 min · after T010
- [x] T026 Build the app layout, API client, and sign-in pages in `apps/workspace/src/app/` and `apps/workspace/src/lib/api.ts`
  - FE · about 12 min · after T011, T021 · FR-001, FR-003

**Checkpoint**: A user can sign in, a test job runs and survives a worker restart, and the isolation tests pass.

---

## Phase 3: User Story 1 - Create a workspace and submit a brief (Priority: P1)

**Goal**: A signed-in user creates a workspace and saves a valid brief.

**Independent Test**: Submit incomplete and complete briefs, sign in again, and confirm the complete brief was
saved.

The AI-written brief summary (FR-006) is built in User Story 2, where the agents are introduced.

- [x] T027 [P] [US1] Write tests for workspace privacy and each brief field rule in `apps/api/tests/integration/test_briefs.py`
  - BE · about 3 min · after T022 · AX-01
- [x] T028 [US1] Implement creating, listing, and opening workspaces, each with one store, in `apps/api/src/store_builder/workspaces/service.py` and `apps/api/src/store_builder/workspaces/routes.py`
  - BE · about 6 min · after T027 · FR-002, FR-003
- [x] T029 [US1] Implement saving, validating, and submitting a brief, following `platform.md`, in `apps/api/src/store_builder/workspaces/briefs.py`
  - BE · about 6 min · after T028 · FR-004, FR-005
- [x] T030 [US1] Build the workspace list and creation pages in `apps/workspace/src/app/workspaces/`
  - FE · about 6 min · after T026, T028 · FR-002, FR-003
- [x] T031 [US1] Build the guided brief form with a message for each field in `apps/workspace/src/app/workspaces/[id]/brief/`
  - FE · about 9 min · after T030, T029 · FR-004, FR-005
- [x] T032 [US1] Add the brief journey to `tests/e2e/brief.spec.ts`
  - FE · about 3 min · after T031 · AX-01

**Checkpoint**: AX-01 passes.

---

## Phase 4: User Story 2 - Generate and approve a brand and catalog (Priority: P1)

**Goal**: Store Builder generates a brand, and finds and prepares a catalog, that the owner can edit, regenerate, and approve.

**Independent Test**: Start from a saved brief, generate content, edit a product, and approve. Repeat with
invalid model output and confirm none of it is saved as content.

- [x] T033 [P] [US2] Write tests for valid, invalid, and always-failing model output in `apps/api/tests/integration/test_generation.py`
  - AI · about 6 min · after T025, T024 · AX-02, AX-03
- [x] T034 [P] [US2] Create the brand profile, product, product source, search result, and approval collections with the rules in `platform.md` in `apps/api/migrations/0004_content.py`
  - BE · about 6 min · after T018 · FR-014, FR-017, FR-046, FR-047
- [x] T035 [P] [US2] Implement the `CodingModel` interface, its Kaggle adapter, usage limits, and contract tests, with no hidden retries, in `apps/api/src/store_builder/models_gateway/`
  - AI · about 12 min · after T006, T015, T025 · FR-008, FR-009, NFR-014
- [x] T104 [P] [US2] Confirm with Kaggle how the backend may reach a notebook, choose and test one of the connection methods in `plan.md`, and record the answer in `research.md`
  - LD · owner, about 0.5 hour · after nothing · NFR-005
- [x] T105 [US2] Build the notebook that runs each model as a separate service with its own access token, and its instructions, in `model-services/`
  - Modal replaced the notebook on 2026-12-24 (`modal_app.py`). It was not yet run there.
  - AI · about 12 min · after T006, T104 · NFR-005, NFR-014
- [x] T106 [US2] Implement the `ImageModel` interface, its Kaggle adapter, a fake, and contract tests in `apps/api/src/store_builder/models_gateway/images.py`
  - AI · about 6 min · after T035 · FR-042, FR-043, NFR-014
- [x] T107 [US2] Create the store image collection with the rules in `platform.md` in `apps/api/migrations/0006_images.py`
  - BE · about 3 min · after T034 · FR-042, NFR-003
- [x] T108 [US2] Implement image jobs, file checks, storage, keeping, discarding, and the public route in `apps/api/src/store_builder/images/`, with tests in `apps/api/tests/integration/test_images.py`
  - BE · about 12 min · after T106, T107, T023, T022 · FR-042, FR-043, NFR-004
- [x] T036 [US2] Define the structured output of every agent, the handoff envelope, and the revision request from `agents.md`, in `apps/api/src/store_builder/agents/schemas.py`
  - AI · about 6 min · after T033 · FR-008, FR-048, FR-013, FR-017
- [x] T037 [US2] Implement the tool registry that denies and logs unlisted tools in `apps/api/src/store_builder/agents/tools.py`
  - AI · about 6 min · after T036, T020 · FR-010, AX-10
- [x] T038 [US2] Implement the supervisor, its routing, the workflow graph, checkpoints, retries, return limits, and approval pauses in `apps/api/src/store_builder/agents/supervisor.py` and `apps/api/src/store_builder/agents/graph.py`
  - AI · about 15 min · after T035, T037, T023, T007, T111 · FR-007, FR-048, FR-009, FR-011, NFR-007
- [x] T039 [US2] Implement the Business agent, including its questions and product plan, in `apps/api/src/store_builder/agents/business.py`
  - AI · about 6 min · after T038, T029 · FR-006
- [x] T040 [US2] Implement the Brand agent in `apps/api/src/store_builder/agents/brand.py`
  - AI · about 6 min · after T038 · FR-013
- [x] T112 [P] [US2] Open an API.SH account, and put its key in `.env` as `MARKETPLACE_TOKEN`
  - LD · owner, about 0.5 hour · after nothing · FR-044, FR-045
- [x] T113 [P] [US2] Implement the `MarketplaceSearch` interface, its API.SH and fake adapters, and contract tests in `apps/api/src/store_builder/marketplace/`
  - AI · about 9 min · after T025, T015 · FR-044, FR-045
- [x] T115 [US2] Implement filtering, duplicate removal, option and currency normalization, price suggestions, and claim checks in `apps/api/src/store_builder/marketplace/catalog.py`, with tests in `apps/api/tests/unit/test_catalog_rules.py`
  - AI · about 12 min · after T113, T034 · FR-046, FR-047
- [x] T041 [US2] Implement the Product agent, and the supervisor's content review, with its searches, selection, writing, and questions, in `apps/api/src/store_builder/agents/product.py`
  - AI · about 9 min · after T038, T115 · FR-016, FR-017, FR-044, FR-046, FR-048
- [x] T114 [US2] Check API.SH text and photo searches against real results, correct `apps/api/src/store_builder/marketplace/apish.py`, and record the results in `research.md`
  - AI · about 9 min · after T113, T112 · FR-044, FR-045, NFR-005
- [x] T116 [US2] Implement search jobs, photo upload checks and deletion, photo rights confirmation, and routes in `apps/api/src/store_builder/marketplace/routes.py`, with tests in `apps/api/tests/integration/test_product_search.py`
  - BE · about 9 min · after T115, T023, T022 · FR-044, FR-045, FR-047, NFR-003
- [x] T042 [US2] Add routes to correct and confirm the business specification in `apps/api/src/store_builder/workspaces/summary.py`
  - BE · about 3 min · after T029, T034 · FR-006
- [x] T043 [US2] Implement brand revisions, editing, and approval in `apps/api/src/store_builder/commerce/brand.py`
  - BE · about 9 min · after T034, T033 · FR-014, FR-015
- [x] T044 [US2] Implement product editing, archiving, and catalog approval in `apps/api/src/store_builder/commerce/products.py`
  - BE · about 12 min · after T034, T033 · FR-017, FR-018, FR-019
- [x] T045 [P] [US2] Choose licensed or placeholder product images and list them in `storefront/public/products/manifest.json`
  - FE · about 3 min · after T012 · FR-017, FR-043
- [x] T046 [US2] Build the business specification review, question, and job progress pages, with a cancel button, in `apps/workspace/src/app/workspaces/[id]/generate/`
  - FE · about 9 min · after T026, T042, T024 · FR-006, FR-011, FR-036, FR-050
- [x] T047 [US2] Build the brand review page in `apps/workspace/src/app/workspaces/[id]/brand/`
  - FE · about 9 min · after T026, T043 · FR-015
- [x] T048 [US2] Build the product review page and editor, with options, variants, and the review label for samples and finds, in `apps/workspace/src/app/workspaces/[id]/products/`
  - FE · about 12 min · after T026, T044, T045 · FR-018, FR-019
- [x] T117 [US2] Build the product search page for words and photos in `apps/workspace/src/app/workspaces/[id]/products/search/`
  - FE · about 9 min · after T048, T116 · FR-044, FR-045, FR-047
- [x] T109 [US2] Add creating, changing, keeping, and discarding images to the review pages in `apps/workspace/src/app/workspaces/[id]/images/`
  - FE · about 6 min · after T108, T047, T048 · FR-042, FR-036
- [x] T110 [US2] Add the image journey, including an image service that is off, to `tests/e2e/images.spec.ts`
  - AI · about 3 min · after T109 · FR-042, FR-043
- [x] T049 [US2] Add the generation journey, including both kinds of search, returned work, restarts and hidden instructions in a brief, to `tests/e2e/generate.spec.ts`
  - AI · about 6 min · after T039, T040, T041, T043, T044, T046, T047, T048, T117 · AX-02, AX-03, NFR-007

**Checkpoint**: AX-02 and AX-03 pass.

---

## Phase 5: User Story 3 - Provision and preview the storefront (Priority: P1)

**Goal**: Approved content becomes a working storefront that only its owner can preview.

**Independent Test**: Provision two different stores and confirm that each shows only its own content.

- [x] T050 [P] [US3] Write tests for provisioning, interruption, retry, and two-store separation in `apps/api/tests/integration/test_provisioning.py`
  - BE · about 6 min · after T044, T043, T019 · AX-04, AX-05
- [x] T051 [P] [US3] Create the store configuration and store version collections in `apps/api/migrations/0007_versions.py`
  - BE · about 6 min · after T034 · NFR-008
- [x] T052 [US3] Define and check the store configuration in `storefront/config.schema.json` and `apps/api/src/store_builder/commerce/store_config.py`
  - BE · about 6 min · after T051 · FR-020
- [x] T053 [P] [US3] Implement the public catalog routes, private until first deployment, in `apps/api/src/store_builder/commerce/storefront_routes.py`
  - BE · about 9 min · after T044, T019 · FR-023, FR-024
- [x] T054 [US3] Build the commerce client and configuration loader in `storefront/src/lib/`
  - FE · about 6 min · after T052, T053 · FR-020, FR-024
- [x] T055 [P] [US3] Build accessible, responsive components, sections, and styles in `storefront/src/components/`, `storefront/src/sections/`, and `storefront/src/styles/`
  - FE · about 12 min · after T012 · FR-023, NFR-009, NFR-010
- [x] T056 [US3] Build the home, collection, product list, and product pages, with a choice of options, in `storefront/src/app/`
  - FE · about 9 min · after T054, T055 · FR-023
- [x] T057 [US3] Add the content security policy in `storefront/next.config.ts`
  - PL · about 3 min · after T056 · NFR-004
- [x] T058 [P] [US3] Build the sandbox image with preinstalled dependencies in `sandbox/Dockerfile`
  - PL · about 9 min · after T004, T012 · NFR-004, NFR-005
- [x] T059 [US3] Implement the replaceable sandbox provider with limits, blocked network, and the catalog proxy in `apps/api/src/store_builder/sandbox/provider.py` and `apps/api/src/store_builder/sandbox/proxy.py`
  - PL · about 15 min · after T058, T015 · NFR-004, NFR-005
- [x] T060 [US3] Implement type and build checks with readable results in `sandbox/checks/` and `apps/api/src/store_builder/sandbox/checks.py`
  - PL · about 6 min · after T059 · FR-028
- [x] T061 [US3] Implement the Store Builder agent, covering collections, menus, sections, filters, text, and commerce settings, in `apps/api/src/store_builder/agents/store_builder_agent.py`
  - AI · about 6 min · after T038, T052 · FR-020
- [x] T062 [US3] Implement building a version from commit, configuration, and patch, with a checksum, in `apps/api/src/store_builder/commerce/versions.py`
  - BE · about 9 min · after T051, T052 · NFR-008
- [x] T063 [US3] Implement repeat-safe provisioning in `apps/api/src/store_builder/commerce/provisioning.py`
  - BE · about 9 min · after T050, T062, T060, T061 · FR-020, FR-021, FR-022
- [x] T064 [US3] Implement the owner-only preview gateway on a separate origin in `apps/api/src/store_builder/previews/`, with tests in `apps/api/tests/security/test_previews.py`
  - PL · about 12 min · after T059, T022 · FR-031, AX-08
- [x] T065 [US3] Build the provisioning and preview pages in `apps/workspace/src/app/workspaces/[id]/preview/`
  - FE · about 6 min · after T063, T064 · FR-029, FR-036
- [x] T066 [US3] Add the two-store provisioning journey to `tests/e2e/provision.spec.ts`
  - FE · about 3 min · after T065, T056, T057 · AX-04, AX-05, AX-08

**Checkpoint**: AX-04, AX-05, and the preview part of AX-08 pass.

---

## Phase 6: User Story 5 - Deploy the storefront (Priority: P2)

**Goal**: The owner approves a store version and gets a working public URL.

**Independent Test**: Deploy an uncustomized store and open its URL. Simulate a failure and confirm that the
previous version stays live.

This comes before User Story 4, as in `plan.md`, because it completes a simple end-to-end path early.

- [x] T067 [P] [US5] Write tests for approval, unknown status, failure, and keeping the old version live in `apps/api/tests/integration/test_deployments.py`
  - PL · about 6 min · after T025, T062 · AX-07, AX-09
- [x] T068 [P] [US5] Create the deployment collection in `apps/api/migrations/0008_deployments.py`
  - BE · about 3 min · after T051 · FR-034
- [x] T069 [US5] Implement the deployment provider interface, publishing on our own server, and a fake for tests in `apps/api/src/store_builder/deployments/`
  - PL · about 12 min · after T005, T067 · FR-034, NFR-005
- [x] T070 [US5] Implement the test of a deployment before it goes live in `apps/api/src/store_builder/deployments/smoke.py`
  - PL · about 6 min · after T069, T056 · FR-034
- [x] T071 [US5] Implement the deployment job, approval check, and opening of the public catalog in `apps/api/src/store_builder/deployments/service.py`
  - BE · about 12 min · after T068, T069, T070, T063 · FR-032, FR-033, FR-034, FR-035
- [x] T072 [US5] Add deployment and version routes in `apps/api/src/store_builder/deployments/routes.py`
  - BE · about 3 min · after T071 · FR-032, FR-033
- [x] T073 [US5] Build the deployment approval and status pages in `apps/workspace/src/app/workspaces/[id]/deploy/`
  - FE · about 6 min · after T072, T065 · FR-033, FR-034, FR-036
- [ ] T074 [US5] Add the deployment journey to `tests/e2e/deploy.spec.ts`, and run it once on the real server
  - PL · about 6 min · after T073 · AX-09
  - The journey is built and passes with the pretend hosting service. Our own server replaced Vercel on 2026-12-24 (migration `0009_hosting.py`, `server.py`, `gateway.py`), and the whole journey passed in a rehearsal of the server. The run on the real server is left.

**Checkpoint**: AX-09 passes. **First complete demo**: brief to live store, without plain-language edits.

---

## Phase 7: User Story 4 - Customize the storefront in plain language (Priority: P2)

**Goal**: The owner requests a change in plain language, reviews it, and accepts or discards it.

**Independent Test**: Run a valid edit, an edit that breaks the build, and a request for a protected change.

- [ ] T075 [P] [US4] Write tests for every protected path, path tricks, and sandbox escape in `apps/api/tests/security/test_file_policy.py` and `apps/api/tests/security/test_sandbox_escape.py`
  - PL · about 9 min · after T059, T025 · AX-06, AX-10, NFR-004
- [ ] T076 [P] [US4] Create the change request collection in `apps/api/migrations/0010_changes.py`
  - BE · about 3 min · after T051 · FR-027
- [ ] T077 [US4] Implement the file allowlist, checked before writing and on the final diff, in `apps/api/src/store_builder/sandbox/file_policy.py`
  - PL · about 9 min · after T075 · FR-026, AX-10
- [ ] T078 [US4] Implement the code policy checks in `apps/api/src/store_builder/sandbox/code_policy.py`
  - PL · about 9 min · after T077 · FR-028, NFR-005
- [ ] T079 [P] [US4] Implement the Design agent, including questions and refusals, in `apps/api/src/store_builder/agents/design.py`
  - AI · about 6 min · after T038, T008 · FR-025
- [ ] T080 [US4] Implement the Code agent and its checked file tools in `apps/api/src/store_builder/agents/code.py`
  - AI · about 15 min · after T079, T077, T060 · FR-025, FR-026, FR-027
- [ ] T081 [US4] Implement the edit workflow with three attempts and a recalculated diff in `apps/api/src/store_builder/agents/edit_steps.py`
  - AI · about 9 min · after T080, T078, T076 · FR-027, FR-028, FR-036
- [ ] T118 [US4] Add Design and Code to store creation, with the standard design as the fallback, in `apps/api/src/store_builder/agents/graph.py`, with tests in `apps/api/tests/integration/test_initial_design.py`
  - AI · about 6 min · after T081, T063 · FR-049
- [ ] T082 [US4] Implement accepting and discarding changes in `apps/api/src/store_builder/workspaces/changes.py`
  - BE · about 9 min · after T076, T062 · FR-029, FR-030, FR-032
- [ ] T083 [US4] Build the edit request page in `apps/workspace/src/app/workspaces/[id]/edit/`
  - FE · about 6 min · after T065, T082 · FR-025, FR-036
- [ ] T084 [US4] Build the change review page with summary, diff, checks, and preview in `apps/workspace/src/app/workspaces/[id]/changes/`
  - FE · about 12 min · after T083 · FR-027, FR-029, FR-030
- [ ] T085 [US4] Create the example briefs and 10 example edits, with a scoring script, in `tests/evaluation/`
  - AI · about 6 min · after T081 · FR-025
- [ ] T086 [US4] Add valid, broken, and protected edits to `tests/e2e/edit.spec.ts`
  - AI · about 6 min · after T081, T118, T084 · AX-06, AX-07, AX-08, AX-10

**Checkpoint**: AX-06, AX-07, AX-08, and AX-10 pass.

---

## Phase 8: User Story 6 - Add products to a cart and place a test order (Priority: P3)

**Goal**: A shopper places an unpaid test order that is recorded only against the right store.

**Independent Test**: Add two products, place a test order, and confirm it belongs only to that store.

- [ ] T087 [P] [US6] Write tests for totals, changed prices, duplicate submission, and store separation in `apps/api/tests/integration/test_orders.py`
  - BE · about 6 min · after T053 · AX-11
- [ ] T088 [P] [US6] Create the cart and order collections with the rules in `platform.md` in `apps/api/migrations/0011_orders.py`
  - BE · about 3 min · after T034 · FR-040
- [ ] T089 [US6] Implement carts, including product variants, and their routes in `apps/api/src/store_builder/commerce/carts.py`
  - BE · about 9 min · after T087, T088 · FR-037, FR-038
- [ ] T090 [US6] Implement test orders and their route in `apps/api/src/store_builder/commerce/orders.py`
  - BE · about 9 min · after T089 · FR-038, FR-039, FR-040
- [ ] T091 [US6] Delete expired carts and old shopper details in `apps/api/src/store_builder/commerce/retention.py`
  - BE · about 3 min · after T090, T023 · NFR-005
- [ ] T092 [US6] Build the cart page and controls in `storefront/src/app/cart/` and `storefront/src/components/cart/`
  - FE · about 9 min · after T089, T056 · FR-037
- [ ] T093 [US6] Build the test order form and confirmation, clearly marked as a test, in `storefront/src/app/checkout/`
  - FE · about 6 min · after T090, T092 · FR-039
- [ ] T094 [US6] Build the owner's read-only order list in `apps/api/src/store_builder/commerce/order_routes.py` and `apps/workspace/src/app/workspaces/[id]/orders/`
  - FE · about 6 min · after T090, T030 · FR-041
- [ ] T095 [US6] Add the test order journey to `tests/e2e/order.spec.ts`
  - FE · about 3 min · after T093, T071 · AX-11

**Checkpoint**: AX-11 passes.

---

## Phase 9: Hardening and Acceptance

**Purpose**: Prove the whole MVP, measure the proposed targets, and finish the documentation.

- [ ] T096 [P] Test accessibility, keyboard use, and three screen sizes in `tests/e2e/accessibility.spec.ts`, and fix problems
  - FE · about 9 min · after T049, T066, T086, T074, T095 · NFR-009, NFR-010
- [ ] T097 [P] Run all security tests, and scan prompts, sandboxes, storefronts, and logs for a planted test secret, in `apps/api/tests/security/test_secret_leaks.py`
  - PL · about 9 min · after T049, T066, T086, T074, T095 · NFR-001, NFR-002, NFR-003, NFR-004, NFR-005
- [ ] T098 [P] Test restarts at every stage, rebuilding an old version, and finding a job's complete history in `apps/api/tests/integration/test_recovery.py`
  - BE · about 6 min · after T049, T066, T086, T074, T095 · NFR-006, NFR-007, NFR-008
- [ ] T099 [P] Measure response times and 20 deployments, and record the results in `docs/measurements.md`
  - PL · about 9 min · after T049, T066, T086, T074, T095 · NFR-011, NFR-012, NFR-013
- [ ] T100 [P] Run the example edits against the real model, tune the prompts, and record the results in `docs/measurements.md`
  - AI · about 6 min · after T085, T086 · FR-025
- [ ] T101 Watch five people complete the journey, and record the results against SC-001 and SC-002 in `docs/measurements.md`
  - LD · owner, about 3 hours · after T096, T097, T098, T100
- [ ] T102 [P] Update setup, variable names, and workflow in `README.md`, tested on a clean machine
  - PL · about 3 min · after T014, T074
- [ ] T103 Run every step in `specs/001-store-builder-mvp/quickstart.md`, and record the result in `docs/acceptance.md`
  - LD · owner, about 1 hour · after T101, T099, T102, T114 · AX-01, AX-02, AX-03, AX-04, AX-05, AX-06, AX-07, AX-08, AX-09, AX-10, AX-11

**Checkpoint**: All eleven acceptance criteria pass end to end.

---

## Dependencies & Execution Order

```mermaid
flowchart LR
    p1["Phase 1<br/>Review and setup"] --> p2["Phase 2<br/>Foundation"]
    p2 --> us1["Story 1<br/>Brief"]
    us1 --> us2["Story 2<br/>Brand and catalog"]
    us2 --> us3["Story 3<br/>Storefront"]
    us3 --> us5["Story 5<br/>Deploy"]
    us3 --> us4["Story 4<br/>Edit"]
    us5 --> us6["Story 6<br/>Test orders"]
    us4 --> p9["Phase 9<br/>Acceptance"]
    us6 --> p9
```

- Stories 4 and 5 do not depend on each other, so either can come first. Story 6 comes after
  Story 5, because only a deployed store accepts test orders.
- Task prerequisites are more precise than the diagram. A task can start once its own prerequisites are done,
  even if the earlier phase is not finished. Setup and later work still waits for sign-off (T003).
- **Longest chain**: T001 → T002 → T003 → T009 → T010 → T015 → T017 → T018 → T021 → T022 → T024 → T033 → T036 → T037 → T038 → T061 → T063 → T065 → T083 → T084 → T086 → T096 → T101 → T103. These tasks must happen in this order.

### Where to start in each phase

These tasks have no prerequisites within their phase:

| Phase | Can be done first |
|-------|----------------|
| Phase 1 | T001, T004, T005, T006, T007, T008, T111 |
| Phase 2 | T015, T016, T025 |
| US1 | T027 |
| US2 | T033, T034, T035, T104, T112, T113, T045 |
| US3 | T050, T051, T053, T055, T058 |
| US5 | T067, T068 |
| US4 | T075, T076, T079 |
| US6 | T087, T088 |
| Phase 9 | T096, T097, T098, T099, T100, T102 |

## Implementation Strategy

1. Finish the review gate. Run the experiments, and change the plan if one fails.
2. Build the foundation with its isolation tests.
3. Deliver Stories 1, 2, 3, and 5 for the first complete demo.
4. Add Story 4, then Story 6.
5. Measure, fix, and run acceptance.

### Smaller demo

This is the recommended first target: stop after milestone M6. That shows a brief becoming a live store. It does **not** meet the
agreed MVP, because plain-language edits (AX-06, AX-07, AX-10) and test orders (AX-11) are missing. It is a
step toward the MVP, not a replacement for it.

## Definition of Done

**A task is done when**

- Its code or document is merged through a pull request after automated checks and a separate AI review pass.
- Its tests pass in CI, along with all earlier tests.
- New store-owned collections have a `store_id` rule and index, and are used only through the data layer.
- No secret appears in code, logs, prompts, or documentation.
- Failures show a clear message in the shared error format.
- Any change from the plan is recorded in `plan.md` or `platform.md`.

**A user story is done when**

- All its tasks are done, and its independent test passes.
- Its acceptance criteria pass using the fake model and fake deployment provider.
- Its pages work with a keyboard and at 360, 768, and 1440 pixels wide.
- The project owner has tried it and confirmed that it does what they expect.

**The MVP is done when**

- AX-01 to AX-11 pass end to end with the example stores, the real models, and the real server.
- Every proposed performance target has been measured, then kept or revised.
- No serious security or accessibility problem is open.
- The final review is recorded in `docs/acceptance.md`.

## Requirement Coverage

| Requirement | Tasks | Requirement | Tasks |
|-------------|-------|-------------|-------|
| **FR-001** | T021, T026 | **FR-030** | T082, T084 |
| **FR-002** | T018, T028, T030 | **FR-031** | T064 |
| **FR-003** | T026, T028, T030 | **FR-032** | T071, T072, T082 |
| **FR-004** | T029, T031 | **FR-033** | T071, T072, T073 |
| **FR-005** | T029, T031 | **FR-034** | T068, T069, T070, T071, T073 |
| **FR-006** | T039, T042, T046 | **FR-035** | T071 |
| **FR-007** | T111, T038 | **FR-036** | T016, T046, T109, T065, T073, T081, T083 |
| **FR-008** | T006, T035, T036 | **FR-037** | T089, T092 |
| **FR-009** | T035, T038 | **FR-038** | T089, T090 |
| **FR-010** | T037 | **FR-039** | T090, T093 |
| **FR-011** | T024, T038, T046 | **FR-040** | T088, T090 |
| **FR-048** | T111, T036, T038, T041 | **FR-041** | T094 |
| **FR-012** | T018, T023, T024 | **NFR-001** | T021, T097 |
| **FR-050** | T024, T046 | **NFR-002** | T019, T022, T097 |
| **FR-013** | T036, T040 | **NFR-003** | T017, T018, T019, T107, T116, T097 |
| **FR-014** | T034, T043 | **NFR-004** | T004, T108, T057, T058, T059, T075, T097 |
| **FR-015** | T043, T047 | **NFR-005** | T009, T014, T015, T104, T105, T114, T058, T059, T069, T078, T091, T097 |
| **FR-016** | T041 | **NFR-006** | T015, T020, T098 |
| **FR-017** | T034, T036, T041, T044, T045 | **NFR-007** | T007, T023, T038, T049, T098 |
| **FR-018** | T044, T048 | **NFR-008** | T051, T062, T098 |
| **FR-019** | T044, T048 | **NFR-009** | T055, T096 |
| **FR-044** | T112, T113, T041, T114, T116, T117 | **NFR-010** | T055, T096 |
| **FR-045** | T112, T113, T114, T116, T117 | **NFR-011** | T099 |
| **FR-046** | T034, T115, T041 | **NFR-012** | T099 |
| **FR-047** | T034, T115, T116, T117 | **NFR-013** | T099 |
| **FR-042** | T106, T107, T108, T109, T110 | **NFR-014** | T035, T105, T106 |
| **FR-043** | T106, T108, T045, T110 | **AX-01** | T027, T032, T103 |
| **FR-020** | T052, T054, T061, T063 | **AX-02** | T033, T049, T103 |
| **FR-021** | T063 | **AX-03** | T033, T049, T103 |
| **FR-022** | T063 | **AX-04** | T050, T066, T103 |
| **FR-049** | T118 | **AX-05** | T019, T050, T066, T103 |
| **FR-023** | T053, T055, T056 | **AX-06** | T075, T086, T103 |
| **FR-024** | T053, T054 | **AX-07** | T067, T086, T103 |
| **FR-025** | T079, T080, T083, T085, T100 | **AX-08** | T064, T066, T086, T103 |
| **FR-026** | T008, T077, T080 | **AX-09** | T005, T067, T074, T103 |
| **FR-027** | T076, T080, T081, T084 | **AX-10** | T037, T075, T077, T086, T103 |
| **FR-028** | T060, T078, T081 | **AX-11** | T087, T095, T103 |
| **FR-029** | T065, T082, T084 | | |

## Notes

- Commit after each task or small group of tasks, and mention the task ID in the commit message.
- Do not edit a migration after it is merged. Add a new one.
- `experiments/` is temporary. Delete it before acceptance, and keep only the written results.
