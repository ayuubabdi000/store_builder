# Implementation Plan: Paying for a Plan with ChainPayments

**Branch**: `007-chainpayments` (the work goes on in `main`) | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/007-chainpayments/spec.md`

## Summary

An owner chooses a plan and a stablecoin, and pays on the page of ChainPayments. A signed message, or our own asking, makes the worker read the payment. If everything is exactly as agreed, the plan begins once, and stores come back. The present way by hand stays, and both use the same code to begin a plan.

## Technical Context

**Language/Version**: Python 3.13, TypeScript 5

**Primary Dependencies**: FastAPI, `httpx`, Pydantic, Next.js 16. **No new package.**

**Storage**: MongoDB replica set. Two new collections, and three new optional fields.

**Testing**: pytest with a pretended ChainPayments (`httpx.MockTransport`), Playwright

**Target Platform**: The project's own server (Dokploy, Traefik)

**Project Type**: Web application with an API, a worker, and a website

**Performance Goals**: Proposed: messages answered within 2 seconds, plan running within 1 minute with messages and 5 without

**Constraints**: No real payment and no real key during building. No personal data to ChainPayments.

**Scale/Scope**: Up to some hundred owners. About 1 request a minute for each open payment, far below their 120 a minute.

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| "No payments through Store Builder until a specification is approved" | **Needs the change to 1.6.0**, which is approved with the specification | The money goes from wallet to wallet. No code here can move money. |
| MUST NOT receive, hold, or send money, or ask for a card number, PIN, or code | Pass | There is no field for a wallet, key, or secret word of anybody |
| I. Own backend | Pass | ChainPayments only watches payments. Plans, limits, and stores stay here. |
| II. AI only in the frontend | Pass | No AI and no store ever gets a key. The runner and sandboxes have no settings of it. |
| IV. Isolation | Pass | All questions use the signed-in account. Tried with two owners and a helper. |
| V. Deterministic, provider-neutral | Pass | One small interface, `PaymentService` in `payments/base.py` |
| VI. Specification first | **Open** | Building begins after the approval |
| VII. People's data | Pass | Only a random reference leaves. Download and deletion are part of the work. |

Checked again after the design: no other exception.

## How Your Task Fits into This Project

| You asked for | Here | Why there |
|---------------|------|-----------|
| `ChainPaymentsProvider` | `payments/chainpayments.py` | Like `marketplace/apish.py` |
| `PaymentService` | The interface is in `payments/base.py`, and the work in `payments/service.py` and `payments/watching.py` | Makes a checkout, reads it, and compares. Knows no plans and no stores. |
| `Payment` model | `checkouts`, with `CheckoutData` in `core/database.py` | Only `core/database.py` may use the database |
| `WebhookHandler` | `payments/webhook.py` | Signature, and "look at this one" |
| `SubscriptionActivationService` | `accounts/activation.py` | Begins a plan once, for both ways to pay |
| Infrastructure provisioning | `PlanData.put_back`, which exists | Store Builder makes no servers for single owners. What has to be "provided" is that stores go online again with the new limits. |

```text
owner -> service.begin -> checkout "new" -> POST /payments -> "open" -> page of ChainPayments
                                                                              |
           message -> webhook.py -> look now --+                      wallet to wallet
           timer --------------------------- --+                              |
           owner comes back -----------------+-+                       ChainPayments
                                               v
                              worker: GET /payments/{id} -> compare
                                 | exactly as agreed         | anything else
                                 v                           v
                       activation.py: payment, plan,     "unclear": the operator decides
                       and "put_back", all together
                                 v
                       stores come back, then "put_back" is removed
```

## Project Structure

### Documentation (this feature)

```text
specs/007-chainpayments/
├── spec.md              # What and why
├── plan.md              # This file
├── research.md          # What the documentation says, and what it leaves open
├── data-model.md
├── contracts/           # Owner and operator, messages, and what we use of ChainPayments
├── tasks.md
├── implementation.md    # Step by step, with the hard parts
├── quickstart.md        # How to try it
└── TRACKER.md           # Where it stands
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0035_checkouts.py
├── src/store_builder/
│   ├── payments/            # new: base, chainpayments, pretend, providers, service, webhook, watching, routes
│   ├── accounts/activation.py   # new
│   ├── accounts/plans.py, operator/plans.py   # use activation
│   ├── core/config.py, core/database.py, app.py, jobs/worker.py, health/status.py
└── tests/fakes/chainpayments.py, tests/integration/, tests/unit/, tests/security/
apps/workspace/src/app/account/plan/, apps/workspace/src/app/operator/plans/
infra/server/, infra/copy/make.py
```

**Structure Decision**: a new folder `payments/`, because it is an outside service like `marketplace/` and `mail/`.

## Settings

| Name | Who | Meaning |
|------|-----|---------|
| `PAYMENT_PROVIDER` | API, worker | `off` (usual), `pretend` (never in production), `chainpayments` |
| `CHAINPAYMENTS_ENVIRONMENT` | API, worker | `test` (usual) or `live` |
| `CHAINPAYMENTS_API_KEY` | API, worker | Secret |
| `CHAINPAYMENTS_WEBHOOK_SECRET` | API | Secret, at least 32 letters |
| `CHAINPAYMENTS_COINS` | API | Such as `tron/usdt,polygon/usdc`. Only documented stablecoin pairs. |

The program does not start if a setting is missing, if `live` has a key that does not begin with `crypt_`, if `test` has one that does not begin with `test_`, if the real website has `test`, or if any other place has `live`. The test copy always has `pretend`.

## Decisions

| No. | Decision | Why |
|-----|----------|-----|
| D1 | Fixed payments in stablecoins | The amount can be checked exactly ([research.md](research.md)) |
| D2 | A message only says "look". The worker reads and decides. | One way for everything, and quick answers |
| D3 | The checkout is saved before ChainPayments is asked | A stop loses nothing |
| D4 | Beginning a plan is one transaction: checkout to `paid`, a confirmed payment with a unique `checkout_id`, and the plan with `put_back` | "Exactly once" holds in the database, not only in the code |
| D5 | Stores come back afterwards, by the worker, as often as needed | It is safe to repeat |
| D6 | Asking: every minute while open, every 30 seconds once seen, every 5 minutes for a missing rest. Never after `expired`, but a message starts it again. | Their documentation allows 15 to 30 seconds while open |
| D7 | A test key works only on this computer | With one on the real website, "Simulate Payment" would give everybody a free plan. Test payments send no messages, so nothing public is needed for trying. |
| D8 | An offset above 1.00 is refused | An owner has agreed to a price |
| D9 | More than agreed begins the plan. Less never does by itself. | U2 in research.md |
| D10 | `/hooks/chainpayments` is a path of its own | The part for the website refuses requests from elsewhere, and that must stay |

## Risks

| Risk | What we do |
|------|------------|
| The company disappears, or raises its fees | Payment by hand stays. The adapter can be replaced. |
| Their answer or signature differs from the documentation | Anything unknown never counts as paid. T747 tries it. |
| A false address behind the plan "paid" | Reading is only possible at one fixed address, over a safe connection |
| Release 5 is not tested yet, and this builds on it | T720 is first |
| An owner sends on the wrong network | A clear warning before. Nobody can bring it back. |
| Law, tax, and sanctions | The owner's lawyer, before the first real payment |

## Complexity Tracking

| Exception | Why needed | Simpler way, and why not |
|-----------|------------|--------------------------|
| Two ways to notice a payment | Messages can get lost, and test payments send none | Only asking: slower. Only messages: a lost one means a lost payment. |
