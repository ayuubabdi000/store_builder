---
description: "Tasks for automatic hosting"
---

# Tasks: Automatic Hosting

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/)

**State**: building since 2026-12-29, under [decisions.md](decisions.md).

**Tests**: written first. **Nothing here may buy anything or reach Hostinger**, except T870 and T871 together with the owner.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `PAGES` = `apps/workspace/src/app`, `DM` = `data-model.md`. *After* = depends on. *Then* = what must be true.

## Phase 1: Setup

- [x] T822 Write the migration `apps/api/migrations/0039_hosting.py` with all collections, rules, and indexes of DM, among them `servers.provider_id`, `servers.subscription_id`, `servers.address`, `servers.memory_mb`, `servers.disk_mb`, `servers.cpus`, `servers.paid_until`, `servers.monthly`, `server_looks.memory`, `server_looks.disk`, `server_orders.kind`, `server_orders.state`, `server_money.key`, `server_money.turn`, and the server `main` with its present places · FR-902, FR-907 · *Then*: it runs twice, and the version before still works (`test_going_back.py`) · *Changed*: the server `main` with its present places is written by `PlaceData.begin` before every new place, not by the migration, because a version without places would change them unnoticed
- [x] T823 Add the settings `HOSTING_PROVIDER`, `HOSTINGER_TOKEN`, `HOSTING_SECRET`, `HOSTING_ADDRESS`, `HOSTING_VERSION` in `API/core/config.py`, with "off" as normal · NFR-901, NFR-905 · *Then*: a missing or short secret stops the program with a clear message
- [x] T824 [P] Add examples of the new collections to `TESTS/filled.py`, and the new secrets to `TESTS/security/test_secret_leaks.py` · NFR-901 · *After* T822, T823

## Phase 2: Foundation, the Book and the Limits

- [x] T825 [P] Write tests for the book: every entry twice, 1,000 random orders with a fixed seed, never below 0 except through "back", rounding down of the share, in `TESTS/unit/test_server_money.py` · FR-902, FR-904, SC-901
- [x] T826 Build the calculation in `API/hosting/money.py` with DM `server_money.what`, `server_money.amount`, `server_money.turn`, `server_money.free_after` · FR-902, FR-904 · *After* T825
- [x] T827 Build `HostingData` in `API/core/database.py` for DM `server_money.key` and `hosting_money` · FR-902, FR-911 · *After* T822, T826 · *Then*: 20 at the same moment reserve the money once
- [x] T828 [P] Write tests that only proven or confirmed plan payments in dollars reach the book, once, and never credits, in `TESTS/integration/test_money_for_servers.py` · FR-901, FR-903
- [x] T829 Write the entry in the same transaction as `PlanData.confirm` and `confirm_checkout`, in `API/core/database.py` · FR-901, FR-904 · *After* T827, T828 · *Then*: without a chosen share, no entry is made, and paying works as before
- [x] T830 [P] Write tests for the limits, each missing one, and the switch, in `TESTS/integration/test_hosting_limits.py` · FR-928, FR-930
- [x] T831 Build limits and switch (DM `hosting_limits.share`, `.tax`, `.highest_price`, `.highest_month`, `.allowed`, `.most_places`, `.grace_days`, `.on`) in `API/operator/servers.py` · FR-928, FR-930 · *After* T827, T830

## Phase 3: There Is Room, User Story 1 (P1)

**Goal**: stores get places on several servers. **Independent Test**: two servers, one full.

- [x] T832 [P] [US1] Write tests for places: 20 at once for one, one store never on two servers, a kept place that ends, a full and a sick server, in `TESTS/integration/test_places.py` · FR-905 to FR-907
- [x] T833 [US1] Build `API/hosting/capacity.py` (which server) and `PlaceData` in `API/core/database.py` for DM `places._id`, `places.state`, `places.kept_until`, `servers.most`, `servers.used` · FR-906, FR-907 · *After* T822, T832
- [x] T834 [US1] Use places instead of `MOST_SHOPS` in `API/deployments/routes.py`, `API/deployments/service.py`, `API/accounts/closing.py`, `API/accounts/plans.py`, `API/trust/contact.py`, `API/operator/routes.py`, `API/operator/command.py` · FR-907, NFR-905 · *After* T833 · *Then*: all present tests of publishing are green, unchanged · *Done differently*: the place is taken in `LeavingData.lift` and as part `Room` of publishing, so most of these files stay as they are. One test filled the server through a replaced function, and now fills it with stores.
- [x] T835 [P] [US1] Write tests for the secure door: wrong secret, no secret, false server, an old and a new secret, `check` refused, "look", in `TESTS/integration/test_other_server.py` · FR-918, NFR-902, NFR-903
- [x] T836 [US1] Build the door and "look" in `API/sandbox/runner.py` and `API/sandbox/provider.py` · FR-905, FR-918, FR-933, NFR-903 · *After* T835
- [x] T837 [US1] Open each store on the server of its place in `API/deployments/gateway.py` · FR-917, FR-918 · *After* T833, T836 · *Then*: a new version is tested on the same server as the old one
- [x] T838 [US1] Look at every server and save DM `server_looks`, `servers.seen_at`, `servers.trouble` in `API/hosting/watching.py`, started in `API/jobs/worker.py` · FR-905, FR-906 · *After* T836
- [x] T839 [US1] Add a server by hand: script in `API/hosting/script.py`, call in `API/operator/servers.py`, test page before `servers.state` becomes `ready`, and `HOSTING_SECRET` for the program `shops` in `infra/server/compose.yaml` · FR-914, FR-916, FR-926 · *After* T831, T836, T838

**After this phase, a second server is useful without any purchase (MVP).**

## Phase 4: You See and Decide, User Story 4 (P1)

- [x] T840 [P] [US4] Write tests for the page's numbers, and for others who ask, in `TESTS/integration/test_servers_page.py` and `TESTS/security/test_operator_privacy.py` · FR-924, FR-925
- [x] T841 [US4] Build `GET /operator/servers`, drain, use, and entries by hand in `API/operator/servers.py`, and take the marks "T841 is not built yet" off the tests of T840 · FR-924 to FR-926 · *After* T831, T833, T840
- [x] T842 [US4] Build the page in `PAGES/operator/servers/` · FR-924, FR-928 · *After* T841

## Phase 5: A Server Is Bought, User Story 2 (P1)

- [x] T843 [P] [US2] Write tests for the adapter against answers written as in the official description: each answer in `contracts/hostinger.md`, 429, and that no other call exists, in `TESTS/unit/test_hostinger.py` · FR-912, NFR-901, NFR-904
- [x] T844 [US2] Build `API/hosting/base.py`, `API/hosting/hostinger.py`, and `API/hosting/pretend.py` with mistakes on demand · FR-912, NFR-904 · *After* T823, T843 · *Then*: tests cannot reach the real address
- [x] T845 [P] [US2] Write tests for the six conditions, each broken alone, and for a yes with and without money, in `TESTS/integration/test_before_buying.py` · FR-913, FR-929
- [x] T872 [US2] Save the provider's offers every hour in DM `hosting_offers`, in `API/hosting/offers.py` and the worker · FR-908, FR-910 · *After* T844 · *Then*: no page needs the token, and old prices are not used
- [x] T846 [US2] Build `API/hosting/approval.py`, `OrderData.begin` and `.approve` in `API/core/database.py`, and the cost of 3 months with taxes · FR-910, FR-913, FR-929 · *After* T831, T845, T872
- [x] T847 [P] [US2] Write tests for a purchase from beginning to end, and ten owners at once, in `TESTS/integration/test_server_orders.py` · FR-911, FR-914, FR-916
- [x] T848 [US2] Build the steps of an order in `API/hosting/orders.py` (`Buyer.look_for_need`, `.go_on`, `keep_buying`) with DM `server_orders.state`, `.item_id`, `.data_center_id`, `.price`, `.needed`, `.hostname`, `.known`, `.subscription_id`, `.provider_id`, `.total`, `.tries`, `.approved_by`, in the worker · FR-911, FR-912, FR-914 · *After* T839, T846, T847
- [x] T849 [P] [US2] Write tests for what owners are offered: room, 3 to 6 months, nothing possible, and the check after paying, in `TESTS/integration/test_room_for_owners.py` · FR-908, FR-909
- [x] T850 [US2] Offer only what is possible, and keep DM `waiting_owners`, in `API/accounts/plans.py`, `API/payments/routes.py`, and `API/hosting/room.py`, with the message `room` in `API/mail/texts.py` and `tell_who_waits` in the worker. · FR-908, FR-909 · *After* T833, T846, T849
- [x] T851 [US2] Show room, months, and the waiting list in `PAGES/account/plan/` and `PAGES/workspaces/[id]/deploy/` · FR-908 · *After* T850

## Phase 6: Something Breaks, User Story 3 (P1)

- [x] T852 [P] [US3] Write tests for a lost answer, 202, a refusal, a higher price, a stop after **each** step, and a setup that fails, in `TESTS/integration/test_server_orders.py` · FR-912, FR-915, SC-901
- [x] T853 [US3] Look instead of repeating, set up a server that was only paid, free the money after a refusal, and ask the owner, in `API/hosting/orders.py` · FR-912, FR-915 · *After* T848, T852 · *Then*: in no test are there two servers for one order
- [x] T854 [US3] Build "approve", "nothing was bought", and "this is the server" in `API/operator/servers.py` and `PAGES/operator/servers/` · FR-929, FR-925 · *After* T842, T853
- [x] T855 [US3] Say honestly on `PAGES/workspaces/[id]/deploy/` that a store waits for a server, with the answers `no_room` and `waiting_for_server` when publishing, and put it online by itself as soon as there is a place. Whoever has a plan and finds no place when publishing goes on the list as `paid`, too · FR-917, SC-903 · *After* T850

## Phase 7: Hosting Ends and Comes Back, User Story 5 (P2)

- [x] T856 [P] [US5] Write tests for exactly 14 days, another number of days, notes before and during, unpaid days, a free place, nothing deleted, and coming back to another server, in `TESTS/integration/test_hosting_ends.py` · FR-919, FR-920, FR-931
- [x] T857 [US5] Use `hosting_limits.grace_days`, add the message `plan_offline` 7 days and 1 day before a store goes offline, and let stores that find no room come back by themselves, in `API/accounts/plans.py`, `API/core/database.py`, and `API/mail/texts.py`, with room for the new notes in `users.plan.warned` (new migration, because its rule in `0034` allows only 14, 7, 1, 0), and the field for the days on `PAGES/operator/servers/`. Take the marks `t857` off · FR-919, FR-920, BD-EXP-001 · *After* T834, T856 · *Changed*: the notes after the end are in a field of their own, `users.plan.late`, so that the version before never meets a number that it does not know
- [x] T858 [P] [US5] Write tests for renewing: with money, without, a lost answer, automatic renewal off, **and a stuck purchase beside it**, in `TESTS/integration/test_server_renewal.py` · FR-921, FR-932
- [x] T859 [US5] Renew with reserved money, and warn 7 days before, in `API/hosting/orders.py` and `API/hosting/watching.py` · FR-921, FR-932 · *After* T853, T858 · *Changed*: in a file of its own, `API/hosting/renewing.py`. The operator is warned 10 days before the end, so that 3 days are left before the renewal
- [x] T860 [US5] Take a refund out of the book in `API/operator/servers.py`, and show unpaid days (`unpaid`: `email`, `days`; the count stops when the stores go offline). Take the marks `t860` off · FR-927, FR-931 · *After* T841

## Phase 8: A Server Is Lost, User Story 6 (P2)

- [x] T861 [P] [US6] Write tests for a server that stops, too little room, one that comes back, and a broken connection, in `TESTS/integration/test_lost_server.py` · FR-922, FR-923
- [x] T862 [US6] Move stores after 15 minutes, and never show two, in `API/hosting/watching.py` and `API/deployments/gateway.py` · FR-922, FR-923, SC-904 · *After* T838, T861 · *Changed*: `gateway.py` already leaves a server as soon as the place has changed, so only the place is moved, in `PlaceData.leave_lost`
- [x] T863 [US6] Add lost servers and unclear orders to the alarms in `API/health/status.py` · FR-922, FR-924 · *After* T862

## Phase 9: Final Checks

- [x] T864 Pass the settings on in `infra/server/compose.yaml`, the token **only** to the worker, and make `infra/copy/compose.yaml` again · NFR-901
- [x] T865 Remove each guard once, and see that a test fails · SC-901 · *Found*: four safeguards of renewals had no test that noticed. They have one now.
- [x] T866 Run all server tests, types, and style · NFR-905 · *Done*: every server test passed on 2026-12-29, 13 of them only when they were repeated: 5 needed a correction of the test, and 8 had met an overloaded test database
- [x] T867 Bring `docs/personal-data.md` and the privacy draft up to date · NFR-902
- [x] T868 Write the steps for the token, limits, first server by hand, first purchase, and switching off, in `infra/server/README.md`, with the names of all settings
- [x] T869 Write `specs/010-automatic-hosting/TRACKER.md`, and say plainly what is not proven
- [ ] T870 **Needs the owner**: finished programs on GitHub, and one server added by hand · R7, R8
- [ ] T871 **Needs the owner**: the share, taxes, and limits, the token in Dokploy, and one real purchase and renewal together. Until then, `may_buy` in `API/hosting/orders.py` allows only the pretended provider · SC-902, SC-905, R6

## Order

```text
Setup ─▶ Foundation ─▶ US1 ─▶ US4 ─▶ US2 ─▶ US3 ─▶ Final checks
                          └──────▶ US5 (ends)   ─┘
                          └──────▶ US6 (lost)   ─┘
```

**Side by side**: all test tasks marked [P]. In US1: T832 and T835. In US2: T843, T845, T847, T849.

## Your Phases

| Yours | Here |
|-------|------|
| 1 Billing and verification | Phase 2 (the rest exists since 007) |
| 2 Capacity Manager | Phase 3 |
| 3 Hostinger adapter | T843, T844 |
| 4 Automated provisioning | Phases 5 and 6 |
| 5 Runner integration | T835 to T837, before 3 and 4, because it is useful alone |
| 6 Renewal and suspension | Phase 7 |
| 7 Recovery and monitoring | Phase 8 |

**51 tasks**, of which 2 need the owner. MVP: Phases 1 to 3.
