# Tasks: Store Admin

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Written first, because the project's rules ask for it.

**Numbers** start at T301. `[P]` means that it can be done beside others. Every task belongs to the project owner, `ayuubabdi000`.

**Before any task**: the owner approved this folder on 2026-12-26 (Principle VI of the constitution).

**After every story**: all automatic tests pass, the owner looks at the pages, and decides about sending them to the server.

---

## Phase 1: Setup

- [x] T301 Decide about the design kit. **Decided by the owner on 2026-12-27**: go on without it, because its maker and license could not be found. · NFR-208
- [x] T302 [P] Make a new preview of the four pages from the website's own styles, on a computer and a phone, light and dark, in `admin-preview.html`. **Approved by the owner on 2026-12-27.** · NFR-208

---

## Phase 2: Foundation

- [x] T303 Write the migration for the fields `Order.state`, `Order.revision`, `Order.state_changed_at`, `Order.stock_taken`, the collection `stock` with `Stock.quantity`, and the indexes of `data-model.md`, in `apps/api/migrations/0012_store_admin.py` · FR-201, FR-213
- [x] T304 Add `stock` to the store collections in `apps/api/src/store_builder/core/database.py`, the three events of `data-model.md` in `apps/api/src/store_builder/core/events.py`, and an example record in `apps/api/tests/security/test_store_isolation.py` · NFR-201, NFR-202
- [x] T305 [P] Build the parts that all lists share, page numbers and the cards, in `apps/workspace/src/app/globals.css`, and times in the owner's time zone, in `apps/workspace/src/components/When.tsx` · NFR-204

**Checkpoint**: old orders and old stores work as before, with the new migration.

---

## Phase 3: User Story 1 - Work through orders (P1)

**Goal**: an owner can find, finish, and cancel orders.

**Independent Test**: three orders, one done and one canceled. Numbers, tabs, and list agree.

- [x] T306 [P] [US1] Write tests for each change of state in `data-model.md`, two windows, an order without the new fields, 60 orders in pages, and the search, in `apps/api/tests/integration/test_order_states.py` · FR-201 to FR-207
- [x] T307 [P] [US1] Write the browser test for orders and the menu, also on a phone, in `tests/e2e/order.spec.ts` and `menu.spec.ts`. It uses the store that is published there anyway, which saves minutes in each run. · FR-202, FR-204, FR-205, FR-220, FR-221
- [x] T308 [US1] Build the changes of state (`Order.state`, `Order.revision`) in `apps/api/src/store_builder/commerce/order_states.py` · FR-201 to FR-203, FR-207
- [x] T309 [US1] Build the list with pages and counts, the search, and one order, as in `contracts/admin-api.md`, in `apps/api/src/store_builder/commerce/order_routes.py` · FR-204 to FR-206
- [x] T310 [US1] Give the steps route the marks of `contracts/admin-api.md` in `apps/api/src/store_builder/workspaces/steps.py`, and update `apps/api/tests/integration/test_steps.py` · FR-220
- [x] T311 [US1] Give the admin its own menu, without the steps, as in `contracts/menu-ui.md`, with the look of `admin-preview.html`, in `apps/workspace/src/lib/steps.ts`, `apps/workspace/src/components/Menu.tsx`, and `Frame.tsx`. Entries appear when their story is built. · FR-220
- [x] T312 [US1] Build "Orders" with numbers, tabs, search, and pages in `apps/workspace/src/app/workspaces/[id]/orders/page.tsx`, and one order in `orders/[number]/page.tsx` · FR-202, FR-204 to FR-206, FR-221
- [x] T313 [US1] Update the tests that say "Test orders", nine steps, or "it can only be read", in `tests/e2e/`, and FR-041 in `specs/001-store-builder-mvp/spec.md` with a note · FR-207, FR-220
- [x] T314 [US1] Run all tests, and show the owner the pages beside `admin-preview.html` · NFR-204

**Checkpoint**: the smallest useful part. It can go online by itself.

---

## Phase 4: User Story 2 - See how the store does (P2)

**Goal**: one page that says how the store does, and what needs the owner.

**Independent Test**: compare every number with a calculation by hand.

- [x] T315 [P] [US2] Write tests with orders on known days, two time zones, midnight, canceled orders, no orders, and wrong values, in `apps/api/tests/integration/test_overview.py` · FR-208 to FR-212
- [x] T316 [US2] Build the overview as in `data-model.md` ("Calculated, never saved") in `apps/api/src/store_builder/commerce/overview.py`, and register it in `apps/api/src/store_builder/app.py` · FR-208, FR-209, FR-211, FR-212
- [x] T317 [P] [US2] Build the chart with its table for screen readers in `apps/workspace/src/components/Chart.tsx` · FR-210
- [x] T318 [US2] Build the page with its empty state in `apps/workspace/src/app/workspaces/[id]/overview/page.tsx`, and lead owners of published stores there in `apps/workspace/src/lib/steps.ts` · FR-208 to FR-212, FR-221, FR-222
- [x] T319 [US2] Add the overview to `tests/e2e/order.spec.ts`, run all tests, and show the owner the page beside the preview · FR-208, FR-222, NFR-204

**Checkpoint**: an owner knows after one look what to do.

---

## Phase 5: User Story 3 - Keep count of stock (P3)

**Goal**: a store never sells what it does not have.

**Independent Test**: 2 pieces, order 2, not available. Cancel, available again.

- [x] T320 [US3] Look at how a store that is published already words it when only a part of the wanted pieces is left, and write the result into `research.md` · FR-215, NFR-206
- [x] T321 [P] [US3] Write tests for 20 shoppers and 5 pieces, canceling with `Order.stock_taken`, versions, products that are not counted, two windows, removed products and sizes, and no number in any answer for shoppers, in `apps/api/tests/integration/test_stock.py` · FR-213 to FR-217
- [x] T322 [US3] Build the numbers (`Stock.quantity`), the levels, and the one place that decides about "available", in `apps/api/src/store_builder/commerce/stock.py` · FR-213, FR-215, FR-217
- [x] T323 [US3] Use it in `apps/api/src/store_builder/commerce/carts.py`, `storefront_routes.py`, and for the preview in `apps/api/src/store_builder/sandbox/proxy.py` · FR-215, FR-217
- [x] T337 [US3] Add the stock to the owner's download in `apps/api/src/store_builder/accounts/export.py`, and test that deleting a store or account deletes it, and that a blocked account cannot change it, in `apps/api/tests/integration/test_stock.py` · FR-213, NFR-201
- [x] T324 [US3] Take the pieces in the transaction of an order in `apps/api/src/store_builder/commerce/orders.py`, and return them when canceling in `order_states.py` · FR-214, FR-216
- [x] T325 [US3] Build the page in `apps/workspace/src/app/workspaces/[id]/stock/page.tsx`, its mark in the menu, and the numbers of sold-out and almost sold-out products under "What needs you" on the dashboard · FR-212, FR-213
- [x] T326 [US3] Add stock to `tests/e2e/order.spec.ts`, run all tests, and show the owner the page beside the preview · FR-213 to FR-217, NFR-204, NFR-206

**Checkpoint**: stock and orders always agree.

---

## Phase 6: User Story 4 - Look up a customer (P4)

**Goal**: an owner can answer a shopper, and forget them on request.

**Independent Test**: two orders with one address and one with another. Forget one shopper.

- [x] T327 [P] [US4] Write tests for groups, sums without canceled orders, details that are deleted, forgetting, and addresses without personal details, in `apps/api/tests/integration/test_customers.py` · FR-209, FR-218, FR-219, NFR-202, NFR-203
- [x] T328 [US4] Build the list, one customer, and forgetting as in `contracts/admin-api.md`, in the same way as for one order (`LeavingData.forget_shopper`), in `apps/api/src/store_builder/commerce/customers.py`, and register it in `app.py` · FR-218, FR-219
- [x] T329 [US4] Build the pages in `apps/workspace/src/app/workspaces/[id]/customers/page.tsx` and `customers/[number]/page.tsx` · FR-218, FR-219, FR-221
- [x] T330 [US4] Add customers to `tests/e2e/order.spec.ts`, run all tests, and show the owner the pages beside the preview · FR-218, FR-219, NFR-204

---

## Phase 7: Final checks

- [ ] T331 [P] Plant a shopper's name, and look for it in logs, events, and addresses, in `apps/api/tests/security/test_secret_leaks.py` · NFR-201, NFR-202
- [ ] T332 [P] Add all new pages to `tests/e2e/accessibility.spec.ts` · NFR-204
- [ ] T333 Fill a test database with 5,000 orders, measure each route with `tests/evaluation/admin_times.py`, and record it in `docs/measurements.md` · NFR-205
- [ ] T334 Confirm that `storefront/`, `sandbox/`, and the agents are unchanged, and that a store published before takes an order, with `quickstart.md` · NFR-206, NFR-207
- [ ] T335 Update `SCREENS.md`, `docs/acceptance.md`, `PHASES.md`, and the question for the testers in `docs/five-testers.md` · FR-220
- [ ] T336 Go through `quickstart.md` on the real server and on a real phone. **Needs the owner.** · NFR-204

---

## Order

```text
Setup → Foundation → Story 1 → Story 2 → Story 3 → Story 4 → Final checks
```

- Story 1 needs the foundation. All others need the states and the menu of Story 1.
- Story 2, Story 3, and Story 4 do not need each other. The overview shows sold-out products only after Story 3.

**At the same time**: T306 and T307. T315 and T317. T331 and T332.

## Smallest Useful Part

Phases 1 to 3 (T301 to T314): orders that an owner can really work with. Stop here, and see whether it helps, before building more.

## Requirement Coverage

| Requirement | Tasks | Requirement | Tasks |
|-------------|-------|-------------|-------|
| **FR-201** | T303, T306, T308 | **FR-216** | T321, T324, T326 |
| **FR-202** | T306 to T308, T312 | **FR-217** | T321 to T323, T326 |
| **FR-203** | T306, T308 | **FR-218** | T327 to T330 |
| **FR-204** | T306, T307, T309, T312 | **FR-219** | T327 to T330 |
| **FR-205** | T306, T307, T309, T312 | **FR-220** | T307, T310, T311, T313, T335 |
| **FR-206** | T306, T309, T312 | **FR-221** | T307, T312, T318, T329 |
| **FR-207** | T306, T308, T313 | **FR-222** | T318, T319 |
| **FR-208** | T315, T316, T318, T319 | **NFR-201** | T304, T331 |
| **FR-209** | T315, T316, T318, T327 | **NFR-202** | T304, T327, T331 |
| **FR-210** | T315, T317, T318 | **NFR-203** | T327 |
| **FR-211** | T315, T316, T318 | **NFR-204** | T305, T314, T319, T326, T330, T332, T336 |
| **FR-212** | T315, T316, T318, T325 | **NFR-205** | T333 |
| **FR-213** | T303, T321, T322, T325, T326 | **NFR-206** | T320, T326, T334 |
| **FR-214** | T321, T324, T326 | **NFR-207** | T334 |
| **FR-215** | T320 to T323, T326 | **NFR-208** | T301, T302 |
