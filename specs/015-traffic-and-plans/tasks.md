---
description: "Tasks for Traffic Without a Visitor Limit, and Three Plans"
---

# Tasks: Traffic Without a Visitor Limit, and Three Plans

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/api.md](contracts/api.md)

**State**: approved by the owner on 2027-01-01. Building.

**Tests**: written first, with pretended boxes and invented stores. **No task buys anything or puts load on the real website.** Each new test file has a name that no other one has.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `APP` = `apps/workspace/src`, `DM` = `data-model.md`, `R` = `research.md`. *After* = depends on. *Then* = what must be true.

## Phase 1: Setup

- [x] T1000 Add the setting `TRAFFIC` (`off` or `on`, at first `off`) to `API/core/config.py`, `infra/server/compose.yaml`, and the copy with `infra/copy/make.py`, with tests in `TESTS/unit/test_traffic_settings.py` · FR-1412, FR-1425 · *Then*: with `off`, all tests of today pass unchanged

## Phase 2: Many visitors, and the store stays open, User Story 1 (P1)

**Goal**: the same page is made once, and not a thousand times. **Independent test**: 1,000 requests for one product, and the database is asked at most 5 times.

- [x] T1001 [P] [US1] Write tests in `TESTS/unit/test_kept_pages.py`: what belongs to the key, 10 seconds, many at the same moment, fixed amounts of memory, the oldest go first, and only complete answers with status 200 · FR-1402, R1 · *After* T1000
- [x] T1002 [P] [US1] Write tests in `TESTS/integration/test_many_visitors.py`: 1,000 requests, a changed price, text, photo, and stock, an order with an old price, a store that is closed, blocked, and deleted, and visitors who still count · FR-1402 to FR-1404, FR-1406, FR-1407, SC-1404, SC-1406 · *After* T1000
- [x] T1003 [P] [US1] Write tests in `TESTS/security/test_kept_isolation.py`: two stores with the same path, two versions, a customer's own address beside the free one, a cart and a private page that must never be kept, and a made-up header that tries to change what others see · FR-1403 · *After* T1000
- [x] T1004 [US1] Build `API/deployments/kept.py` by R1: pages for 10 seconds, files of a version as long as it is shown, photos for 60 seconds, 192 MB in total · FR-1402, FR-1403 · *After* T1001
- [x] T1005 [US1] Ask in one question which version an address shows and whether the store is closed, in `API/core/database.py`, and remember it for 5 seconds in `API/deployments/kept.py` · FR-1406, R2 · *After* T1002 · *Then*: if the database does not answer, nothing old is used
- [x] T1006 [US1] Use both in `API/deployments/gateway.py`, count kept pages for the owner, and stop passing on `accept-language` to published stores in `API/previews/pages.py` · FR-1401, FR-1403 to FR-1407 · *After* T1003, T1004, T1005 · *Then*: `/-/` and `/shop-api/` are never kept

**Checkpoint**: can go online alone, with today's limit for each store still there.

## Phase 3: Nobody harms the others, and a short line, User Stories 2 and 3 (P1, P2)

**Goal**: one rush does not stop the neighbors, and people who order never wait. **Independent test**: fill one store, and order in it and in another one.

- [x] T1007 [P] [US2] Write tests in `TESTS/unit/test_line.py`: 8 pages at once for each copy, 40 that wait, a mark that is real, false, old, or of another store, and a pretended cart · FR-1408, FR-1411, FR-1413, FR-1414, R6, R9
- [x] T1008 [P] [US3] Write tests in `TESTS/integration/test_busy_store.py`: a full store beside a quiet one, a visitor who waits and gets in, one with a cart, one who was let in, a search engine, and 50 orders in the middle of it · FR-1408, FR-1413, FR-1414, SC-1403 · *After* T1006
- [x] T1009 [US2] Build `API/deployments/line.py`: how much at once, who waits inside, and the signed mark for 15 minutes without anything about the person · FR-1408, FR-1413, FR-1414 · *After* T1007
- [x] T1010 [US3] Write the page of the line in both languages in `API/previews/pages.py` and `API/shopping/words.py`, readable on a phone and without the store's own code · FR-1413, FR-1426 · *After* T1009 · *Then*: it asks again after 5 seconds with some chance added
- [x] T1011 [US2] Use the line in `API/deployments/gateway.py`, and take away today's limit for each store only when `TRAFFIC` is `on`. The limit for a single visitor stays · FR-1401, FR-1411, FR-1412 · *After* T1008, T1009, T1010
- [x] T1012 [US2] Write DM `store_loads.pages`, `store_loads.kept`, `store_loads.made_ms`, `store_loads.waited`, with `store_loads.at`, every 30 seconds from `API/deployments/gateway.py` through `API/core/database.py`, only as sums · FR-1422 · *After* T1011, T1016

**Checkpoint**: can go online alone. Visitors are unlimited from here on, as soon as the owner switches `TRAFFIC` on.

## Phase 4: Know what it can take, User Story 6 (P1)

**Goal**: promise only what was measured. **Independent test**: the test refuses the real website, and gives numbers for the copy.

- [x] T1013 [P] [US6] Write tests in `TESTS/unit/test_load_guard.py`: the real website, any other address, and a copy that does not say that it is one are all refused · FR-1423, R12
- [x] T1014 [US6] Build `tests/load/run.py`: people who look and order, slowly more of them, until pages need more than 3 seconds, and what the neighbors feel · FR-1423, SC-1401, SC-1402, SC-1403 · *After* T1011, T1013
- [x] T1015 [US6] Run it on this computer, before and after, with `TRAFFIC` off and on, and write the numbers with the day and the kind of computer into `docs/measurements.md` · SC-1401, SC-1402 · *After* T1014 · *Then*: it is said plainly that it is not the real server

**Checkpoint**: here we look at the numbers together, before copies and plans are built.

## Phase 5: Copies, and moving without a break, User Story 2 (P1)

**Goal**: a store can get more power or another server, and nobody notices. **Independent test**: open a store every second while it changes.

- [x] T1016 Write the migration `apps/api/migrations/0046_traffic.py`, which only adds: DM `plans.reserved`, `places.size`, `places.moving`, `servers.used` as a sum, `servers.only_for`, `stores.reserved_at`, `traffic_settings.copies`, `traffic_settings.changed_at`, `store_loads.store_id`, `store_loads.minute`, and `server_requests`, and check it with `TESTS/narrower.py` · *After* T1000 · *Then*: the version before still works with this data
- [x] T1017 [P] [US2] Write tests in `TESTS/integration/test_copies.py`: two copies, one that stops, the copy with the least work, more and fewer copies, another server, and not one failed page while it changes · FR-1409, FR-1418, R5, R7 · *After* T1016
- [x] T1018 [P] [US2] Write tests in `TESTS/integration/test_place_sizes.py`: sizes, the last place, 20 at the same moment, a place that moves, one that gives up after 10 minutes, and a lost server with reserved stores first · FR-1409, FR-1416, SC-1405 · *After* T1016
- [x] T1019 [US2] Count sizes instead of places in `API/core/database.py` and `API/hosting/capacity.py`, with DM `places.size`, `places.moving`, `servers.used`, `servers.only_for` · FR-1416 · *After* T1018 · *Then*: a store without a size counts as one, as today
- [x] T1020 [US2] Take running stores out of `API/deployments/gateway.py` into `API/deployments/copies.py`, with several copies, and start new ones beside the old ones · FR-1408, FR-1409, FR-1418 · *After* T1017, T1019 · *Then*: the old ones stop only when the new ones are ready
- [x] T1021 [US2] Build `API/hosting/moving.py` by R8, started by the worker in `API/jobs/worker.py`, with one message to the operator at 70 percent and one if there is no space · FR-1409, FR-1410 · *After* T1012, T1020 · *Then*: a reserved store never moves for others

**Checkpoint**: can go online alone.

## Phase 6: Buy power with the plan, User Story 4 (P1)

**Goal**: whoever wants to be fast also in a rush can buy it. **Independent test**: pay for a plan with one reserved store, and see its copies.

- [x] T1022 [P] [US4] Write tests in `TESTS/integration/test_reserved_power.py`: no number of copies yet, no space, space that is gone after paying, choosing a store, once a day, a helper who tries, a smaller plan, and the end of a plan · FR-1415 to FR-1418, SC-1405 · *After* T1020
- [x] T1023 [US4] Add DM `plans.reserved` to `API/operator/plans.py` and `API/accounts/plans.py`, and DM `traffic_settings.copies` to `API/operator/servers.py` · FR-1415 · *After* T1022 · *Then*: without a number of copies, no plan with reserved power can be bought
- [x] T1024 [US4] Build `PUT …/power` in `API/accounts/plans.py` with DM `stores.reserved_at`, and keep places for payers who wait, in `API/hosting/room.py` · FR-1416 to FR-1418 · *After* T1023
- [x] T1025 [US4] Say on the cards what each plan gives, in `APP/lib/facts.ts`, `APP/app/prices/page.tsx`, and `APP/app/account/plan/`, with "Unlimited visitors. Speed depends on your plan." and "not available yet" · FR-1401, FR-1416, FR-1419, FR-1426 · *After* T1023
- [x] T1026 [US4] Let the owner choose the store with reserved power in `APP/app/account/plan/`, and tell owners of busy shared stores at most once a week in `API/mail/owners.py` · FR-1417 · *After* T1024
- [x] T1027 [US4] Show on `APP/app/operator/servers` how full each server is, sizes, the five busiest stores, and the last line, and let the operator set the copies · FR-1415, FR-1422 · *After* T1012, T1023

**Checkpoint**: can go online alone. Selling begins when the operator has set the copies and a price.

## Phase 7: A server for one store alone, User Story 5 (P3), first half

**Goal**: a big customer can ask, pay, and get a server. **Independent test**: ask, offer, pay with a test payment, and give a pretended server.

- [x] T1028 [P] [US5] Write tests in `TESTS/integration/test_own_server.py`: asking twice, a price, giving without a payment, a server that is not empty, another store that wants in, a lost one, and its end · FR-1420, FR-1421 · *After* T1020
- [x] T1029 [US5] Build `API/hosting/requests.py` by contracts/api.md with DM `server_requests.store_id`, `server_requests.state`, `server_requests.price_minor`, `server_requests.currency`, `server_requests.months`, `server_requests.server_id`, `server_requests.payment_id` · FR-1420 · *After* T1028 · *Then*: only a proven payment leads to a server
- [x] T1030 [US5] Build the pages for asking in `APP/app/account/plan/` and for answering in `APP/app/operator/servers`, which say that orders run on the shared system and that there is no login to the server · FR-1420, FR-1426 · *After* T1029

**Checkpoint**: the direct way for visitors gets a plan of its own when the first customer asks (R11).

## Phase 8: Final checks

- [x] T1031 [P] Write into `infra/server/README.md`: switching `TRAFFIC` on, the traffic test on a server, giving a server to one store, and what to do before going back to the version before · *After* T1030
- [x] T1032 [P] Add the sums for each store and the mark of the line to `docs/personal-data.md` and the draft of the privacy page, and the new texts to `docs/somali-texts.md` · FR-1426 · FR-1424 is done when Cloudflare is added, and is written down there · *After* T1030
- [x] T1033 [P] Write `tests/e2e/traffic.spec.ts` for a phone: prices, choosing the store, and the line, which also checks accessibility · *After* T1030 · *Then*: GitHub runs it
- [x] T1034 Take away each protection once, in a copy, and see that a test fails: the key of kept pages, the 5 seconds, orders that are never kept, the mark, the sum of sizes, and "only for one store" · *After* T1030
- [x] T1035 Run all server tests, page tests, types, and style in the background, once with `TRAFFIC` off and once on for the tests of shops, and look at the new pages · FR-1425 · *After* T1031 to T1034
- [ ] T1036 **Needs the owner**: a server like the real one for one day, or the test copy on the real one at a quiet time. Run the traffic test from another computer, and choose the copies and the prices with its numbers · SC-1401, SC-1402, Story 6 · *After* T1035
- [x] T1037 Complete `TRACKER.md`, and say plainly what is not proven · SC-1407 needs five people · *After* T1035

## Order

```text
T1000 ─▶ Phase 2 kept pages ─▶ Phase 3 line ─▶ Phase 4 numbers ─▶ Phase 5 copies ─┬─▶ Phase 6 plans ──────┬─▶ Final checks
T1016 (the migration) can be done any time before T1012                          └─▶ Phase 7 own server ─┘
```

**Side by side**: test tasks marked [P], and the guides. The migration T1016 comes before T1012, although it is listed in Phase 5.

**38 tasks**: setup 1, US1 6, US2 and US3 6, US6 3, copies 6, US4 6, US5 3, final checks 7. One needs the owner. Smallest useful part: Phases 1 to 3.
