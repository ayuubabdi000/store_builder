# Phases: What Is Done and What Is Next

**Updated**: 2026-12-27 | **Progress**: 116 of 118 tasks of the MVP, and 78 of 86 for real store owners | **Next**: the owner's part: T101, T103, and T486

To continue the project, copy the prompt for the next step and paste it into the AI coding agent. Do the steps in order.
The full task lists are in [tasks.md](specs/001-store-builder-mvp/tasks.md), and for the new design in
[its own tasks.md](specs/002-workspace-redesign/tasks.md).

## Status

| Phase | Result | Tasks done | Status |
|-------|--------|------------|--------|
| 1. Setup and risk checks | Plan agreed, risks tested | 15 of 15 | **Done** |
| 2. Foundation | Accounts, private data, background jobs | 12 of 12 | **Done** |
| 3. Workspace and brief | An owner can describe their business | 6 of 6 | **Done** |
| 4. Brand and products | AI plans the business, brand, and catalog | 30 of 30 | **Done** |
| 5. Store and preview | A working store that its owner can preview | 17 of 17 | **Done** |
| 6. Go live | The store is online. **First complete demo.** | 8 of 8 | **Done** |
| 7. Design and editing | Each store gets its own look, and changes in plain words | 13 of 13 | **Done** |
| 8. Cart and test orders | Shoppers can place unpaid test orders | 9 of 9 | **Done** |
| 9. Final checks | The MVP is tested and accepted | 6 of 8 | Waiting for five testers, and for the last walk through the real server |
| 10. New design | The workspace in a new look, with one menu for all steps | 43 of 46 | All parts are built. Left: the speed on the real server, a real phone, and the five testers. |
| 11. Store admin | Owners run their store: orders, overview, stock, customers | 31 of 37 | All four pages are built, as in [admin-preview.html](admin-preview.html): Dashboard, Orders, Customers, and Stock. Next: the final checks. Plan: [specs/003-store-admin](specs/003-store-admin/spec.md). See [admin-preview.html](admin-preview.html). |
| 12. Real store owners | Real people can use Store Builder, in six small releases | 78 of 86 | All six releases are built and checked, and open sign-up stays switched off. What is left needs you. Before the first real owner, see [docs/acceptance.md](docs/acceptance.md). Needed: a lawyer for the legal drafts, the owner's country and address, a yes to the alarm's timer, and a Somali speaker for [the Somali texts](docs/somali-texts.md). Plan: [specs/004-real-users](specs/004-real-users/spec.md). |
| 13. Customer journey | Shoppers find, decide, buy, and get help, and pay the owner directly | 64 of 67 | All five releases are built. 1: search, several pictures, link previews, English or Somali, and a cart that helps. 2: owners say how shoppers pay and where they deliver, and you say yes or no to real orders.  3: shoppers order and pay the owner directly, and the owner confirms the money and delivers.  4: shoppers follow, cancel, or report an order, and get a message for each step. Unpaid orders end by themselves. 5: help with a problem, returns, and "My orders" without an account. Tried with invented orders only, and switched off on the server. The final checks are done. What is left needs you: a lawyer and a Somali speaker, one complete order on the real server, and a look at the picture of a link in WhatsApp. Plan: [specs/005-customer-journey](specs/005-customer-journey/spec.md). |
| 14. Complete product | Protection, faster photos, better selling, easier work, trust, and room to grow, in five releases | 27 of 28 for Release 1, 19 of 20 for Release 2, 20 of 24 for Release 3, 16 of 18 for Release 4, 14 of 28 for Release 5 | Releases 3 and 4 are built and **not fully tested yet**: products from a table, visitor numbers, helpers, own web addresses (switched off), photos of damage, remembered details, and reviews. Of Release 5, plans that owners pay for, a test copy, and going back are built and **not tested yet**. More than six stores online was stopped by the owner. Releases 1 and 2 are built: fast photos, forbidden businesses, a second step, discounts, and receipts. Left: a lawyer for the list of forbidden goods (T628), and an accountant for the receipts (T648). [Tracker](specs/006-complete-product/TRACKER.md) |
| 15. ChainPayments | Owners pay for their plan with a stablecoin, and it begins without the operator | 30 of 33 | Built and tested with a pretended ChainPayments. **Never tried with a real key or real money**, and off. See [the tracker](specs/007-chainpayments/TRACKER.md). |
| 16. Credits | AI work is paid with credits, and there is no free plan | - | Specification written, and **waits for approval**. See [the specification](specs/008-credits/spec.md). |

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
- Create all missing pictures at once, and keep or discard each one from the list
- Update a store that exists already, so that a new brand, main picture, or banner reaches it as a new version
- Get a design of its own for each new store, or the standard design if that fails
- Change how a store looks in plain words, see the exact changes, the checks, and a preview, and accept or discard them
- Publish a store on your own server, at its own secure web address, and see its history
- Put products in a cart on a published store, and place an unpaid test order. Its owner sees it in a list that can only be read.
- Search a store by words, look at up to 5 pictures of a product, and ask its owner about it with WhatsApp
- Send a link of a store or product, with a preview for messengers
- Say how shoppers pay, where a store delivers, and what happens with returns, and ask for real orders
- Take real orders, once you allow it: the shopper pays the owner directly, and the owner confirms the money and delivers
- Help with a damaged, wrong, or missing product: the shopper asks on the page of the order, and the owner answers there
- Send photos in the size of the shopper's screen, also in stores that are online already
- Refuse forbidden goods and businesses, with a person who decides about unclear ones and objections
- Lower prices for a time, and make codes for discounts
- Get a receipt with tax for each paid real order, and a month of them as one file
- Protect an account with a code from an app, and see where one is signed in
- Choose English or Somali for a store's buttons and messages, once a Somali speaker has approved the words
- Background jobs that survive a crash

### What only the project owner can do

| Needed for | Do this |
|------------|---------|
| Pictures | Add the three Cloudflare lines to the server's settings, as in [infra/server/README.md](infra/server/README.md). They work on the owner's computer. |
| Final review | Watch five people with [docs/five-testers.md](docs/five-testers.md) |
| Final review | Do the open steps in [docs/acceptance.md](docs/acceptance.md) on the real server |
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

Nothing is left to do here.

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
| 6B. The server | Store Builder on the server with HTTPS, backups, rate limits on the public product data, and gVisor tested | None | **Done.** Running since 2026-12-24. The safety check and a first backup passed there. Set up with this [guide](infra/server/README.md). |
| 6C. First real store | A real store on the owner's server, opened and checked | T005, and the real run of T074 | **Done** on 2026-12-25. The server replaced Vercel, because the owner could not open Vercel's addresses. The text model comes from an online service. The first store, a candle shop, opened with 15 working pages. Its products showed supplier details, which are now left out. |

```text
Follow the "Rules for Every Step" in PHASES.md. Build Phase 6: putting a store online.

All three steps are done.

Hosting for the API and database: my Hostinger server with Dokploy, at store.garaadcommerce.tech

- Stores are published on the same server. Vercel is not used.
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

Tasks: T075 to T086, and T118. Read "T008 measurements" in research.md first, and do its three points.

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

Done when: all eleven acceptance criteria pass with the real models and the real server.
```

---

## Phase 10: New Design for the Workspace

**You will be able to**: work in a new look, see every step of a store in one menu, and switch between light and dark.

**Needs first**: nothing. The specification was approved on 2026-12-25, and all parts are built. To see the design, open
[design-preview.html](design-preview.html).

Do the five parts one after another. Copy this prompt, and write the number of the part into it.

```text
Follow the "Rules for Every Step" in PHASES.md. Build part [1 to 5] of the new design in specs/002-workspace-redesign.

Part 1: T201 to T211. Part 2: T212 to T219. Part 3: T220 to T227. Part 4: T228 to T236. Part 5: T237 to T246.

- design-preview.html decides how pages look. Today's website decides what they do and say.
- Do not change the shoppers' stores, the agents, the database, or the safety rules.
- Show me every changed page beside the preview, and wait for my answer before the next part.

Done when: all tests pass, the changed words are listed, and I like what I see.
```

---

## Phase 12: Real Store Owners

**You will be able to**: let real people make stores, take them offline, delete them, and get back in after forgetting a password. You hear of
problems first, and can step in.

**Needs first**: nothing for Releases 1 to 3. Release 4 needs your country, a lawyer, and a Somali speaker. The first real owner needs a private AI
service.

Do the releases one after another. Copy this prompt, and write the number of the release into it.

```text
Follow the "Rules for Every Step" in PHASES.md. Build release [1 to 6] of specs/004-real-users.

Release 1: T401 to T418. Release 2: T419 to T431. Release 3: T432 to T440. Release 4: T441 to T456. Release 5: T457 to T474.
Release 6: T475 to T480, then the final checks T481 to T486.

- Choose no service that costs money. Use the pretend ones, and tell me what I have to decide.
- Do not change the shoppers' stores, the agents, or the safety rules.
- Stop at every task that says "Needs the owner".

Done when: all tests pass, every published store still opens, and I have looked at the new pages.
```

---

## Phase 13: Customer Journey

**You will be able to**: let shoppers find a product, decide, pay the owner directly, follow the order, and get help.

**Needs first**: nothing for Release 1 and 2. Real orders need everything under "What must be true first" in the
[specification](specs/005-customer-journey/spec.md).

```text
Follow the "Rules for Every Step" in PHASES.md. Build release [1 to 5] of specs/005-customer-journey.

The tasks of each release are in tasks.md. preview.html shows how the pages look.

- Store Builder never receives, holds, or sends money.
- Do not give the agents new abilities.
- Stop at every task that says "Needs the owner".

Done when: all tests pass, older stores still open, and I have looked at the new pages.
```

---

## Not Sure Where You Are?

```text
Read PHASES.md and tasks.md in the Store Builder project, and check them against the code. Tell me in plain words what
is done, what is next, and what you need from me. Do not change anything yet.
```
