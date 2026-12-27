# Implementation Plan: Store Admin

**Branch**: `003-store-admin` | **Date**: 2026-12-26 | **Spec**: [spec.md](./spec.md)

## Summary

The workspace gets four pages for running a store: Dashboard, Orders, Customers, and Stock. Orders get a state. Stock is a new small
collection, and an order takes its pieces from it in the same transaction in which it is made. Dashboard and customers are
calculated from the orders and never saved. The shared storefront, the AI agents, and the sandbox do not change.

## Technical Context

**Language/Version**: Python 3.13 in the API, TypeScript 7.1 with React 19 in the workspace

**Primary Dependencies**: FastAPI and Next.js 16.5, as today. **No new package**. The chart is drawn as SVG by a small component.

**Storage**: MongoDB. One migration, `0012_store_admin.py`: three optional fields for orders, one new collection `stock`, three indexes

**Testing**: pytest with a real MongoDB, Playwright with axe, as today

**Target Platform**: Current browsers from 360 to 1440 pixels, and the owner's own server

**Project Type**: Web application in an existing repository

**Performance Goals**: each page within 1 second with 5,000 orders in the store (proposed target, NFR-205)

**Constraints**: no change to `storefront/`, published stores work without publishing again, names stay out of addresses and logs

**Scale/Scope**: 4 new pages, 2 pages below them, 9 routes, 1 migration, up to 100 products with 50 versions each

## Constitution Check

| Principle | Effect of this feature | Result |
|-----------|------------------------|--------|
| I. Store Builder owns the commerce backend | Order states and stock are our own data and code. No outside platform. | Pass |
| II. Frontend-only AI sandbox | No change. Agents get no tool for orders, stock, or customers. | Pass |
| III. Generated output is untrusted | Nothing is generated | Pass |
| IV. Store isolation | Every route uses the existing ownership check, and every query the shared data layer. `stock` is added to the store collections, and to the isolation test, which demands an example of each. | Pass |
| V. Deterministic by default | All numbers and changes are plain code (NFR-207) | Pass |
| VI. Specification before code | The owner approved this folder on 2026-12-26 | Pass |
| Scope: "no advanced analytics" in the MVP | The MVP is finished. The overview only adds up the store's own orders. It follows nobody and predicts nothing. | Pass, recorded here |

**After the design (Phase 1)**: unchanged. There is no violation to justify.

## How It Is Built

### 1. States of an order

`new ⇄ done`, and `new → canceled`. Each order gets a `state`, a `revision`, and `state_changed_at`. A change names the revision that the
owner saw, so a second window cannot overwrite it (FR-203). Each change is saved together with an event that holds the order's
number, and never a name (NFR-202). The database still refuses an order that is not a test.

### 2. Stock

Stock is **not** a field of the product. The product editor replaces all versions at once, so it could overwrite a number that an order
has just changed. A record of its own avoids this.

- An order adds one more part for each counted line to the transaction that exists already: "take 2 where at least 2 are left". If one
  part finds nothing, nothing is saved, and the shopper sees the cart again. This is the same way in which an open cart becomes an
  order today.
- The order remembers in `stock_taken` what it took, so that canceling returns exactly that (FR-216), also when counting began later.
- "Available" for shoppers is calculated in one place, `commerce/stock.py`, which the cart, the shop's own product answers, and the preview
  use. Published stores already read availability at every visit, and know how to show "not available". That is why they need no
  new version (FR-215, NFR-206).
- When the owner writes a number, the request names the number that they saw. If an order changed it in the meantime, they are asked
  to look again.

### 3. Dashboard and customers

Both are calculated by the database for each request, with one or two aggregations and the index on `created_at`. The browser sends its
time zone, such as `Africa/Nairobi`, so that a day begins at the owner's midnight. An unknown zone is refused. The database itself decides when a day
begins, also where the clocks change, because it knows the zones on every computer.

Customers are groups of orders by email address, only where it is still known. In web addresses a customer is "the shopper of order
17", so neither a name nor an email address is ever in an address or log (NFR-202). For the same reason a search for a name is sent
in the body of a request.

### 4. Pages

| Page | Address below `/workspaces/{id}` | Arrangement, as in `admin-preview.html` |
|------|----------------------------------|----------------------------------------|
| Dashboard | `/overview` | One sentence with sales, a bar for each day, what needs the owner, best sellers, latest orders |
| Orders, one order | `/orders`, `/orders/{number}` | Cards with "Mark as done" and "Cancel…", choices by state, a search |
| Customers, one customer | `/customers`, `/customers/{number}` | One line for each person, and their orders as cards |
| Stock | `/stock` | One line for each product, with its number to change |

They use the frame, colors, cards, and labels of the website. Lists are cards, which need no other form on a phone. `components/Chart.tsx` draws bars as SVG, and a hidden table holds the same numbers for screen
readers (FR-210).

### 5. Menu

Two menus in the same frame. The pages for making a store keep their menu with eight steps, and `Step 4 of 8` replaces
`Step 4 of 9`. The admin has a menu of its own with four pages. "Edit your store" and "Run your store" lead from one to the other.
The address decides which menu is shown. The route for the steps keeps its answer, and gets the marks for the new pages.
See [contracts/menu-ui.md](contracts/menu-ui.md).

### 6. What came with real store owners

`specs/004-real-users` was built in between. This feature must fit to it (added on 2026-12-27):

- `stock` is a store collection, so it is deleted with a store or account. Its numbers, and the states of orders, are in the owner's download.
- Forgetting one shopper exists: `POST /orders/{number}/forget`. "Customers" uses the same way for all orders of a person, with a record in
  `deletions`, so that a restored backup does not bring the name back.
- "Orders" keeps the button for forgetting the shopper of one order.
- A blocked account, or a store that is being deleted, can look at its orders and stock, but not change them. The search sends its text in the
  body, so it is refused then too.
- The migration keeps the number `0012`. It runs after `0018` on the real server, and only adds to the rules of `orders`.

## Risks

| Risk | Answer |
|------|--------|
| Two orders take the last piece | One transaction with a condition. A test with 20 shoppers at once proves it (SC-203). |
| The new program meets old orders, or the old program still runs during an update | The new fields are optional in the database, and a missing state means "new" |
| Personal details end up in logs or addresses | Order numbers instead of names, searches in the body, and a test that plants a name and looks for it |
| Pages get slow with many orders | Indexes, pages of 25, and a measurement with 5,000 orders before the end |
| It looks like a real shop, although nobody pays | "Every order is a test" stays on every page with orders (FR-221) |
| The testers meet a half-finished admin | Each story is complete by itself, and goes online only after the owner's yes |

## Project Structure

### Documentation (this feature)

```text
specs/003-store-admin/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── admin-api.md
│   └── menu-ui.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0012_store_admin.py                    # new
├── src/store_builder/commerce/
│   ├── order_routes.py                               # list, search, one order, state
│   ├── order_states.py                               # new: allowed changes, canceling
│   ├── stock.py, stock_routes.py                     # new: numbers and availability, and the owner's routes
│   ├── overview.py                                   # new
│   ├── customers.py                                  # new
│   └── orders.py, carts.py, storefront_routes.py     # use stock.py
├── src/store_builder/core/{database,events}.py       # new collection, new events
├── src/store_builder/workspaces/steps.py             # marks for the new pages
└── tests/integration/test_{order_states,stock,overview,customers}.py   # new
apps/workspace/src/
├── app/workspaces/[id]/{overview,orders,orders/[number],customers,customers/[number],stock}/
├── components/{Chart,Pages}.tsx                      # new
├── components/{Menu,Frame}.tsx, lib/{steps,api}.ts
tests/e2e/order.spec.ts                               # the way of an order, from the shopper to the admin
```

**Structure Decision**: Everything stays in the two existing programs. `storefront/`, `sandbox/`, and the agents are not touched.

## Complexity Tracking

No violations. One new collection is needed. The simpler way, a number inside the product, would lose orders' changes when the owner
saves the product at the same time.
