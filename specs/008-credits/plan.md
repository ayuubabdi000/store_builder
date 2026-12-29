# Implementation Plan: Credits for AI Work

**Branch**: `008-credits` (the work goes on in `main`) | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/008-credits/spec.md`, approved on 2026-12-28

## Summary

Plans bring credits each month, AI work has a fixed price, and nothing runs without a plan. First the real costs are measured, without anybody noticing. Then come purses with a list of all changes, in the same places that hold and settle work today. It all stays switched off until you choose a day.

## Technical Context

**Language/Version**: Python 3.13, TypeScript 5

**Primary Dependencies**: FastAPI, Pydantic, Next.js 16. **No new package and no new service.**

**Storage**: MongoDB replica set, with transactions. Eight new collections, and only new optional fields in present ones.

**Testing**: pytest, Playwright, with pretended AI and payments

**Target Platform**: The project's own server

**Project Type**: Web application with an API, a worker, and a website

**Performance Goals**: Proposed: at most 0.2 seconds more when work begins

**Constraints**: Whole numbers only. Off until the day that you choose, at least 30 days ahead.

**Scale/Scope**: Some hundred owners, some thousand changes a month

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| MUST NOT receive, hold, or send money | Pass | Owners pay you, as in 006 and 007. Credits are a right to use something, and cannot be paid out. **Your lawyer should confirm this.** |
| II. AI only in the frontend | Pass | No AI sees or changes credits, prices, or costs |
| IV. Isolation | Pass | All of it belongs to the account that is signed in. Tried with two owners and a helper. |
| V. Deterministic | Pass | Prices and sums are plain code |
| VI. Specification first | Pass | Approved on 2026-12-28 |
| VII. People's data | Pass | The list is in the download, and goes with the account. `job_costs` names nobody. |

Checked again after the design: no exception.

## Decisions

The reasons for K1 to K6 are in [research.md](research.md).

| No. | Decision |
|-----|----------|
| K1 | A fixed price for each kind of work |
| K2 | Purses with an end, and a list that is only added to |
| K3 | `Hold` beside `Take`, in `enqueue` and `settle` |
| K4 | All months are written down when somebody pays |
| K5 | Purchases in collections of their own |
| K6 | Costs in millionths of a dollar |
| K7 | **The switch is a day in the database**, and no setting. Before it, everything is as today. So it can be announced, and stopped until then. |
| K8 | On that day, owners without a plan get one named "Before", which has just ended. Then the present notes, the 14 days, and going offline do the rest. |
| K9 | The price on the button is sent along. If it is not the present one, nothing begins. |
| K10 | Your own account is not limited, as today |
| K11 | The free plan disappears from "Plans", and `begin_free` does nothing from that day |

## Prices That the Specification Did Not Name

The program has four more kinds of AI work, all small. **Proposed**, and set after measuring like the others:

| Work | Price |
|------|-------|
| Making the brand again | 3 credits |
| Making all products again | 12 credits |
| Example products, without a search | 3 credits |
| Taking over one found product (up to 2 searches) | 1 credit |

Several pictures at once cost 1 credit each. Publishing costs nothing, because it uses no AI. Making the store newer (`update_store`) costs nothing either, but needs a running plan: it asks the AI only in the rare case that the old arrangement does not fit the products any more.

## Project Structure

### Documentation (this feature)

```text
specs/008-credits/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/api.md
├── tasks.md
├── implementation.md    # Step by step, with the hard parts
└── TRACKER.md           # Where it stands
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0036_credits.py
├── src/store_builder/
│   ├── credits/             # new: prices, purses, months, costs, routes
│   ├── operator/credits.py  # new: prices, costs, earnings, giving, and the day
│   ├── core/database.py     # CreditData, CostData, and Hold
│   ├── jobs/queue.py, usage/limits.py, accounts/plans.py, accounts/activation.py
│   └── payments/            # the same code for purchases of credits
└── tests/
apps/workspace/src/
├── app/account/credits/, app/prices/, app/operator/earnings/
├── components/Price.tsx     # "12 credits, 288 left", on each AI button
```

**Structure Decision**: a folder `credits/`, because usage, payments, and accounts all need it, and none of them owns it.

## Risks

| Risk | What we do |
|------|------------|
| **Building a store costs far more than 36,000 tokens.** That number is an average over 17 examples, most of them small changes or refusals. One new design alone was never measured. | Its price of 12 credits is the least certain one. Phase 2 shows the real number, before any price is set. |
| The assumed costs are wrong | Phase 2 measures before a price is set. The page warns above 30 percent. |
| Few people buy without trying | Prices and an example are open to everybody. You see how many accounts never buy. |
| Owners from before are angry | 30 days, clear words, and nothing deleted |
| One forgotten way to the AI stays free | `enqueue` is the only door, and a test goes through all kinds of work |
| Credits are lost when something stops | One transaction, a unique key for each change, and a check of all sums each night |
| Six places on the server | Not solved here |

## Complexity Tracking

| Exception | Why needed | Simpler way, and why not |
|-----------|------------|--------------------------|
| Purses and a list | Ends that differ, and proof for the owner | One number cannot explain itself |
| Two more collections for purchases | Going back to the version before stays safe | A field in the present ones would let the older program begin a plan |
