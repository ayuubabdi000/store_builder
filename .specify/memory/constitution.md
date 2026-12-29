# Store Builder Constitution

## Core Principles

### I. Store Builder Owns the Commerce Backend

- Store Builder MUST provide and operate the commerce APIs and data model used by every store.
- Stores MUST NOT depend on Shopify, Amazon, or any other external commerce platform.
- All stores MUST be served from one universal modular storefront repository. Stores differ by
  configuration, content, and approved frontend changes.

**Rationale**: One backend and one storefront codebase keep the MVP small enough to make reliable.

### II. Frontend-Only AI Sandbox (NON-NEGOTIABLE)

- AI agents MUST edit only storefront frontend files on an explicit allowlist. Any path not on the
  list is denied.
- AI agents MUST NOT modify backend services, database collections, rules, or migrations, the authentication
  layer, environment secrets, or deployment credentials.
- These limits MUST be enforced by application code and sandbox isolation, never by prompt
  instructions alone.
- Secrets and deployment credentials MUST NOT be present in the sandbox, in model prompts, or in
  generated code.

**Rationale**: A model can be wrong or manipulated, so the boundary has to hold even when it is.

### III. Generated Output Is Untrusted Until Validated

- Generated content MUST pass structural validation before it is stored as usable data.
- Generated code MUST pass the path check, validation, and build before it can be accepted.
- Changes MUST follow this order: generate → inspect diff → validate and build → user approval
  where required → deploy → report URL and status.
- A change that fails validation or build MUST NOT be deployed.

**Rationale**: Validation gates turn unpredictable model output into predictable product behavior.

### IV. Store Isolation

- Every store-owned record MUST belong to exactly one store, and every access MUST be authorized
  against that store on the server.
- Store-owned data MUST be reached only through the shared data layer, which always applies the store filter.
- Isolation MUST be covered by automated tests that use at least two stores.
- **The one exception is the operator**, the person who runs Store Builder. The operator MAY see counts and states of all stores and
  accounts. Private content MUST stay closed to the operator, except for one store at a time, for a limited time, and after writing a
  reason. Each such access MUST be recorded, and the store's owner MUST be able to see it.

**Rationale**: Showing one store's data in another is the most damaging failure Store Builder can have.

### V. Deterministic by Default

- AI MUST be used only for interpreting language or generating content, designs, or code.
- Authorization, validation, provisioning, persistence, builds, and deployment MUST be
  deterministic application code.
- Each agent MUST have a stated responsibility, a structured output, and an explicit list of
  permitted tools.
- Model access MUST go through a provider-neutral interface.

**Rationale**: Deterministic code is cheaper, faster, and testable. AI is used where it adds value.

### VI. Specification Before Code

- Full implementation MUST NOT begin until the project owner has reviewed and approved the specification,
  architecture, MVP boundaries, and acceptance tests.
- Every requirement MUST have a unique ID, an owner, and a testable acceptance criterion.
- Performance numbers MUST be labeled as proposed targets until they have been measured.

**Rationale**: Agreement is cheaper to reach on paper than in code.

### VII. People's Data Belongs to Them

- People MUST be able to get a copy of their data and to have it deleted, without asking the operator.
- Deleted data MUST NOT return when a backup is restored.
- Before personal data is collected, people MUST be told who collects it, why, who receives it, and for how long.
- A service that may learn from owners' texts MUST NOT be used for real owners.

**Rationale**: Real people trust Store Builder with their plans and their customers. The law gives them these rights too.

### VIII. Paid Before Provisioned (NON-NEGOTIABLE)

- Infrastructure MUST NOT be bought unless verified payments of owners, that nothing else has used, cover its whole cost
  including taxes. Money that is only expected, reported, or unverified MUST NOT count.
- The amount MUST be reserved before anything is bought, in the same all-or-nothing change that checks it. The same money MUST NOT be
  reserved twice.
- Every step that takes a payment, reserves, buys, or sets up MUST be safe to repeat. If it is not known whether something was bought, it
  MUST be looked up, and MUST NOT be bought again. If looking it up gives no clear answer, a person decides.
- Hosting MUST NOT be shown as active before the store really answers its shoppers.
- Every store MUST have limits for processor time and memory, and a server MUST NOT be given more stores than its measured size allows.
- Keys of a hosting provider MUST be reachable only by the one program that needs them. They MUST NOT be on the servers that run
  stores, in a store's container, in a log, or in the database.
- There is one central backend and one database. Other servers only run stores, and hold no data of owners or shoppers.
- Losing a server that runs stores MUST NOT lose data. Its stores MUST be able to run elsewhere from what the central database has.
- Tests MUST NOT buy anything, and MUST NOT call a provider's real address.
- A new program, service, or package MUST be justified in `plan.md` by something that the existing ones cannot do.

**Rationale**: One mistake here spends real money, again and again, without anybody looking (added on 2026-12-28 on the owner's
request, for `specs/010-automatic-hosting`).

## Technology and Scope Constraints

The following is the proposed baseline. It is not final until reviewed, and any change MUST be
recorded and justified in `plan.md` before implementation.

| Component | Proposed baseline |
|-----------|-------------------|
| Dashboard / workspace | Next.js + TypeScript |
| Application API | FastAPI |
| Agent orchestration | LangGraph |
| Model access | Provider-neutral adapters for text and images. An online service or a self-hosted open model on Kaggle for text (changed from OpenRouter on 2026-12-23, and extended on 2026-12-25) |
| Database | MongoDB (changed from PostgreSQL on 2026-12-23) |
| Storefront | One universal modular Next.js repository |
| AI code sandbox | Isolated workspace or container |
| Deployment | The project's own servers: one with the backend, and others that only run stores (changed from Vercel on 2026-12-24, extended on 2026-12-28) |
| Version control | Git + GitHub |

Read-only product discovery on marketplaces is allowed, through a replaceable interface (added on 2026-12-23).
Marketplaces MUST NOT hold store data, take orders, or be called by live stores.

Services for sending emails and for alarms are allowed, each through a replaceable interface (added on 2026-12-26).

Shoppers may pay a store's owner **directly and by hand**, as approved in `specs/005-customer-journey/spec.md` (added on 2026-12-27). Store
Builder MUST NOT receive, hold, or send money, and MUST NOT ask for a card number, a PIN, or a code of a payment service.

Owners may pay the operator for their plan through a payment service that never holds the money, on the service's own page, as approved in
`specs/007-chainpayments/spec.md` (added on 2026-12-28). Only a proven answer of the service, or the operator, may mark a plan as paid.

Store Builder may order servers from Hostinger in the operator's own account, through a replaceable interface and only under Principle
VIII, as approved in `specs/010-automatic-hosting/spec.md` (added on 2026-12-28). The provider charges the operator's own payment method.
Store Builder still MUST NOT receive, hold, or send money itself: what it calls "funds" are records of payments that went to the operator.

After the MVP, these limits stay until a specification of their own is approved: no payments through Store Builder, no external commerce
platform, no mobile apps, and no autonomous backend or database changes.

The MVP MUST NOT include any other external commerce-platform integrations, market or trend research agents,
production-grade payment processing, advanced analytics, mobile apps, or autonomous backend or
database changes.

## Development Workflow and Quality Gates

1. **Specification gate**: `spec.md`, `plan.md`, `platform.md`, and `tasks.md` are reviewed and
   agreed before full implementation.
2. **Change gate**: every change is made through version control, reviewed in a pull request with
   passing automated checks, and traceable to a requirement ID.
3. **Security gate**: changes that touch the sandbox, store access, or credentials include tests for
   Principles II, IV, and VIII.
4. **Release gate**: the MVP is complete when every MVP acceptance criterion in `spec.md` passes end
   to end with a small, controlled example store.
5. **First real owner gate**: no real owner is invited before the list "Before the first real owner" in
   `specs/004-real-users/spec.md` is done.
6. **Open sign-up gate**: sign-up stays closed before the list "Before open sign-up" in the same file is done.

Repository documentation MUST list environment variable names only, never secret values.

## Governance

- This constitution takes precedence over other project practices where they conflict.
- **Amendments** MUST be proposed in writing with a reason, approved by the project owner, and recorded with
  a version change.
- **Versioning** follows semantic versioning: MAJOR for removing or redefining a principle, MINOR
  for adding or materially expanding one, PATCH for clarifications.
- **Compliance** MUST be checked in every plan and code review. Any exception MUST be documented
  with its justification in `plan.md`.

**Version**: 1.7.0 | **Ratified**: 2026-12-23 | **Last Amended**: 2026-12-28
