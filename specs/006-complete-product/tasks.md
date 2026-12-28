# Tasks: From a Working Store to a Complete Product

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md)

**This list covers Release 1.** The other releases get their tasks when it is their turn.

**Tests**: Written first, because the project's rules ask for it.

**Numbers** start at T601. `[P]` means that it can be done beside others. Every task belongs to the project owner, `ayuubabdi000`.

**Before any task**: the owner approved the specification and this list on 2026-12-28 (Principle VI of the constitution).

**After every part**: the tests of the changed parts pass here, and all tests on GitHub.

Short names: `STORE` is `storefront/src`, `API` is `apps/api/src/store_builder`, `TESTS` is `apps/api/tests/integration`, and `PAGES` is `apps/workspace/src/app`.

---

## Phase 1: Foundation

- [x] T601 Write one migration for each part, beginning with `apps/api/migrations/0023_small_photos.py`, with the collections and fields of `data-model.md`: `image_sizes` for Phase 2, `rules`, `reviews`, and `Product.held` for Phase 3, `Account.second_step`, `Session.about`, and `Session.seen_on` for Phase 4 · FR-501, FR-505, FR-507, FR-508
- [x] T602 Add `image_sizes` to the store collections and narrow functions for `rules` and `reviews` in `API/core/database.py`, the events in `API/core/events.py`, and examples in `apps/api/tests/filled.py` · FR-539, NFR-501

**Checkpoint**: old accounts, products, and pictures work as before, with the new migration.

---

## Phase 2: Fast Photos, User Story 2 (P1)

**Goal**: the first photo of a product is there within 5 seconds on a slow phone connection.

**Independent Test**: `tests/e2e/speed.spec.ts`, and a store from before this release.

- [x] T603 [P] [US2] Try the five photos at 160, 400, and 800 pixels, and record their sizes and the choice of quality in `research.md` · FR-505, NFR-504
- [x] T604 [P] [US2] Write tests for each width, a wrong one, two first visits at once, a changed picture, a draft, another store, and a closed store, in `TESTS/test_image_sizes.py` · FR-505, FR-506, NFR-501
- [x] T605 [US2] Make and keep the sizes (`Small photo.width`) in `API/images/sizes.py` · FR-505
- [x] T606 [US2] Answer `/images/<id>` of published stores in `API/deployments/gateway.py`, as in `contracts/release-1.md` · FR-505, FR-506, NFR-502
- [x] T607 [US2] Let the browser choose the size, give the first photo priority, and load all others late, in `STORE/components/Picture.tsx` and the gallery. The full size comes with enlarging. · FR-505
- [x] T608 [US2] Measure again with `tests/e2e/speed.spec.ts`, also a store from before, and record both in `docs/measurements.md` · FR-506, NFR-504

**Checkpoint**: this part can go to the server alone.

---

## Phase 3: Forbidden Businesses, User Story 1 (P1)

**Goal**: a forbidden store never comes online, and an honest owner is not stopped for long.

**Independent Test**: 20 forbidden and 20 harmless examples.

- [x] T609 [P] [US1] Write the first rules of assumption 1, with words in English and Somali, in `API/trust/rules.py`, and the 40 examples in `apps/api/tests/fakes/businesses.py`. **The owner reads the list.** · FR-501, FR-502
- [x] T610 [P] [US1] Write tests for clear and unclear words, exceptions, parts of words, accents, both languages, all 40 examples, objections, held products, publishing, changed rules, and two owners, in `TESTS/test_rules.py` · FR-501 to FR-504, NFR-501
- [x] T611 [US1] Compare words with rules (`Rule.clear`, `Rule.unclear`, `Rule.except`) in `API/trust/checking.py` · FR-502
- [x] T612 [US1] Build questions for a person (`Question.state`, `Question.found`, `Question.objection`, `Question.answer`) in `API/trust/reviews.py`, with the owner's routes · FR-502, FR-503
- [x] T613 [US1] Check briefs in `API/workspaces/briefs.py`, products in `API/commerce/products.py`, and each publication in `API/deployments/routes.py` · FR-502, FR-504
- [x] T614 [US1] Keep held products from shoppers and carts in `API/commerce/storefront_routes.py` and `API/commerce/carts.py` · FR-504
- [x] T615 [US1] Let the Business Agent name a rule in `API/agents/business.py`. It only asks for a person. · FR-502
- [x] T616 [US1] Look at all stores that are online after a changed rule, in the worker · FR-501
- [x] T617 [US1] Build the operator's routes in `API/operator/routes.py`, and the pages "Rules" and "To decide" in `PAGES/operator/` · FR-501, FR-503
- [x] T618 [US1] Build the public page `PAGES/rules/`, and show refusals, objections, and held products to the owner in `PAGES/workspaces/[id]/` · FR-501, FR-503, FR-504, FR-538

**Checkpoint**: the first real owner may come, as far as this point is concerned, once the lawyer has checked the rules.

---

## Phase 4: Second Step, User Story 3 (P2)

**Goal**: a stolen password is not enough.

**Independent Test**: right and wrong codes, a lost phone, and a new password by email.

- [x] T619 [P] [US3] Write tests for connecting, codes from the moment before and after, a code used twice, spare codes, too many tries, a ticket that is over, a new password, the operator's removal, ending devices, and a changed server secret, in `TESTS/test_second_step.py` · FR-507, FR-508
- [x] T620 [US3] Build codes and spare codes (`Account.second_step`) in `API/auth/second.py` with the setting `ACCOUNT_SECRET` in `API/core/config.py` · FR-507, NFR-506
- [x] T621 [US3] Ask for the code in `API/auth/routes.py`, and after a new password by email in `API/accounts/password.py` · FR-507
- [x] T622 [US3] Remember device and last day (`Session.about`, `Session.seen_on`), and list and end them, in `API/auth/service.py` and `API/accounts/routes.py` · FR-508
- [x] T623 [US3] Build the pages for the code in `PAGES/sign-in/`, and for the second step and the devices in `PAGES/account/`, in English and Somali · FR-507, FR-508, FR-538
- [x] T624 [US3] Let the operator remove it with a reason in `API/operator/routes.py` and `PAGES/operator/accounts/`, and write the messages in `API/mail/texts.py` · FR-507

---

## Phase 5: Final Checks of Release 1

- [x] T625 [P] Write one short browser test for each of the three parts in `tests/e2e/rules.spec.ts`, `tests/e2e/second-step.spec.ts`, and `tests/e2e/shopping.spec.ts` · NFR-503
- [x] T626 [P] Add new data to the download, to deleting, and to the privacy texts, with planted details in `apps/api/tests/security/test_secret_leaks.py` · FR-539, NFR-506
- [x] T627 Update `README.md`, `infra/server/README.md` (`ACCOUNT_SECRET`), `SCREENS.md`, `PHASES.md`, `docs/personal-data.md`, `docs/production-ready.md`, and `docs/somali-texts.md` · FR-538
- [ ] T628 Confirm the list of forbidden goods with a lawyer. **Needs the owner.** · FR-501

---

## Order

- Phase 1 comes first. Phases 2, 3, and 4 do not need each other, and are built and sent one after the other.
- **Smallest useful part**: Phases 1 and 2. **Before the first real owner**: Phase 3 and T628.
- In each phase the tests come before the code.

---

# Release 2: Selling Better

**Input**: [release-2.md](release-2.md). Approved on 2026-12-28.

## Phase 6: One Place for All Sums

**Goal**: the same sums as today, from one place. Nothing looks different yet.

- [x] T629 Write the migrations `apps/api/migrations/0026_discounts.py` and `0027_receipts.py`, with "What Is Saved" of `release-2.md`. Older records stay valid. · FR-509 to FR-515
- [x] T630 Try a store from before with new fields in the answers for products and cart, in `TESTS/test_storefront_api.py` and in a browser · NFR-502
- [x] T631 [P] Write 100 examples that were calculated by hand, with odd sums, currencies without decimals, 0 and 50 percent tax, and every kind of discount, in `apps/api/tests/unit/test_sums.py` · NFR-505
- [x] T632 Build `API/commerce/sums.py`, and let `carts.py`, `orders.py`, and `shopping/forms.py` use only that · FR-511

**Checkpoint**: all present tests of carts and orders pass without a change.

## Phase 7: Discounts and Codes, User Story 4 (P2)

**Goal**: an owner lowers a price for a while, or gives friends a code.

**Independent Test**: one lowered price and one code, ordered together, and every sum compared by hand.

- [x] T633 [P] [US4] Write tests for beginning and end, the old price, a price raised the day before, each rule of a code, the last use at the same time, "once for each phone number", a canceled order, guessing, an order that stays, and two owners, in `TESTS/test_discounts.py` · FR-509 to FR-511, NFR-501
- [x] T634 [US4] Remember price changes, and calculate lowered prices, in `API/commerce/products.py` and `API/commerce/storefront_routes.py` · FR-509
- [x] T635 [US4] Build codes and their uses in `API/commerce/codes.py`, counted together with the order in `orders.py`, and given back in `order_steps.py` · FR-510
- [x] T636 [US4] Take a code in the cart in `API/commerce/shop_api.py`, and on the page for ordering in `API/shopping/`, in English and Somali · FR-510, FR-511
- [x] T637 [US4] Show both prices, the code field, and the discount in `storefront/src/components/` and `cart/` · FR-509, FR-511
- [x] T638 [US4] Build the page "Discounts" in `PAGES/workspaces/[id]/discounts/`, and show discounts in orders and the dashboard · FR-509, FR-510

**Checkpoint**: cart, page for ordering, order, and message name the same sum.

## Phase 8: Receipts with Tax, User Story 5 (P2)

**Goal**: a paper for the shopper, and books for the owner.

**Independent Test**: one order of a private person and one of a company, compared with a calculation by hand.

- [x] T639 [P] [US5] Write tests for 100 confirmations at once, tests without a receipt, cash, a mistake in confirming, money that went back in parts, products without tax, no rate, a changed rate, a deleted store, a shopper whose details are gone, and two owners, in `TESTS/test_receipts.py` · FR-512 to FR-515, NFR-501
- [x] T640 [US5] Build receipts in `API/commerce/receipts.py`, made together with the step in `order_steps.py` · FR-512, FR-515
- [x] T641 [US5] Build the page that prints well in `API/shopping/receipt.py`, linked from the order's private page, in English and Somali · FR-513
- [x] T642 [US5] Let owners write the rate, and mark products without tax, in `PAGES/workspaces/[id]/selling/` and `products/`. No rate is suggested. · FR-514
- [x] T643 [US5] Ask a company for its name and tax number, as a free choice, on the page for ordering · FR-513
- [x] T644 [US5] Show a month of receipts, and send it as one file, in `PAGES/workspaces/[id]/receipts/` · FR-512

**Checkpoint**: every paid real order has a receipt, and no number is missing.

## Phase 9: Final Checks of Release 2

- [x] T645 Compare cart, order, message, receipt, and table of one order in a browser, in `tests/e2e/discounts.spec.ts` · FR-511, NFR-503
- [x] T646 Add the new data to the download, to deleting, and to the privacy draft. Warn before a store with receipts is deleted. · FR-539
- [x] T647 Update the documents and the list of Somali texts · FR-538
- [ ] T648 Ask an accountant how long receipts must be kept, and what must be on them. **Needs the owner.** · FR-513
