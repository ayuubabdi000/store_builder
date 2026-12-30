---
description: "Tasks for better sourcing"
---

# Tasks: Better Sourcing

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/api.md](contracts/api.md)

**State**: approved by the owner on 2026-12-29. Building.

**Tests**: written first. **No task asks a paid service**, except T874 after the owner's yes.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `PAGES` = `apps/workspace/src/app/workspaces/[id]`, `DM` = `data-model.md`. *After* = depends on. *Then* = what must be true.

## Phase 1: Setup

- [x] T873 Write the migration `apps/api/migrations/0042_sourcing.py` with all fields, collections, and indexes of DM, add the three store collections to `STORE_COLLECTIONS` in `API/core/database.py`, and add examples to `TESTS/security/test_store_isolation.py` and `TESTS/filled.py` · FR-1021, FR-1024 · *Then*: it runs twice, the version before still works, and the store's data is downloaded and deleted
- [x] T874 **Needs the owner's yes**: ask API.SH 6 times (one search and one product on each marketplace, one removed product on each), and compare with research R1 and R6, without saving names of suppliers · *Then*: each promised field is confirmed, or becomes "not known". Can wait until before T897.

## Phase 2: First, the gap (useful alone)

- [x] T875 [P] Write tests that helpers, other owners, shoppers, logs, and prompts never see a supplier or a cost, in `TESTS/security/test_who_sees_costs.py` · FR-1021, SC-1006
- [x] T876 Give helpers only `photo_url` and `photo_rights_confirmed` in `API/commerce/products.py`, and look at every other address in `API/workspaces/allowed.py`, also the table · FR-1021 · *After* T875 · *Then*: helpers can still do their work with pictures

**Checkpoint**: can go to GitHub by itself.

## Phase 3: Better suppliers first, User Story 1 (P1)

**Goal**: good suppliers come first, and the owner reads who they are. **Independent test**: a strong and a weak supplier at the same price.

- [x] T877 [P] [US1] Write tests for reading facts, among them missing and senseless ones, the filters, and 400 against 404, in `TESTS/unit/test_marketplace.py` · FR-1001, FR-1004
- [x] T878 [US1] Read the facts of DM `product_sources.facts` (`facts.verified`, `facts.ready_to_ship`, `facts.years`, `facts.score`, `facts.count`, `facts.response`, `facts.on_time`, `facts.delivery`, `facts.at`) in `API/marketplace/base.py`, `apish.py`, and `fake.py`, and tell a removed product apart from nothing found · FR-1001 · *After* T877
- [x] T879 [P] [US1] Write tests for the order: the same every time, few against many reviews, unknown in the middle, paid places, in `TESTS/unit/test_ranking.py` · FR-1002, FR-1003
- [x] T880 [US1] Build `API/sourcing/ranking.py` with the points of research R3 and the sentence for the owner · FR-1002, FR-1003, FR-1005 · *After* T878, T879
- [x] T881 [US1] Use the order in `API/marketplace/finding.py`, `API/marketplace/routes.py`, and `API/agents/product.py`, and save DM `product_sources.facts` and `product_sources.reason` · FR-1002, FR-1005 · *After* T873, T880 · *Then*: a test shows that no fact about a supplier is in any prompt
- [x] T882 [US1] Add `only_verified` and `only_ready` with `not_searched` to the search in `API/marketplace/routes.py` and `jobs.py` · FR-1004 · *After* T881
- [x] T883 [US1] Show facts, reason, both choices, "not known", and "The marketplace says this, and we have not checked it" in `PAGES/products/search/` and `PAGES/products/ProductCard.tsx` · FR-1001, FR-1004 to FR-1006 · *After* T882
- [x] T884 [US1] Keep answers for 24 hours (DM `search_answers`), and count paid calls (DM `search_use`), with tests in `TESTS/integration/test_kept_searches.py` · FR-1019, FR-1020 · *After* T873, T878 · *Then*: two owners with the same words cause one call, and neither can notice the other
- [x] T885 [US1] **Needs the owner's yes**, because it needs real answers: up to 40 calls. Prepare 20 recorded searches, with the old and the new order side by side and unnamed, in `docs/scores/`, for a person to choose from · SC-1001 · *After* T880 · **Prepared on 2026-12-30** with 40 calls. SC-1001 stays open until a person has chosen.

**Checkpoint**: can go to GitHub by itself.

## Phase 4: The real cost, User Story 2 (P1)

**Goal**: the owner sees what they earn on one piece, and never loses money unnoticed. **Independent test**: a sum worked out by hand, to the cent.

- [x] T886 [P] [US2] Write tests for 20 sums worked out by hand, unknown parts, versions, tax, and the suggested price, in `TESTS/unit/test_real_cost.py` · FR-1007 to FR-1009, FR-1011, FR-1012, FR-1025, FR-1026, SC-1002
- [x] T887 [P] [US2] Write tests for the rates: wrong, old, missing, a strange jump, and no answer, in `TESTS/unit/test_exchange_rates.py` · FR-1013
- [x] T888 [US2] Build `API/sourcing/costs.py` · FR-1007 to FR-1009, FR-1011, FR-1012, FR-1025, FR-1026 · *After* T886
- [x] T889 [US2] Read, check, and keep the rates (DM `exchange_rates`) once a day in `API/sourcing/rates.py` and the worker, use them in `API/marketplace/catalog.py`, and take the present table as the first one · FR-1013 · *After* T873, T887 · *Then*: without the internet, everything works as today
- [x] T890 [US2] Save weight and prices of versions (DM `product_sources.weight_grams`, `product_sources.variant_costs`) when a product is added, in `API/marketplace/apish.py`, `jobs.py`, and `API/agents/product.py` · FR-1025 · *After* T878
- [x] T891 [P] [US2] Write tests for the owner's numbers, and for the question before a loss in all places, in `TESTS/integration/test_sourcing.py` · FR-1008, FR-1010, SC-1003
- [x] T892 [US2] Build `GET` and `PUT /sourcing` and `PUT /products/{id}/costs` in `API/sourcing/routes.py`, with DM `sourcing.margin`, `sourcing.kilo_minor`, `sourcing.kilo_currency`, `sourcing.customs`, `product_costs.own_minor`, `.own_currency`, `.shipping_minor`, `.shipping_currency`, `.customs`, `.other_minor`, `.weight_grams` · FR-1008, FR-1009, FR-1025 · *After* T888, T891
- [x] T893 [US2] Build the question in `API/sourcing/losses.py`, and use it in `API/commerce/products.py`, `discount_routes.py`, and `table_routes.py` · FR-1010 · *After* T892 · *Then*: whoever agrees has read exactly this loss
- [x] T894 [US2] Take the suggested price from the real cost in `API/marketplace/routes.py` and `API/agents/product.py` · FR-1009 · *After* T889, T892 · *Then*: without the owner's numbers, prices are as today
- [x] T895 [US2] Show cost, what is earned, the first order, and the question before a loss in `PAGES/products/` (`ProductCard.tsx`, `CostForm.tsx`, `SourcingForm.tsx`, `LowerPrice.tsx`) and `PAGES/discounts/`, with the day of the rate and the link that the source asks for · FR-1007 to FR-1011, FR-1013, FR-1026 · *After* T893, T894

**Checkpoint**: can go to GitHub by itself.

## Phase 5: Know when something changes, User Story 3 (P2)

**Goal**: the owner hears about it before it costs money. **Independent test**: one price rises, one product disappears, one message.

- [x] T896 [P] [US3] Write tests for dearer, a loss through the supplier or the money, gone once and twice, another product, no answer, credits used up, two workers, a stop in the middle, offline stores, and the monthly limit, in `TESTS/integration/test_price_looks.py` · FR-1014 to FR-1019, SC-1004, SC-1005
- [x] T897 [US3] Build the weekly look in `API/sourcing/looking.py` and the worker, with DM `product_sources.look_at`, `.looked_at`, `.now_minor`, `.gone_since` and `source_changes.what`, `.because`, `.before_minor`, `.after_minor` · FR-1014 to FR-1017 · *After* T884, T889, T892, T896 · *Then*: no selling price and no product ever changes by it
- [x] T898 [US3] Build "look now" and "seen" in `API/sourcing/routes.py`, with DM `product_sources.asked_at` and `source_changes.seen_at` · FR-1018 · *After* T897
- [x] T899 [US3] Send `supplier_changed` at most once a day (DM `source_changes.told_at`), in `API/mail/texts.py` and `API/sourcing/looking.py`, and add the texts to `docs/somali-texts.md` · FR-1015 · *After* T897
- [x] T900 [US3] Show changes, "last looked at", and "look now" in `PAGES/products/`, and a note in the frame through `GET /notes` · FR-1015, FR-1018 · *After* T898
- [x] T901 [US3] Let the operator read the use and set DM `settings.looks_a_month`, in `API/operator/searching.py` and on the page `apps/workspace/src/app/operator/earnings/` · FR-1019 · *After* T884, T897

## Phase 6: Final checks

- [x] T902 Remove each guard of plan.md once, and see that a test fails · SC-1003, SC-1006
- [x] T903 Bring `docs/personal-data.md` and the privacy draft up to date, with ExchangeRate-API and the kept answers · FR-1021
- [x] T904 Write what the operator has to know (limit, cost, switching looks off) in `infra/server/README.md` · FR-1019
- [x] T905 Run all server tests, types, style, and the website's build · FR-1022 to FR-1024
- [x] T906 Add the journey "search, cost, loss" to `tests/e2e/`, for GitHub to run · SC-1003
- [x] T907 Write `specs/011-better-sourcing/TRACKER.md`, and say plainly what is not proven · SC-1007 needs five people

## Order

```text
Setup ─▶ Gap ─▶ US1 (suppliers) ─▶ US2 (cost) ─▶ US3 (looks) ─▶ Final checks
```

US2 needs only T878 of US1. US3 needs both. **Side by side**: all test tasks marked [P].

**35 tasks**, of which 2 need the owner's yes. Smallest useful part: Phases 1 to 3.
