# Tasks: Paying for a Plan with ChainPayments

**Input**: Design documents from `/specs/007-chainpayments/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**State**: approved and built on 2026-12-28, with a pretended ChainPayments. Open: T747, T748, and T750, which need the owner.

**Tests**: asked for in the request, and written first. ChainPayments is always pretended in them.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `PAGES` = `apps/workspace/src/app`. `[P]` = can be done beside others. Numbers go on after those of 006.

## Phase 1: Setup

- [x] T719 Change `.specify/memory/constitution.md` to 1.6.0 with the sentence in `spec.md`, and add a note to FR-534 in `specs/006-complete-product/spec.md`
- [x] T720 Run `TESTS/integration/test_plans.py` and `TESTS/integration/test_unpaid.py`, and fix what they find. **Everything here stands on them.** · FR-613
- [x] T721 Write tests for every wrong mix of settings in `TESTS/unit/test_payment_settings.py`, then add the settings of `plan.md` to `API/core/config.py` and `.env.example` (names only) · FR-614, NFR-601
- [x] T722 Write the migration `apps/api/migrations/0035_checkouts.py` with all fields and indexes of `data-model.md`: Checkout, Message, and the new fields of Payment and Plan · FR-602, FR-607

## Phase 2: Foundation

**Needed by all stories.**

- [x] T723 [P] Write tests for beginning a plan once, 20 at the same moment, and a stop after each step, in `TESTS/integration/test_activation.py` · FR-607, FR-608
- [x] T724 Build `API/accounts/activation.py`, and let `API/operator/plans.py` and the timer in `API/accounts/plans.py` use it, so that payments by hand behave as before · FR-607, FR-608, FR-613
- [x] T725 [P] Write the interface and its errors in `API/payments/base.py`, the pretended service in `API/payments/pretend.py`, and the choice in `API/payments/providers.py` · FR-612
- [x] T726 [P] Write tests for each row of "Failures" and "is refused" in `contracts/chainpayments-api.md`, with a wrong key, no answer, and a key searched for in all logs, in `TESTS/unit/test_chainpayments.py` · FR-612, NFR-601, NFR-602
- [x] T727 Build `API/payments/chainpayments.py` after `contracts/chainpayments-api.md` · FR-601

## Phase 3: An Owner Pays, and the Plan Begins, User Story 1 (P1)

**Goal**: from choosing to a running plan, without a person.

**Independent Test**: the pretended service, from "Your plan" to a running plan.

- [x] T728 [P] [US1] Write tests for making a checkout, twice the same, another choice, a changed price, another currency, an ended plan, the feature off, a helper, and two owners, in `TESTS/integration/test_checkouts.py` · FR-601, FR-602, FR-613
- [x] T729 [US1] Add `CheckoutData` to `API/core/database.py` with the rules and states of Checkout in `data-model.md`, also for deleting an account · FR-602, FR-616
- [x] T730 [US1] Build making and reading in `API/payments/service.py` · FR-601, FR-602
- [x] T731 [US1] Add the addresses for owners of `contracts/owner-and-operator-api.md` in `API/payments/routes.py` · FR-601
- [x] T732 [US1] Ask in the worker, with the times of D6, in `API/payments/watching.py` and `API/jobs/worker.py` · FR-608, FR-610
- [x] T733 [US1] Add coins, the warning, and the state to `PAGES/account/plan/`, in English and Somali · FR-603, FR-609
- [x] T734 [US1] Build the invented payment page for `pretend`, which production refuses, in `API/payments/pretend.py` · NFR-604

## Phase 4: Nobody Gets a Plan Without Paying, User Story 2 (P1)

**Goal**: no false message begins a plan.

**Independent Test**: every kind of false message, and nothing changes.

- [x] T735 [P] [US2] Write tests for each step of `contracts/webhook.md`: no, a wrong, and a changed signature, another secret, `webhook.test`, an unknown payment, five times the same, mixed-up order, and time, in `TESTS/security/test_payment_messages.py` · FR-604, FR-605, FR-607, NFR-603
- [x] T736 [P] [US2] Write one test for each row of "Comparing" in `contracts/webhook.md`, and for unknown states, in `TESTS/unit/test_comparing.py` · FR-606
- [x] T737 [US2] Build comparing in `API/payments/service.py`, with decimal numbers only · FR-606
- [x] T738 [US2] Build `API/payments/webhook.py`, and add `/hooks/chainpayments` to `API/app.py` · FR-604, FR-605

**After this phase, the feature can be shown (MVP).**

## Phase 5: When Something Goes Wrong, User Story 3 (P2)

**Goal**: no money is forgotten.

**Independent Test**: too little, too late, nothing, and no answer.

- [x] T739 [P] [US3] Write tests for each state in `data-model.md`, the rest that arrives, a late payment, an ended one that becomes paid, a lost message, and a service that does not answer, in `TESTS/integration/test_unhappy_payments.py` · FR-610 to FR-612
- [x] T740 [US3] Build these states in `API/payments/service.py`, with words for the owner in both languages · FR-611, FR-612
- [x] T741 [US3] Let payments that were seen protect from going offline, and open pages not, in `PlanData.stop` · FR-611

## Phase 6: You See and Control It, User Story 4 (P2)

**Goal**: you know of everything that is unclear.

**Independent Test**: decide an unclear payment, both ways.

- [x] T742 [P] [US4] Write tests for the list, both decisions, twice, others who ask, and trouble in the overview, in `TESTS/integration/test_checkout_decisions.py` · FR-611, FR-615
- [x] T743 [US4] Build the operator's addresses in `API/operator/plans.py`, and the part `payments` in `API/health/status.py` · FR-611, FR-615
- [x] T744 [US4] Add both to `PAGES/operator/plans/` and `PAGES/operator/page.tsx` · FR-615

## Phase 7: Server, Documents, and Final Checks

- [x] T745 Let `/hooks/chainpayments` through in `infra/server/compose.yaml`, add the settings, and make the test copy anew with `infra/copy/make.py`, where it stays `pretend` · FR-604, FR-614
- [x] T746 Write the settings into `README.md`, the setup of messages and keys into `infra/server/README.md`, and add `docs/personal-data.md`, the download, the legal draft, and `docs/somali-texts.md` · FR-616
- [ ] T747 Try steps 2 of `quickstart.md` with a test key, and answer U3 and U4 in `research.md`. **Needs the owner.** · FR-601
- [ ] T748 Ask a lawyer and an accountant about cryptocurrency, tax, receipts, and refunds. **Needs the owner.**
- [x] T749 Write `tests/e2e/chainpayments.spec.ts` for the whole way with `pretend`, then run all tests, also the present ones, and fix what they find · FR-613, NFR-604
- [ ] T750 Make one small real payment on the real server, step 3 of `quickstart.md`. **Needs the owner.** · NFR-605
- [x] T751 Write the results into `TRACKER.md`, and report plainly what works and what is not proven · NFR-605

## Order

```text
Setup (T719-T722) -> Foundation (T723-T727) -> US1 -> US2 -> show it
                                                       -> US3 -> US4 -> Server and checks
```

- US1 and US2 are only shown together: a payment that nobody checks is worse than none.
- T747 can come as soon as Phase 4 is done, and the earlier the better, because it proves the documentation right or wrong.
- **Beside each other**: T723 with T725 and T726. T735 with T736. Never two that change `API/payments/service.py`.

## How Many

| Part | Tasks |
|------|-------|
| Setup and foundation | 9 |
| User Story 1 | 7 |
| User Story 2 | 4 |
| User Story 3 | 3 |
| User Story 4 | 3 |
| Server, documents, checks | 7, of which 3 need the owner |
| **Together** | **33** |

## Which of Your Tests Is Where

| Your list | Task |
|-----------|------|
| Payment creation | T728 |
| Invalid API credentials | T726 |
| Timeout and network failure | T726, T739 |
| Successful, failed, expired payment | T728, T739 |
| Invalid webhook signature | T735 |
| Duplicate webhook delivery | T735 |
| Incorrect amount | T736 |
| Activation exactly once | T723 |
| Provisioning only after a successful payment | T723, T739 |
