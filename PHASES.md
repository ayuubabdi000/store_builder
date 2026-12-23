# Phases: What Is Done and What Is Next

**Updated**: 2026-12-23 | **Progress**: 30 of 118 tasks | **Next**: Step 4A, the Business Agent

To continue the project, copy the prompt for the next step and paste it into the AI coding agent. Do the steps in order.
The full task list is in [tasks.md](specs/001-store-builder-mvp/tasks.md).

## Status

| Phase | Result | Tasks done | Status |
|-------|--------|------------|--------|
| 1. Setup and risk checks | Plan agreed, risks tested | 13 of 15 | Two checks left, done in Phases 6 and 7 |
| 2. Foundation | Accounts, private data, background jobs | 11 of 12 | One task left, done in Step 4A |
| 3. Workspace and brief | An owner can describe their business | 6 of 6 | **Done** |
| 4. Brand and products | AI plans the business, brand, and catalog | 0 of 30 | **Next** |
| 5. Store and preview | A working store that its owner can preview | 0 of 17 | |
| 6. Go live | The store is online. **First complete demo.** | 0 of 8 | |
| 7. Design and editing | Each store gets its own look, and changes in plain words | 0 of 13 | |
| 8. Cart and test orders | Shoppers can place unpaid test orders | 0 of 9 | |
| 9. Final checks | The MVP is tested and accepted | 0 of 8 | |

### What works today

- Create an account, sign in, and sign out
- Create several store workspaces, each private to its owner
- Write, save, and submit a business brief
- Background jobs that survive a crash. No feature uses them yet.

### What only the project owner can do

| Needed for | Do this |
|------------|---------|
| Step 4E | Ask Kaggle support: "May my own app connect to a model running in my notebook during a short session?" |
| Step 4E | Compare marketplace data providers, starting with TMAPI: price, terms, and whether product photos may be reused |
| Phase 6 | Create a Vercel account, and choose where the API and database will be hosted |
| Final review | Write one or two sentences on why MongoDB was chosen |
| Before real customers | Replace the current coding model, because its license does not allow commercial use |

## Rules for Every Step

Each prompt below refers to these rules.

1. Read `spec.md`, `plan.md`, `agents.md`, `platform.md`, and the listed tasks in `tasks.md` before starting.
2. Build only the listed tasks. Do not redesign the project or add or remove agents.
3. Write the tests first. Run all API and browser tests before finishing.
4. Never put a real key, password, or token in code, chat, or a commit. The owner adds them to `.env`.
5. Make separate, professional commits under the owner's name only, with no AI attribution. Ask before pushing.
6. Mark finished tasks in `tasks.md`, and update the status in this file.
7. Finish with a plain-language summary: what works, how to try it, what was not tested, and what is next.

---

## Phases 1 to 3: Done

No prompt is needed. The three remaining tasks are included in later steps: T025 in Step 4A, T005 in Phase 6, and
T008 in Phase 7.

---

## Phase 4: Brand and Products

This is the largest phase, so it is split into five steps. Steps 4A to 4D use a stand-in model and the mock marketplace,
so they do not have to wait for Kaggle or a data provider.

### Step 4A: Business Agent (next)

**You will be able to**: submit a brief, watch the progress, answer questions, and confirm a business plan.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Step 4A: the Business Agent.

Tasks: T025, T033, T034, T035, T036, T037, T038, T039, T042, T046.

- Build the replaceable coding model interface with a stand-in model and the Kaggle adapter. Test the adapter
  against a stand-in server only.
- Build the supervisor and workflow from agents.md, running as a background job with saved checkpoints.
- The Business Agent turns a submitted brief into a business specification, and asks at most three questions.
- Build the pages for progress, questions, and correcting or confirming the specification.
- Also add a cancel button for a queued, running, or waiting job, and record it in spec.md and platform.md.

Done when: I can submit a brief, see progress, answer a question, correct the plan, and confirm it. Bad model output
is tried three times at most and never saved. A worker restart loses nothing. Show clearly when the stand-in
model is in use.
```

### Step 4B: Brand Agent

**You will be able to**: review, edit, regenerate, and approve a brand.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Step 4B: the Brand Agent.

Tasks: T040, T043, T047.

- After the business specification is confirmed, create the name, tagline, description, voice, colors, and font.
- Keep a business name that the owner gave. Check in code that text is readable on the chosen colors.
- Build the review page with edit, regenerate, and approve.

Done when: the brand is saved only for the correct store, and each action works alone. An approval covers one exact
version, so a changed brand must be approved again.
```

### Step 4C: Product Agent and marketplace search

**You will be able to**: find products by words or photo, and approve a catalog.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Step 4C: the Product Agent and product search.

Tasks: T113, T115, T041, T116, T044, T045, T048, T117, T049.

- Build the replaceable marketplace interface for Alibaba and 1688. Use my mock API in ../mocke_api for text search,
  and recorded results for photo search. Do not change the mock project.
- Run the Product Agent in parallel with the Brand Agent.
- Prepare names, descriptions, categories, attributes, options, and variants. Never invent missing facts: ask me.
- Calculate suggested prices in code. Keep supplier names and costs private.
- Build the product review, product editor, and search pages.

Done when: a brief gives 6 to 12 products, search works by words and photo, missing sizes lead to a question, and
nothing reaches the public without approval. The full journey passes in the browser tests.
```

### Step 4D: Store images

**You will be able to**: create, change, keep, or discard pictures.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Step 4D: store images.

Tasks: T106, T107, T108, T109, T110.

- Build the replaceable image model interface with a stand-in model and the Kaggle adapter.
- Support brand, product, hero, and banner pictures, and changing a picture with plain words.
- Check and re-encode every file. A new picture stays a private draft until I keep it.

Done when: every action works, and a store can still be completed with placeholders when the image service is off.
```

### Step 4E: Connect the real services

**Needs first**: Kaggle's answer, and an account with a marketplace data provider. The two halves can be done separately.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Step 4E: connect the real services.

Tasks: T104, T105, T112, T114.

Kaggle's answer was: [write it here]
The marketplace provider I chose is: [write it here]

- Build the Kaggle notebook for both models, using a connection method that Kaggle allows. Tell me how to start and
  stop it.
- Build the live marketplace adapter. Tell me which names to fill in inside .env. Never ask me for a key in chat.
- Test with the example fashion store from agents.md. Compare the results with the targets, and tell me the cost.

Done when: one real brief produces a specification, brand, and catalog from the real services, or you have told me
exactly what stops it.
```

---

## Phase 5: Store and Preview

**You will be able to**: open a private preview of a working store.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 5: the store and its preview.

Tasks: T050 to T066.

- The Store Builder Agent decides collections, menus, sections, filters, page text, and settings. It writes data, not
  code.
- Build the shared storefront: home, collection, product list, and product pages in the standard design.
- Build the sandbox, the checks, and safe provisioning that can be repeated.
- Build the private preview.

Done when: two stores with different brands show only their own content, a stopped setup can be repeated without
duplicates, and nobody except the owner can open a preview.
```

---

## Phase 6: Go Live (first complete demo)

**Needs first**: a Vercel account, and a public address for the API and database.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 6: putting a store online.

Tasks: T005 first, then T067 to T074.

Hosting for the API and database: [write your choice here, or ask for a recommendation first]

- Test the Vercel deployment steps before building on them.
- Deploy only a checked version that I approved. Test it before it goes live.
- If a deployment fails, keep the old version online and tell me why.
- Tell me which names to fill in inside .env. Never ask me for a token in chat.

Done when: I can approve a store and open it at a real web address. This completes the first full demo, from idea to
live store.
```

---

## Phase 7: Design and Editing

**You will be able to**: get a unique design for each store, and change it in plain words.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 7: the Design and Code agents.

Tasks: T008 first, then T075 to T086, and T118.

- The Design Agent decides how the store looks. The Code Agent changes only the allowed frontend files.
- Enforce the file rules in code and the sandbox, never only in the prompt.
- Give each new store its own design. If that fails three times, keep the standard design.
- Show a summary, the exact changes, the check results, and a preview before I accept or discard an edit.

Done when: a normal edit works, a broken edit cannot be accepted, and every attempt to change the backend, database,
sign-in, or secrets is blocked.
```

---

## Phase 8: Cart and Test Orders

**You will be able to**: place an unpaid test order on a live store.

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 8: the cart and test orders.

Tasks: T087 to T095.

- Support products with options, such as size.
- Calculate every total on the server. Ignore any price sent by the browser.
- Mark every order as a test, and never ask for payment details.
- Add the owner's read-only order list, and delete old shopper details automatically.

Done when: a double click creates one order, a changed price is shown before ordering, and no store can see another
store's orders.
```

---

## Phase 9: Final Checks

**Needs first**: five people to try it, and about four hours of the owner's time.

```text
Follow the "Rules for Every Step" in PHASES.md. Finish Phase 9: final checks.

Tasks: T096 to T103.

- Test accessibility, keyboard use, and phone, tablet, and desktop sizes.
- Run every security, restart, and recovery test, and search everywhere for a planted test secret.
- Measure speed, edit quality, and 20 deployments, and compare them with the targets.
- Give me a simple test script for five people, then record what they did.
- Run every step in quickstart.md, and tell me honestly what does not pass.

Done when: all eleven acceptance criteria pass with the real models and the real Vercel account.
```

---

## Not Sure Where You Are?

```text
Read PHASES.md and tasks.md in the Store Builder project, and check them against the code. Tell me in plain words what
is done, what is next, and what you need from me. Do not change anything yet.
```
