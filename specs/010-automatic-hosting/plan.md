# Implementation Plan: Automatic Hosting

**Branch**: `010-automatic-hosting` (work in `main`) | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/010-automatic-hosting/spec.md`

## Summary

Payments, plans, publishing, and containers exist. New are: places on several servers, a book of money for servers, an adapter for Hostinger, orders that are never sent twice, and stores that move when a server is lost. Other servers run **only the Runner**, reached through a secure door. Everything is off until the owner has set all limits. The facts are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13, TypeScript with Next.js 16, as today

**Primary Dependencies**: only existing ones (FastAPI, httpx, PyMongo). **No new package.**

**Storage**: MongoDB, 6 new collections ([data-model.md](data-model.md)), migration `0039_hosting.py`

**Testing**: pytest with a pretended provider. No network to Hostinger. No browser tests, as the owner decided.

**Target Platform**: Hostinger VPS with Docker and gVisor

**Project Type**: web application

**Performance Goals**: a store with a place is online within 5 minutes, and moved within 25 (proposals)

**Constraints**: nothing is bought in tests; the key only in the worker; today's publishing stays as it is while hosting is off

**Scale/Scope**: up to about 20 servers. One order at a time.

## Constitution Check

| Principle | Before | After the design |
|-----------|--------|------------------|
| II. Sandbox | Pass | Same container, limits, and gVisor on every server |
| IV. Isolation | Pass | Other servers hold no data. The operator sees counts and states only. |
| V. Deterministic | Pass | No AI anywhere in it |
| VI. Specification first | Pass | **The owner approves specification, plan, and tasks before code** |
| VII. People's data | Pass | Visits pass through memory of another server for a moment. The privacy text must say that servers are at Hostinger, as today. |
| VIII. Paid before provisioned | Pass | R3, R5, R9, and the six conditions of FR-913 |

No exception is needed.

## How It Fits Together

```text
verified payment ──(same transaction)──▶ book: + share
owner publishes ─▶ place free? ──yes──▶ kept ─▶ store starts there ─▶ answers? ─▶ online
                        │no
                        ▼
              capacity.py: which server, what cost
                        ▼
     approval.py: six conditions ──no──▶ waits for you, or for money
                        ▼yes
     orders.py in the worker: reserve ▶ send once ▶ look ▶ set up ▶ test ▶ ready ▶ waiting owners
```

## Project Structure

### Documentation (this feature)

```text
specs/010-automatic-hosting/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md, TRACKER.md
├── contracts/   # hostinger.md, runner.md, api.md
└── checklists/  # requirements.md, implementation.md
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0039_hosting.py
├── src/store_builder/
│   ├── hosting/
│   │   ├── money.py       # the book. Only calculates.
│   │   ├── capacity.py    # places, which server, what is needed
│   │   ├── approval.py    # the six conditions
│   │   ├── base.py        # what a provider must do
│   │   ├── hostinger.py   # the adapter
│   │   ├── pretend.py     # for tests and development
│   │   ├── offers.py      # what the worker has read about prices
│   │   ├── script.py      # the text that sets up a server
│   │   ├── orders.py      # one step after the other, in the worker
│   │   ├── watching.py    # looks at servers, moves stores, renews
│   │   └── routes.py      # the owner's waiting list
│   ├── operator/servers.py
│   ├── core/database.py   # HostingData, PlaceData, one entry in PaymentData
│   ├── sandbox/{runner,provider}.py    # secure door, "look"
│   ├── deployments/{gateway,routes,service}.py   # by place
│   └── accounts/plans.py  # grace_days, notes during it
└── tests/
apps/workspace/src/app/{operator/servers,account/plan}/
infra/server/{compose.yaml,README.md}
```

**Structure Decision**: one new folder `hosting/` inside the present program. The worker does all long work, beside its other loops. No new program on the main server.

## Order, and What Can Be Switched On When

1. **Book and limits.** Changes nothing for owners.
2. **Places** for the main server alone. The same number as today.
3. **Secure Runner and a second server added by hand.** Useful without any purchase.
4. **Adapter and orders**, with the pretended provider.
5. **Upfront months and the waiting list.**
6. **End, grace, renewal.**
7. **Lost servers.**

## Security Boundaries

- `HOSTINGER_TOKEN` is only in the worker. The adapter has no call that deletes, stops, or recreates (R11).
- `HOSTING_SECRET` is in the worker, in the program that shows stores, and in the API, which must show you the script for a server that you bought by hand. It opens only the doors of Runners, and those answer only to the main server's address. Another server gets only its own secret.
- A server that was taken over could show wrong pages of the stores on it. It cannot read orders, other stores, or the database.
- An owner's yes counts for one order and one amount.

## Testing

Tests first for the book, places, orders, and conditions. Random orders with a fixed seed for SC-901. Each guard is removed once, to see that a test fails. Old tests of publishing, plans, and payments run unchanged (NFR-905).

## Deployment

Off by default. Going live needs, in this order: finished programs on GitHub, the token, the limits, one server added by hand, then one real purchase **together with the owner**.

## Complexity Tracking

| Added | Why | Simpler way that was refused |
|-------|-----|------------------------------|
| Six collections | Money, places, and orders have different rules and guards | One collection for all could not guard "one open order" and "one place" |
| A secure door in the Runner | It must be reached from outside now | A private network between servers changes the main server and needs another program |
