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

**Checkpoint**: the first real owner may come, as far as this point is concerned.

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
- [x] T628 ~~Confirm the list of forbidden goods with a lawyer. **Needs the owner.** · FR-501~~ **Dropped by the owner on 2026-12-31.** Nobody was asked.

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

---

# Release 3: Easier Work

**Input**: [release-3.md](release-3.md). Approved on 2026-12-28.

**Built on 2026-12-28, and not tested yet**, because the owner asked to build only. A cross means here: the code and its tests are written, and the types fit.
Before anything of it goes to a server, all tests run once, and T650, T664, and T670 are done.

## Phase 10: Setup

- [x] T649 Write one migration for each part, beginning with `apps/api/migrations/0028_table.py`, with "What Is Saved" of `release-3.md`. Older records stay valid. · FR-516 to FR-524
- [ ] T650 Find out which visits of a store reach the server, in a browser and with a store from before, and write it into `release-3.md` · FR-518, NFR-502

## Phase 11: Products from a Table, User Story 6 (P2)

**Goal**: 60 products in under 10 minutes.

**Independent Test**: a table with 60 products, of which 5 have mistakes.

- [x] T651 [P] [US6] Write tests for commas, semicolons, tabs, letters of old programs, formulas, versions, each mistake with its row, the same table again, 100 products, forbidden goods, changes in the meantime, and two owners, in `TESTS/test_table.py` · FR-516, FR-517, NFR-501
- [x] T652 [US6] Read tables in `API/commerce/table.py`, without saving anything · FR-516, FR-517
- [x] T653 [US6] Save the right rows in `API/commerce/table_routes.py`, with remembered prices, stock, and the rules · FR-517
- [x] T654 [US6] Build the page `PAGES/workspaces/[id]/products/table/`, with the example, the mistakes, and old and new beside each other · FR-516, FR-517

## Phase 12: How Many People Looked, User Story 7 (P2)

**Goal**: an owner sees whether too few people come, or too few buy.

**Independent Test**: 10 counted visits in different ways.

- [x] T655 [P] [US7] Write tests for 10 counted visits, two pages on one day, the next day, two stores, programs, pages loaded in advance, a restart, a busy moment, and a search for addresses in everything that is saved, in `TESTS/test_visitors.py` · FR-518, FR-519, NFR-501
- [x] T656 [US7] Count in memory in `API/deployments/visitors.py`, and save only sums · FR-518, FR-519
- [x] T657 [US7] Show the numbers in the Dashboard, `PAGES/workspaces/[id]/overview/`, and as a table for screen readers · FR-518, NFR-503
- [x] T658 [US7] Say on the store's own privacy page what is counted, in English and Somali · FR-519, FR-538

## Phase 13: Helpers, User Story 9 (P3)

**Goal**: a sister answers orders without the password.

**Independent Test**: every page and action with each kind of helper.

- [x] T659 [US9] Give every address of a workspace the word for who may use it, in all route files, and check it in `API/workspaces/access.py`. Without a word it is only for the owner. · FR-522, FR-523
- [x] T660 [P] [US9] Write the test that goes through all addresses with every kind of helper, and tests for inviting, a link used twice, 5 helpers, a removed helper in the middle of work, an owner who leaves, and a helper with an own store, in `TESTS/test_helpers.py` · FR-522, FR-523, NFR-501
- [x] T661 [US9] Build invitations and helpers in `API/workspaces/helpers.py` · FR-522
- [x] T662 [US9] Name who did it in orders, prices, stock, and discounts · FR-524
- [x] T663 [US9] Build the page "Helpers", show helpers only their own menu, and finish an invitation in `PAGES/link/` · FR-522, FR-523, FR-538

## Phase 14: An Own Web Address, User Story 8 (P3)

**Goal**: the store is at `honeywick.com`, and every old link works.

**Independent Test**: a real address, and old links to the old one.

- [ ] T664 [US8] Try on this computer whether the web server passes on addresses that it does not know, with the version of the real server, and write down the result and the way back · FR-520
- [x] T665 [P] [US8] Write tests for the proof, a foreign address, two owners, `www.`, old links, a cart and an order at both addresses, an address that leads elsewhere, and certificates, in `TESTS/test_domains.py` · FR-520, FR-521, NFR-501
- [x] T666 [US8] Build proof and looking again in `API/deployments/domains.py`, and find a store by its own address in `gateway.py`, `shop_api.py`, `pages.py`, and the program for certificates · FR-520, FR-521
- [x] T667 [US8] Build the page for the address in `PAGES/workspaces/[id]/deploy/`, with plain steps · FR-520
- [x] T668 [US8] Change `infra/server/compose.yaml` and `infra/server/README.md`, switched off · FR-520
- [ ] T669 [US8] Try it once on the real server, with a backup made before. **Needs the owner**, and an address that you own. · FR-520, FR-521

## Phase 15: Final Checks of Release 3

- [ ] T670 [P] Write one short browser test for each part in `tests/e2e/table.spec.ts`, `visitors.spec.ts`, and `helpers.spec.ts` · NFR-503
- [x] T671 Add the new data to the download, to deleting, and to the privacy draft · FR-539
- [x] T672 Update the documents and the list of Somali texts · FR-538

---

# Release 4: Trust

**Input**: [release-4.md](release-4.md). Approved on 2026-12-28.

**Built on 2026-12-28, and not tested yet**, because the owner stopped the tests. A cross means here: the code and its tests are written, and the types fit.

## Phase 16: A Photo When Something Is Damaged, User Story 10 (P2)

**Goal**: a shopper shows the broken candle instead of describing it.

**Independent Test**: photos added to a request, seen by the owner, and gone with the other details.

- [x] T673 [US10] Write the migration `apps/api/migrations/0032_photos.py` with "What Is Saved" of `release-4.md` · FR-525
- [x] T674 [P] [US10] Write tests for three photos, a fourth one, a photo with a place in it, a file that is no photo, a bomb, a big one, a stop in the middle, deleting with the details, helpers, and two owners, in `TESTS/test_photos.py` · FR-525, NFR-501, NFR-506
- [x] T675 [US10] Read forms with files without a new package in `API/shopping/uploads.py` · FR-525
- [x] T676 [US10] Take photos with a request in `API/commerce/requests.py` and `API/shopping/`, in English and Somali, and delete them in `API/commerce/retention.py` · FR-525, FR-538
- [x] T677 [US10] Show them beside the request in `PAGES/workspaces/[id]/orders/[number]/` · FR-525

## Phase 17: Not Typing the Address Again, User Story 11 (P3)

**Goal**: the second order takes under a minute.

**Independent Test**: two orders on one phone, with and without the choice, and then forgetting.

- [x] T678 [P] [US11] Write tests for the box that is not ticked, another store, another device, a changed cookie, the store's own pages, forgetting, and a search in everything that is saved, in `TESTS/test_details.py` · FR-526, NFR-506
- [x] T679 [US11] Remember and forget details in `API/shopping/device.py`, on the page for ordering and under "My orders", in English and Somali · FR-526, FR-538

## Phase 18: Public Reviews, User Story 12 (P3)

**Goal**: a new shopper reads what others thought.

**Independent Test**: good, bad, and insulting reviews, each followed to its end.

- [x] T680 [US12] Write the migration `apps/api/migrations/0033_reviews.py` · FR-527
- [x] T681 [P] [US12] Write tests for an order that is not delivered, a test order, twice for one product, the same number, phone numbers in a text, taking back, answers, reports, both decisions, a deleted product, what others see, and two owners, in `TESTS/test_product_reviews.py` · FR-527 to FR-529, NFR-501
- [x] T682 [US12] Build reviews in `API/commerce/product_reviews.py` · FR-527, FR-528
- [x] T683 [US12] Write and take back a review on the page of an order, and show all of a product at `/-/reviews`, in English and Somali, in `API/shopping/reviews.py` · FR-527, FR-529, FR-538
- [x] T684 [US12] Show stars and reviews on the page of a product, in a protected part of the storefront, `storefront/src/lib/Reviews.tsx` · FR-528, NFR-503
- [x] T685 [US12] Build the owner's page "Reviews" in `PAGES/workspaces/[id]/reviews/`, without any way to remove one · FR-528
- [x] T686 [US12] Build reported reviews for the operator in `API/operator/routes.py` and `PAGES/operator/` · FR-529

## Phase 19: Final Checks of Release 4

- [ ] T687 [P] Write one short browser test for each part in `tests/e2e/photos.spec.ts`, `details.spec.ts`, and `reviews.spec.ts` · NFR-503
- [x] T688 Add the new data to the download, to deleting, and to the privacy pages and texts · FR-539
- [x] T689 Update the documents and the list of Somali texts · FR-538
- [x] T690 ~~Let the lawyer read the sentence about reviews in the terms. **Needs the owner.** · FR-527~~ **Dropped by the owner on 2026-12-31.** Nobody was asked.

---

# Release 5: Growing

**Input**: [release-5.md](release-5.md). Approved on 2026-12-28.

Phase 20 is **built and not tested yet**, because the owner stopped the tests. A cross means here: the code and its tests are written, and the types fit.

## Phase 20: Owners Pay for Store Builder, User Story 15 (P3)

**Goal**: you decide what it costs, and see who has paid.

**Independent Test**: one invented owner tries, pays, forgets to pay, and pays again.

- [x] T691 [US15] Write the migration `apps/api/migrations/0034_plans.py` with "What Is Saved" of `release-5.md` · FR-533
- [x] T692 [P] [US15] Write tests for no plan at all, trying, choosing, confirming, refusing, paying early, a changed price, all notes, the 14 days, going offline, coming back, own limits, a waiting payment at the end, helpers, and two owners, in `TESTS/test_plans.py` · FR-533 to FR-535, NFR-501
- [x] T693 [P] [US15] Write tests that an unpaid owner can finish an order, download, and leave, and that shoppers still open their orders, in `TESTS/test_unpaid.py` · FR-535
- [x] T694 [US15] Build plans and payments in `API/accounts/plans.py`, and use their limits in `API/usage/limits.py` · FR-533, FR-534
- [x] T695 [US15] Send the notes, take unpaid stores offline, and bring them back, in the timer of the API · FR-535
- [x] T696 [US15] Build the owner's page "Plan" in `PAGES/account/plan/` · FR-534
- [x] T697 [US15] Build plans, waiting payments, and whom to pay for the operator in `API/operator/routes.py` and `PAGES/operator/` · FR-533, FR-534
- [x] T698 [US15] Add both to the download, to deleting, and to `docs/personal-data.md` · FR-539
- [ ] T699 Write your prices and whom to pay on the operator pages. **Needs the owner.** · FR-533
- [ ] T700 Ask an accountant about terms, receipts, and tax for what you sell. **Needs the owner.** · FR-534

## Phase 21: More Stores Online, User Story 14 (P2)

**Goal**: the seventh owner can publish.

**Independent Test**: 30 stores online, each visited and ordered from.

**Stopped by the owner on 2026-12-28**, before anything was built. Waking takes 2 seconds without gVisor, and is not measured with it. Go on with T705: it needs gVisor (89 MB, the owner decides about the download) or a trial on the real server. How it was tried: after building, the sandbox packs `.next` without its `cache`, `types`, and `trace` with `tar`, and a new sandbox unpacks it and only runs `next start`.

- [ ] T701 [US14] Keep the finished files of a published store, with a check number, in `API/deployments/` · FR-532
- [ ] T702 [P] [US14] Write tests for sleeping, waking, two visitors at once, a full server, a changed file, the files of another store, deleting, and orders while a store sleeps, in `TESTS/test_sleeping.py` · FR-532, NFR-501
- [ ] T703 [US14] Start a store from its finished files in `sandbox/` and `API/sandbox/` · FR-532
- [ ] T704 [US14] Let stores sleep and wake in `API/previews/running.py`, with the page "The store opens" in English and Somali · FR-532, FR-538
- [ ] T705 [US14] Measure waking and memory with gVisor, and write both into `docs/measurements.md`. **Stop and tell the owner if it is above 5 seconds.** · SC-508
- [ ] T706 [US14] Make both numbers settings instead of `MOST_SHOPS`, and warn at 80 percent on the operator page · FR-532
- [ ] T707 [US14] Measure 30 stores, and one busy store beside quiet ones · FR-532, SC-508

## Phase 22: A Test Copy, and Going Back, User Story 13 (P2)

**Goal**: a mistake reaches the copy, not real people.

**Independent Test**: a broken version on the copy, and the real website goes on.

**Built on 2026-12-28, and not tested yet**, because the owner stopped the tests. Docker reads the three setups, and the types fit. No container was started. Open: T713, trying to go back on this computer, and T715, the steps on the server.

- [x] T708 [US13] Make the finished programs on GitHub after green checks, with a search for passwords, in `.github/workflows/ci.yml` · FR-530
- [x] T709 [US13] Refuse a migration that removes or renames something, with a check in `apps/api/tests/` · FR-531
- [x] T710 [US13] Use finished programs by number in `infra/server/finished.yaml`, and keep them all · FR-531
- [x] T711 [US13] Write the copy in `infra/copy/`, with its own names, network, passwords, and one store · FR-530
- [x] T712 [US13] Fill it with invented stores and people, with a program that refuses to run on a real website · FR-530
- [ ] T713 [US13] Try going back on this computer, with an order between both versions, and measure the time · FR-531, SC-509
- [x] T714 Write the steps for the copy, the change in Dokploy, and going back in `infra/server/README.md` · FR-530, FR-531
- [ ] T715 Set up the copy and change Dokploy. **Needs the owner.** · FR-530

## Phase 23: Final Checks of Release 5

- [ ] T716 [P] Write one short browser test for each part in `tests/e2e/plans.spec.ts` and `tests/e2e/sleeping.spec.ts` · NFR-503
- [ ] T717 Run all open tests of Releases 2 to 5, and fix what they find. Nothing goes to the real server before. · NFR-502
- [ ] T718 Update the documents, the tracker, and the list of Somali texts · FR-538
