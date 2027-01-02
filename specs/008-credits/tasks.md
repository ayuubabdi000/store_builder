# Tasks: Credits for AI Work

**Input**: Design documents from `/specs/008-credits/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**State**: setup, measuring, purses, months, prices on buttons, charging, "nothing without a plan", buying more, your prices and gifts, the day for owners from before, open prices, and the example store are built (T752 to T756, the first part of T757, and T759 to T779). Only the final checks are left. It is all switched off until you choose the day on your page "Plans".

**Tests**: written first, as in all phases before.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `PAGES` = `apps/workspace/src/app`. `[P]` = can be done beside others. Numbers go on after those of 007.

## Phase 1: Setup

- [x] T752 Write the migration `apps/api/migrations/0036_credits.py` with all collections, fields, and indexes of `data-model.md` · FR-705, FR-710
- [x] T753 Write the names of all kinds of work, and the first price list of `plan.md` and `spec.md`, in `API/credits/prices.py`, with a test that every kind in `API/jobs/registry.py` has a price or is named as free · FR-701

## Phase 2: Knowing What It Costs, User Story 5, First Part (P2)

**It comes first although it is P2, because all prices depend on it. Nobody notices anything of it.**

**Goal**: the real cost of each kind of work.

**Independent Test**: 20 pieces of work, compared with a calculation by hand.

- [x] T754 [P] [US5] Write tests for costs of texts, searches, and pictures, a changed provider price, failed and cancelled work, and 100 sums by hand, in `TESTS/unit/test_costs.py` and `TESTS/integration/test_job_costs.py` · FR-713, NFR-701
- [x] T755 [US5] Work out costs in `API/credits/costs.py`, and write one entry for each finished job where it is settled, in `CostData` of `API/core/database.py` · FR-713
- [x] T756 [US5] Build provider costs and earnings for the operator in `API/operator/credits.py` and `PAGES/operator/earnings/` · FR-713
- [ ] T757 [US5] Set the most that each kind may use in `API/jobs/services.py` and `API/agents/asking.py`. First 3 times the known average, and after real use from the measurements · FR-714. **Half done**: 47,000 tokens for texts and searches. Work on designs keeps 250,000, because one design was never measured alone, and 3 times the average of small changes could stop good ones. The rest follows after T758.
- [ ] T758 [US5] Type in what your providers really charge, and look at the page after two weeks of use. **Needs the owner.** · SC-704, SC-706

## Phase 3: Purses and the List

**Needed by all that follow.**

- [x] T759 [P] Write tests for the order of purses, ends, coming back into an ended one, the same key twice, 20 at the same moment, a stop after each step, and 1,000 mixed changes, in `TESTS/integration/test_purses.py` · FR-703 to FR-705, FR-708, FR-709
- [x] T760 Build purses, the list, and the check of all sums in `API/credits/purses.py` and `CreditData` of `API/core/database.py` · FR-703, FR-705
- [x] T761 [P] Write tests for months: one, several, early, a bigger and a smaller plan, a late payment, and a clock at the end of a month, in `TESTS/integration/test_credit_months.py` · FR-708
- [x] T762 Write months where a plan begins, in `API/credits/months.py` and `PlanData._begin`, and open them in the timer · FR-708

## Phase 4: Knowing the Price, and Paying Fairly, User Stories 1 and 3 (P1)

**Goal**: a price on each button, and no wrong charge.

**Independent Test**: work that succeeds, fails, and is cancelled, and 20 at once with credits for 7.

- [x] T763 [P] [US3] Write tests for holding, success, each kind of failure, the first 10 own ones, cancelling, a stop, and a price that changes, in `TESTS/integration/test_charging.py` · FR-702 to FR-704, FR-711
- [x] T764 [US3] Add `Hold` to `API/jobs/queue.py` and `API/core/database.py`, and settle it together with the present limits · FR-702 to FR-704
- [x] T765 [US1] Add prices, what is left, and the list in `API/credits/routes.py`, after `contracts/api.md` · FR-701, FR-705
- [x] T766 [US1] Build `apps/workspace/src/components/Prices.tsx`, and put it on every AI button: plan, brand, products, search, pictures, building, and changing · FR-701
- [x] T767 [US1] Build the page "Credits" in `PAGES/account/credits/`, and the note when less than 20 percent of a month is left · FR-701, FR-717

## Phase 5: Nothing Without a Plan, User Story 2 (P1)

**Goal**: a new account costs you nothing.

**Independent Test**: a new account, and every kind of AI work.

- [x] T768 [P] [US2] Write tests for every kind of work and publishing without, with, and after a plan, for everything that must go on, for helpers, and for the operator, in `TESTS/integration/test_without_a_plan.py` · FR-706, FR-707, SC-705
- [x] T769 [US2] Refuse AI work and publishing without a running plan in `API/usage/limits.py` and `API/jobs/queue.py`, and stop AI on the last day · FR-706
- [x] T770 [US2] Lead every AI button and "Publish" to the plans, and take the free plan out of `API/operator/plans.py` and `PAGES/operator/plans/` · FR-707

**After this phase, the feature can be shown (MVP).** It is still switched off.

## Phase 6: Buying More, User Story 4 (P2)

**Goal**: nobody has to wait for the next month.

**Independent Test**: buy by hand and with a coin, each confirmed twice.

- [x] T771 [P] [US4] Write tests for both ways, twice confirmed, without a plan, after its end, and unclear payments, in `TESTS/integration/test_buying_credits.py` · FR-709, FR-710
- [x] T772 [US4] Let the code of `API/payments/` and `PlanData` work for purchases of credits too, in their own collections, and look for messages in both · FR-710
- [x] T773 [US4] Add buying to `PAGES/account/credits/`, and these payments to `PAGES/operator/plans/` · FR-709

## Phase 7: Prices and Gifts, User Story 5, Second Part (P2)

**Goal**: you control prices, and see trouble early.

- [x] T774 [P] [US5] Write tests for higher and lower prices, the 7 days, giving and removing, the warning, and others who ask: no owner or helper ever gets a cost, and no other owner or helper gets what is left, in `TESTS/integration/test_credit_prices.py` · FR-711 to FR-713, NFR-702
- [x] T775 [US5] Build prices, giving, and the warning in `API/operator/credits.py`, `API/health/status.py`, and the pages of the operator · FR-711 to FR-713

## Phase 8: Owners From Before, User Story 6 (P2)

**Goal**: nobody is surprised.

**Independent Test**: three owners from before, one with a store online.

- [x] T776 [P] [US6] Write tests for the day before, that day, and the 14 days after, stopping it in time, each message once, and switching on for a day too near, in `TESTS/integration/test_switching_on.py` · FR-715
- [x] T777 [US6] Build the day, the plan "Before", the notes, and the messages in English and Somali, in `API/credits/start.py` and `API/mail/texts.py` · FR-715, FR-717

## Phase 9: Seeing It Before Paying, User Story 7 (P3)

**Goal**: people see what they buy.

- [x] T778 [US7] Build `GET /prices` and the page `PAGES/prices/`, open to everybody · FR-716
- [x] T779 [US7] Let one store of the operator be the example, whose ordering page says so and saves nothing, in `takes` of `API/commerce/selling.py` and `API/shopping/pages.py`, with tests. **It takes one of the 6 places.** · FR-716

## Phase 10: Final Checks

- [x] T780 Add credits to the download, to deleting, to `docs/personal-data.md`, the legal draft, and `docs/somali-texts.md`, and correct 004 and 006 where this replaces them · FR-717, FR-718
- [ ] T781 Write `tests/e2e/credits.spec.ts` for the way from a new account to used and bought credits, then run all tests, and fix what they find · NFR-704
- [x] T782 Measure how much longer work takes to begin, and write it into `docs/measurements.md` · NFR-703
- [x] T783 ~~Ask a lawyer about credits that end, money back, and owners from before. **Needs the owner.**~~ **Dropped by the owner on 2026-12-31.** Nobody was asked.
- [ ] T784 Set the real prices from the measured costs, and choose the day. **Needs the owner.** · FR-711, FR-715
- [ ] T785 Write the results into `TRACKER.md`, and say plainly what is not proven

## Order

```text
Setup -> Measuring (T754-T757) -> can already go to the real server, and measures there
      -> Purses -> US1 and US3 -> US2 -> show it
                                      -> US4 -> US5 -> US6 -> US7 -> Final checks -> the day
```

- **Phase 2 should reach real use as soon as possible.** Two weeks of real numbers are worth more than all assumptions here.
- US1, US2, and US3 only make sense together.
- **Beside each other**: tests of one phase while the one before is finished. Never two that change `API/core/database.py`.

## How Many

| Part | Tasks |
|------|-------|
| Setup, and purses | 6 |
| US1 and US3 | 5 |
| US2 | 3 |
| US4 | 3 |
| US5 | 7 |
| US6 | 2 |
| US7 | 2 |
| Final checks | 6 |
| **Together** | **34**, of which 3 need the owner |
