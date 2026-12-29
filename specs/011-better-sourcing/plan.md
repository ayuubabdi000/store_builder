# Implementation Plan: Better Sourcing

**Branch**: `011-better-sourcing` (work in `main`) | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/011-better-sourcing/spec.md`

## Summary

Searching, adding, approving, and lowering prices exist. New are: facts about suppliers and a fixed order of results, the real cost of each product, a question before every loss, daily exchange rates, and a weekly look at suppliers' prices. The facts are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13, TypeScript with Next.js 16, as today

**Primary Dependencies**: only existing ones (FastAPI, httpx, PyMongo). **No new package.**

**Storage**: MongoDB, 3 new collections for stores and 3 for Store Builder ([data-model.md](data-model.md)), migration `0042_sourcing.py`

**Testing**: pytest with recorded shapes and invented suppliers. No network. No browser tests here, as the owner decided. GitHub runs them.

**Target Platform**: the owner's server with Docker

**Project Type**: web application

**Performance Goals**: the products page stays as fast as today with 100 products (proposal): two more reads, and no call to another service

**Constraints**: at most 500 looks a month until the operator says otherwise; costs are seen by the owner only; no selling price changes by itself

**Scale/Scope**: about 100 stores with 20 products are 8,700 looks a month. The operator then has to raise the limit, or looks come later than after 7 days. The page says since when.

## Constitution Check

| Principle | Before | After the design |
|-----------|--------|------------------|
| III. Untrusted until validated | Pass | Texts of the marketplace are shortened and cleaned as today, and numbers have limits |
| IV. Isolation | **Corrected** | Helpers can see supplier prices today. T876 closes this first. Kept answers of searches name nobody. |
| V. Deterministic | Pass | Order, sums, and reasons are code. The AI gets no supplier facts. |
| VI. Specification first | Pass | **The owner approves plan and tasks before code** |
| VII. People's data | Pass | New store data goes into the download and is deleted. The rates service learns nothing but our server's address. |
| VIII. Paid before provisioned | Not touched | |
| Scope | Pass | Read-only discovery through a replaceable interface. No orders, and no messages to suppliers. |

One new service: ExchangeRate-API. It is needed because fixed rates get old, and no existing service has rates. No exception is needed.

## How It Fits Together

```text
search ─▶ kept answer of today? ─no─▶ API.SH ─▶ facts ─▶ ranking.py ─▶ owner, or the AI's list
                                                             │
product added ─▶ product_sources (price, weight, facts)      ▼ reason in one sentence
                       │
owner's numbers ───────┼──▶ costs.py ──▶ page, suggested price, "you lose 2.10 on each"
exchange rate of today ┘
                       ▲
worker, every 10 minutes: due? ─▶ limit free? ─▶ look ─▶ source_changes ─▶ one email a day
```

## Project Structure

### Documentation (this feature)

```text
specs/011-better-sourcing/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md, TRACKER.md
├── contracts/api.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0042_sourcing.py
├── src/store_builder/
│   ├── marketplace/{base,apish,fake,finding,routes,catalog}.py  # facts, filters, 404, kept answers
│   ├── sourcing/
│   │   ├── ranking.py   # the order, and the sentence. Only calculates.
│   │   ├── costs.py     # real cost, suggested price, loss. Only calculates.
│   │   ├── rates.py     # reads and checks exchange rates
│   │   ├── looking.py   # the weekly look, in the worker
│   │   ├── losses.py    # the question before a loss, for all places that change a price
│   │   └── routes.py    # the owner's numbers and changes
│   ├── agents/product.py            # takes the order, and saves the reason
│   ├── commerce/{products,discount_routes,table_routes}.py   # ask before a loss
│   ├── operator/searching.py, health/status.py, mail/texts.py, jobs/worker.py
│   └── core/database.py             # SourcingData, RateData, SearchUseData
└── tests/
apps/workspace/src/app/workspaces/[id]/products/{search,ProductCard,CostForm,SourcingForm,Changes}
```

**Structure Decision**: one new folder `sourcing/` in the present program, and one more side loop in the worker. No new program.

## Order, and What Is Useful When

1. **Close the gap**: supplier prices for the owner only. Can go out alone.
2. **Suppliers** (US1). Costs nothing more than today.
3. **Real cost and rates** (US2).
4. **Weekly looks** (US3). Begins only with stores that are online.

Each step can go to GitHub by itself.

## Testing

Tests first. Sums are compared with 20 examples worked out by hand. Each guard is removed once, to see that a test fails: the 404 rule, the limit, "written down before it is asked", the loss question in each of its seven places, and "owner only".

## Complexity Tracking

| Added | Why | Simpler way that was refused |
|-------|-----|------------------------------|
| `product_costs` beside `product_sources` | The owner's number must always win, also after a look | One record for both: each look would have to know what not to touch |
| `source_changes` | Owners have to be able to say "seen", and get one email a day | A mark on the product cannot hold two changes |
| `search_answers` | FR-1020, and it saves money | The marketplace's own 24 hours save time, but cost the same |
