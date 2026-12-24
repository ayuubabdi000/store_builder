# Phases: What Is Done and What Is Next

**Updated**: 2026-12-24 | **Progress**: 85 of 118 tasks | **Next**: your part of Step 6B, then Step 6C

To continue the project, copy the prompt for the next step and paste it into the AI coding agent. Do the steps in order.
The full task list is in [tasks.md](specs/001-store-builder-mvp/tasks.md).

## Status

| Phase | Result | Tasks done | Status |
|-------|--------|------------|--------|
| 1. Setup and risk checks | Plan agreed, risks tested | 13 of 15 | Two checks left, done in Phases 6 and 7 |
| 2. Foundation | Accounts, private data, background jobs | 12 of 12 | **Done** |
| 3. Workspace and brief | An owner can describe their business | 6 of 6 | **Done** |
| 4. Brand and products | AI plans the business, brand, and catalog | 30 of 30 | **Done** |
| 5. Store and preview | A working store that its owner can preview | 17 of 17 | **Done** |
| 6. Go live | The store is online. **First complete demo.** | 7 of 8 | Publishing works on this computer. The server is ready to install. The real Vercel run is left. |
| 7. Design and editing | Each store gets its own look, and changes in plain words | 0 of 13 | |
| 8. Cart and test orders | Shoppers can place unpaid test orders | 0 of 9 | |
| 9. Final checks | The MVP is tested and accepted | 0 of 8 | |

### What works today

- Create an account, sign in, and sign out
- Create several store workspaces, each private to its owner
- Write, save, and submit a business brief
- Turn a brief into a business plan, answer questions, correct it, and confirm or cancel. The plan is a labeled example
  unless an AI model is connected.
- Get a brand from the confirmed plan, edit it, ask for another, and approve it. Also a labeled example for now.
- Get 6 to 12 products with the brand, search for more with words or a photo, answer questions about missing sizes, edit
  them, and approve them. These are recorded examples until the marketplace key is connected.
- Create a store from the approved brand and products. It is built and checked in a sealed container, and stopping halfway
  loses nothing.
- Open a private preview of the store that only its owner can see: home, all products, collections, product, and About
  pages in the store's own brand, at phone, tablet, and computer size
- Practice publishing a store: approve it, watch it being built and tested, and see its history. Nothing goes on the
  internet yet.
- Background jobs that survive a crash

### What only the project owner can do

| Needed for | Do this |
|------------|---------|
| Step 6B | Install it on the server, with the guide in [infra/server/README.md](infra/server/README.md) |
| Step 6C | Create a Vercel account, and put its token in Dokploy |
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

No prompt is needed. The two remaining tasks are included in later steps: T005 in Phase 6, and T008 in Phase 7.

---

## Phase 4: Brand and Products

This is the largest phase, so it is split into five steps. Steps 4A to 4D use a stand-in model and recorded
marketplace results, so they do not have to wait for Kaggle or an API.SH key.

### Step 4A: Business Agent (done)

An owner can turn a brief into a business plan, answer questions, correct the plan, confirm it, or cancel. A stand-in
model writes example plans until Step 4E. The Kaggle adapter exists, but was tested only against a stand-in server.

### Step 4B: Brand Agent (done)

After the plan is confirmed, the store gets a name, tagline, description, voice, colors, and font. The owner can edit
them, ask for another brand, and approve one exact version. Brands are labeled examples until Step 4E.

### Step 4C: Product Agent and marketplace search (done)

After the plan is confirmed, the store gets products beside the brand. The owner can search with words or a photo, edit
products, answer questions about sizes, and approve the whole list. API.SH was checked with five live calls. The app
still shows recorded examples until `MARKETPLACE_PROVIDER=apish` is set in `.env`.

### Step 4D: Store images (done)

The owner can create a brand, product, main, or banner picture, change it with plain words, and keep or discard it. A
new picture stays a private draft until it is kept. A supplier's photo can be copied once the owner confirms that they
may use it. Without the picture service, the store keeps its placeholders. The stand-in draws simple shapes until Step
4E. The Kaggle adapter was tested only against a stand-in server.

### Step 4E: Connect the real services (done)

The Kaggle notebook in `model-services/` runs both models, and the app uses them through a private address. One real
brief became a plan, a brand, 12 products, and pictures in under five minutes. The measurements are in `research.md`.
Kaggle has not confirmed that this way of connecting is allowed. Uploading a photo to search needs a hosted API, so it
waits for Phase 6.

---

## Phase 5: Store and Preview

**You will be able to**: open a private preview of a working store.

It was built in four steps.

| Step | Result | Tasks | Status |
|------|--------|-------|--------|
| 5A. The shop | Store settings, public product data, and the pages that shoppers see | T051 to T057 | **Done** |
| 5B. Store Builder agent | AI arranges collections, menus, sections, and filters | T061, T062 | **Done** |
| 5C. Safe building | A store is built and checked in a sealed container, and setup can be repeated | T050, T058 to T060, T063 | **Done** |
| 5D. Private preview | Only the owner can open the store | T064 to T066 | **Done** |

"Add to cart" is part of Phase 8, so product pages offer the choices but no button yet.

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

It is built in three steps. Hosting is the owner's Hostinger server with Dokploy, at `store.garaadcommerce.tech`.

| Step | Result | Tasks | Status |
|------|--------|-------|--------|
| 6A. Publishing, on this computer | Approval, building, testing, and going live with a pretend hosting service, and the Publish page | T067 to T073, and the journey of T074 | **Done** |
| 6B. The server | Store Builder on the server with HTTPS, backups, rate limits on the public product data, and gVisor tested | None | **Built and rehearsed on this computer.** The owner installs it with the [guide](infra/server/README.md). |
| 6C. First real store | A real store on Vercel, opened and checked | T005, and the real run of T074 | |

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 6: putting a store online.

Steps 6A and 6B are built. Step 6C is next: T005, and the real run of T074. It needs the server to be running first.

Hosting for the API and database: my Hostinger server with Dokploy, at store.garaadcommerce.tech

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
