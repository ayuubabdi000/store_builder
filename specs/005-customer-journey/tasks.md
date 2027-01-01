# Tasks: The Complete Customer Journey, with Manual Payment

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Written first, because the project's rules ask for it.

**Numbers** start at T501. `[P]` means that it can be done beside others. Every task belongs to the project owner, `ayuubabdi000`.

**Before any task**: the owner approved the specification, the plan, and this list on 2026-12-27 (Principle VI of the constitution).

**After every release**: all automatic tests pass, the owner looks at the pages, and decides about sending them to the server.

Short names: `STORE` is `storefront/src`, `API` is `apps/api/src/store_builder`, `TESTS` is `apps/api/tests/integration`, and `PAGES` is `apps/workspace/src/app`.

---

## Phase 1: Foundation

- [x] T501 Write the migration `apps/api/migrations/0019_customer_journey.py` with the fields, rules, and indexes of `data-model.md`: `selling`, `stores.real`, and the new `orders` fields (`Order.step`, `Order.payment`, `Order.delivery`, `Order.customer_phone`, `Order.customer_address`, `Order.requests`, `Order.answer`), and `Product.pictures`. Old records stay valid. · NFR-405
- [x] T502 Add `selling` to the store collections in `API/core/database.py`, the five events of `data-model.md` in `API/core/events.py`, and examples in `apps/api/tests/filled.py`, so that download and deletion are tested with them · FR-431, NFR-401
- [x] T503 [P] Make a preview of the shopper's pages and of "Payment and delivery" from the present styles, on a phone and a computer, and of the changed product page, search, and cart, in `specs/005-customer-journey/preview.html`. **Approved by the owner on 2026-12-27.** · NFR-403
- [ ] T504 Try which picture WhatsApp shows for a link, with a published test store on the real server and a picture in two formats and sizes, and record it in `research.md`. **Needs the owner's phone.** · FR-432

**Checkpoint**: old orders and old stores work as before, with the new migration.

---

## Phase 2: Release 1, User Story 1 - Arrive and find (P1)

**Goal**: a shopper understands the store at once, and finds what they want.

**Independent Test**: from a link in a messenger to another product, by its name and by a word of its description.

- [x] T505 [P] [US1] Write tests for the search (order of results, capital letters, accents, beginnings of words, nothing found, together with filters) in `storefront/tests/search.test.ts`, and for complete words in both languages in `storefront/tests/words.test.ts` · FR-433 to FR-436
- [x] T506 [US1] Build the search in `STORE/lib/search.ts` and its pages in `STORE/app/search/` · FR-433 to FR-435, FR-453
- [x] T507 [US1] Move all fixed words into `STORE/lib/words.ts` in English and Somali, use them in `STORE/app/`, `STORE/components/`, and `STORE/sections/`, and name the language in `STORE/app/layout.tsx` · FR-436
- [x] T508 [US1] Add `language` and `listed` to the settings of `data-model.md` in `API/commerce/store_config.py`, their route in `API/commerce/provisioning.py`, and both choices on the page "Your store" in `PAGES/workspaces/[id]/preview/` · FR-436, FR-437
- [x] T509 [US1] Give every page its preview for messengers in `STORE/app/`, and tell a store its own address in `API/previews/pages.py` · FR-432, FR-437
- [x] T510 [US1] Add "Search" to `STORE/components/Header.tsx`, and the field to the protected page `STORE/app/products/page.tsx`, which every menu leads to. Give the line on every page the store's language in `API/trust/line.py` · FR-433, NFR-408

---

## Phase 3: Release 1, User Story 2 - Decide about a product (P1)

**Goal**: a product's page answers the questions before buying.

**Independent Test**: a product with three pictures, on a phone and with only the keyboard.

- [x] T511 [P] [US2] Write tests for several pictures (`Product.pictures`): order, limits, another store's picture, a picture that a version shows, and the public product, in `TESTS/test_store_pictures.py` · FR-438, NFR-401
- [x] T512 [US2] Keep up to 4 more pictures in `API/images/storage.py`, `API/images/routes.py`, and `API/commerce/products.py`, and show them in `API/commerce/storefront_routes.py` · FR-438
- [x] T513 [US2] Choose and arrange them in `PAGES/workspaces/[id]/images/` · FR-438
- [x] T514 [US2] Show and enlarge them in `STORE/sections/ProductDetails.tsx` with a new `STORE/components/Gallery.tsx` · FR-438, NFR-403, NFR-409
- [x] T515 [US2] Show other products and "Ask about this product" on the same page. Tests for the choice in `storefront/tests/catalog.test.ts`. · FR-440, FR-441

---

## Phase 4: Release 1, User Story 3 - A cart that helps (P2)

**Goal**: nobody gives up at the cart.

**Independent Test**: 3 wanted, 2 left, and checkout is one press away.

- [x] T516 [P] [US3] Write tests for `left`, which appears only if too few are there, in `TESTS/test_stock.py` · FR-442
- [x] T517 [US3] Answer it in `API/commerce/carts.py`, and offer the number in `STORE/components/cart/CartContents.tsx` and `STORE/lib/cart.tsx` · FR-442
- [x] T518 Build stores with parts that AI has changed, from before this release, and open every page, in `apps/api/tests/integration/test_versions.py` · NFR-405, NFR-408
- [x] T519 Write the browser test from the link to the cart, in English and Somali, in `tests/e2e/shopping.spec.ts`, and run all tests · FR-453, NFR-403

**Checkpoint**: Release 1 can go to the server. It is useful for test stores too.

---

## Phase 5: Release 2, User Story 5 - Prepare a store (P1)

**Goal**: an owner can say how to pay and where they deliver, and gets the operator's yes. Shoppers see no change.

**Independent Test**: each missing part is named, and without a yes nothing is real.

- [x] T520 [P] [US5] Write tests for ways to sell, what is missing, the password, two windows, asking, and two owners, in `TESTS/test_selling.py` · FR-401 to FR-405, NFR-401
- [x] T521 [P] [US5] Write tests for the requests, yes, no, stop, missing terms, and the record, in `TESTS/test_operator.py` · FR-401, FR-406
- [x] T522 [US5] Build the rules (`selling.methods`, `selling.areas`, `selling.collect`, `selling.returns`, `selling.return_days`, `selling.pay_hours` of `data-model.md`) and what is missing in `API/commerce/selling.py` · FR-402, FR-403, FR-405, FR-445
- [x] T523 [US5] Build the routes of `contracts/owner-api.md` in `API/commerce/selling_routes.py`, with the password and the message `payment_changed` in `API/mail/texts.py`, in both languages · FR-402 to FR-405
- [x] T524 [US5] Build the routes of `contracts/operator-api.md` in `API/operator/routes.py` · FR-401, FR-406
- [x] T525 [US5] Build the page "Payment and delivery" in `PAGES/workspaces/[id]/selling/`, and its place in the admin's menu in `apps/workspace/src/lib/steps.ts` · FR-402 to FR-405, NFR-403
- [x] T526 [US5] Build "Requests" in `PAGES/operator/requests/page.tsx` and the count in the operator's overview · FR-406
- [x] T527 [US5] Give a version the notice that fits the permission in `API/commerce/store_config.py`, and let the check of a store look for exactly this one in `API/agents/edit_steps.py`. Tests in `apps/api/tests/unit/test_store_config.py`. No agent chooses it. · FR-401, NFR-405, NFR-406
- [x] T528 [US5] Write the browser test for preparing and asking in `tests/e2e/selling.spec.ts`, and run all tests · NFR-403
- [x] T529 [US2] Build `/-/info` with delivery, ways to pay, and returns in `API/shopping/pages.py`, link it from `STORE/sections/ProductDetails.tsx` and the line, and name the lowest delivery price in the cart (`API/commerce/carts.py`, `STORE/components/cart/CartContents.tsx`) · FR-439, FR-443, NFR-408

**Checkpoint**: Release 2 can go to the server. Nobody can place a real order yet.

---

## Phase 6: Release 3, User Story 4 - Order and pay (P1)

**First of all**: `REAL_ORDERS` stays off on the server until this release and the next one are finished. A store may never say that shoppers pay, while its orders are only tests.

**Goal**: a shopper orders, sees whom to pay, and enters the payment number.

**Independent Test**: sum, receiver, and order number on the page are the same as the owner sees.

- [x] T530 [P] [US4] Write tests for each field, areas, collecting, cash with a highest sum, sums, changes in between, a double press, copies in the order, and two stores, in `TESTS/test_real_orders.py` · FR-407 to FR-411, NFR-401
- [x] T531 [P] [US4] Plant a name, phone number, address, payment number, and link, and look for them in logs, events, alarms, texts for the AI, and the store's own program, in `apps/api/tests/security/test_secret_leaks.py` · FR-413, NFR-402
- [x] T532 [US4] Build the private link in `API/shopping/links.py`, and hide it in the record of visits in `API/core/logging.py` · FR-422, NFR-402
- [x] T533 [US4] Build real orders in `API/commerce/orders.py`: delivery (`Order.delivery`), sums (`Order.goods_minor`), copies of the payment details (`Order.payment`), and the first step · FR-408, FR-409, FR-414
- [x] T534 [US4] Write the words of all pages in English and Somali in `API/shopping/words.py`, with the fixed sentences of `contracts/shopper-pages.md` · FR-410, FR-412, FR-428, FR-430
- [x] T535 [US4] Build the pages for details, checking the sum, returns, and payment as in `contracts/shopper-pages.md` in `API/shopping/pages.py`, and let `API/deployments/gateway.py` answer `/checkout` in real stores · FR-407 to FR-413, FR-429
- [x] T536 [US4] Limit orders and payment numbers for each visitor in `API/shopping/pages.py` · NFR-407
- [x] T537 [US4] Update the privacy page and the line on every page in `API/trust/pages.py` and `API/trust/line.py`, and the draft in `apps/workspace/src/texts/legal/`. **A lawyer has to approve it later.** · FR-428, FR-429

---

## Phase 7: Release 3, User Story 6 - Confirm and deliver (P1)

**Goal**: the owner leads each order to its end.

**Independent Test**: a paid order, a wrong number, and one with cash each come to the right end.

- [x] T538 [P] [US6] Write tests for every row of "Steps" in `data-model.md` and for every other change, which must be refused, with two windows, too little and too much money, a number used twice, and money to return, in `TESTS/test_order_steps.py` · FR-414 to FR-418
- [x] T539 [US6] Build the steps (`Order.step`, `Order.steps`) with the stock in one transaction in `API/commerce/order_steps.py` · FR-414 to FR-418
- [x] T540 [US6] Build the routes of `contracts/owner-api.md` for orders in `API/commerce/order_routes.py`, and close `PATCH` for real orders · FR-414 to FR-417, FR-420
- [x] T541 [US6] Count only paid real orders as sales, and find customers by phone number, in `API/commerce/overview.py` and `API/commerce/customers.py`. Tests in `TESTS/test_overview.py` and `TESTS/test_customers.py`. · FR-420, FR-421
- [x] T542 [US6] Set `Order.details_until` with the steps, and delete all new details, in `API/core/database.py`. Tests in `TESTS/test_deleting.py`. · FR-427
- [x] T543 [US6] Add the new details to the download in `API/accounts/export.py`. Tests in `TESTS/test_export.py`. · FR-431
- [x] T544 [US6] Show steps, payment, delivery, and money to return in `PAGES/workspaces/[id]/orders/` and `overview/`, and phone numbers in `customers/` · FR-416 to FR-418, FR-420
- [x] T545 [US6] Write the browser test of the whole way, on a phone and with only the keyboard, in `tests/e2e/selling.spec.ts`, and run all tests · NFR-403

**Checkpoint**: Release 3 can go to the server, for invented orders only.

---

## Phase 8: Release 4, User Story 8 - Follow an order (P2)

**Goal**: the shopper sees where the order is.

**Independent Test**: the link works on another phone, and a changed one shows nothing.

- [x] T546 [P] [US8] Write tests for each step on the page, shortened details, wrong links, canceling, changed payment details, a stopped, blocked, or closed store, and reports, in `TESTS/test_real_orders.py` · FR-422 to FR-424, FR-426
- [x] T547 [US8] Complete the private page in `API/shopping/pages.py`: all steps, canceling, contact, copying, and WhatsApp · FR-422 to FR-424
- [x] T548 [US8] Report an order in `API/trust/pages.py`, and show its steps without details to the operator in `API/operator/routes.py` and `PAGES/operator/reports/` · FR-426
- [x] T549 [US8] Send one message for each step in `API/mail/texts.py` and `API/mail/sending.py`, in the shopper's language. Tests in `TESTS/test_mail.py` and `TESTS/test_without_services.py`. · FR-425

---

## Phase 9: Release 4, User Story 7 - Unpaid orders end (P2)

**Goal**: nobody can keep the pieces without paying.

**Independent Test**: the last piece is free again after the time, and a reported payment never ends by itself.

- [x] T550 [P] [US7] Write tests for the time limit, a stop in the middle, a payment number in the same moment, late money, and too few pieces, in `TESTS/test_ending.py` · FR-419
- [x] T551 [US7] End unpaid orders in `API/commerce/ending.py`, each minute in `API/jobs/worker.py` · FR-419
- [x] T552 [US7] Take up an ended order in `API/commerce/order_steps.py`, and remind the owner of payments that wait, on the Dashboard · FR-419, FR-420

---

**Checkpoint**: Release 4 can go to the server. The first real orders are possible, once everything under "What must be true first" is done.

---

## Phase 10: Release 5, User Story 9 - Help and returns (P2)

**Goal**: a problem is solved on the page of the order.

**Independent Test**: a damaged product is reported, accepted, and paid back, and both pages agree at each step.

- [x] T553 [P] [US9] Write tests for each reason and its time, one open request, answers, money, stock, two windows, and deletion of details while one is open, in `TESTS/test_requests.py` · FR-444 to FR-448, FR-427
- [x] T554 [US9] Build the rules of `Order.requests` in `API/commerce/requests.py`, and the owner's route in `API/commerce/order_routes.py` · FR-444 to FR-447
- [x] T555 [US9] Add "Something is wrong" and the answers to the private page in `API/shopping/pages.py`, with words in both languages in `API/shopping/words.py` · FR-444 to FR-446, FR-430
- [x] T556 [US9] Show and answer requests in `PAGES/workspaces/[id]/orders/`, and name them on the Dashboard in `API/commerce/overview.py` and `PAGES/workspaces/[id]/overview/` · FR-446 to FR-448

---

## Phase 11: Release 5, User Story 10 - Come back (P3)

**Goal**: a happy customer buys again without an account.

**Independent Test**: two orders on one device, the first one again, and then an empty list.

- [x] T557 [P] [US10] Write tests for the list of a device, another store, a list that is too long, ordering again with missing products and new prices, and the answer, in `TESTS/test_real_orders.py` · FR-449 to FR-452
- [x] T558 [US10] Build the list in `API/shopping/device.py`, and "My orders" and "Order again" in `API/shopping/pages.py`, and link it from `API/trust/line.py` · FR-449, FR-450, NFR-408
- [x] T559 [US10] Add "How was it?" (`Order.answer`) to the private page, and show it to the owner in `PAGES/workspaces/[id]/orders/[number]/page.tsx` · FR-451
- [x] T560 [US10] Name the new cookie on the privacy page in `API/trust/pages.py` · FR-428, FR-452

---

## Phase 12: Final Checks

- [x] T561 [P] Check all new pages like the others: in `tests/e2e/selling.spec.ts`, `buying.spec.ts`, and `help.spec.ts`, which already open them, so that `accessibility.spec.ts` does not get longer · NFR-403
- [x] T562 [P] Measure the first page, a product with 5 pictures, and the payment page at 400 kilobits a second with `tests/evaluation/slow_pages.cjs`, and record it in `docs/measurements.md` · NFR-404, NFR-409
- [x] T563 [P] Order the last 5 pieces with 20 shoppers, also with the time limit, in `TESTS/test_real_orders.py` · FR-419
- [x] T564 Confirm that a store published before this feature still takes a test order, and that no agent got a new tool · NFR-405, NFR-406
- [x] T565 Update `PHASES.md`, `SCREENS.md`, `README.md`, `infra/server/README.md` (a new secret ends all links), `docs/production-ready.md`, and `docs/acceptance.md`, and add questions for testers to `docs/five-testers.md` · FR-430
- [x] T566 ~~Get the texts approved by a lawyer and a Somali speaker. **Needs the owner.** · FR-428, FR-430~~ **Dropped by the owner on 2026-12-31.** Nobody was asked.
- [ ] T567 Go through `quickstart.md` on the real server and a real phone. **Needs the owner.** · FR-406, NFR-404

---

## Order

- Phase 1 comes first. The releases follow each other, from 1 to 5. In each phase the tests come before the code.
- **Release 1** (T505 to T510, T511 to T515, T516 to T519) needs no other release and no lawyer.
- In Release 3, the private link (T532) and the orders (T533) come before the steps (T539).
- Tasks with `[P]` in one phase can be done beside each other.
- **Smallest useful part**: Release 1 alone. **Smallest part for selling**: Releases 1 to 4.
- The first **real** order needs Release 4, T566, T567, and everything under "What must be true first" in the specification.
