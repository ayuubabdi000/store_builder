# Implementation Plan: Traffic Without a Visitor Limit, and Three Plans

**Branch**: `015-traffic-and-plans` (work in `main`) | **Date**: 2027-01-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/015-traffic-and-plans/spec.md`

## Summary

The program that shows stores remembers finished pages for 10 seconds, limits how much work each store may cause at once, and lets new visitors wait only when nothing is left. Reserved power means several copies of a store, counted as several places, so the counting that exists already keeps it from being sold twice. A store can get more copies or move without a break. **No new program, company, or package.** The facts are in [research.md](research.md).

## What Differs From the Specification

| Specification | Plan | Why |
|---------------|------|-----|
| Cloudflare keeps copies in front of the servers (FR-1405) | **Later, and only if the test shows that it is needed.** The copies are kept on your own server first. | It wants payment information for customers' domains, and may limit free accounts that send mostly pictures (R4) |
| An own store server is reached directly (Story 5, scenario 3) | The server can be given to one store now. The direct way is planned when the first customer asks. | Nobody can try it before there is a second server (R11) |

**Approved by the owner on 2027-01-01, together with this plan.**

## Technical Context

**Language/Version**: Python 3.13, TypeScript with Next.js 16, as today

**Primary Dependencies**: only existing ones

**Storage**: MongoDB, 3 new collections and some new fields ([data-model.md](data-model.md)), migration `0046_traffic.py`

**Testing**: pytest with pretended boxes. Browser journeys run on GitHub. The load test runs apart from both.

**Target Platform**: the present server, and store servers from 010

**Project Type**: web application

**Performance Goals**: ten times as many page views for one store on the same server, and neighbors at most 20 percent slower. **Goals, not measured.**

**Constraints**: kept copies use at most 192 MB of the 768 MB that the program has. Off means exactly as today.

**Scale/Scope**: up to about 20 servers, as in 010

## Constitution Check

| Principle | Before | After the design |
|-----------|--------|------------------|
| II. Sandbox | Pass | The boxes, their limits, and the Runner stay as they are |
| III. Untrusted output | Pass | Kept pages go through the same checks as today before they are kept |
| IV. Isolation | Pass | Copies are kept by store and version. A store never learns cookies or addresses, so a page cannot be personal. |
| V. Deterministic | Pass | No AI anywhere in it |
| VI. Specification first | Pass | The owner approves plan and tasks before code |
| VII. People's data | Pass | Only sums are saved. The mark for the line holds no person. No new company sees anything. |
| VIII. Paid before provisioned | Pass | Reserved power only after a proven payment and with a kept place. Nothing here buys a server. |

No exception and no change of the rules is needed, because Cloudflare is not in front of the stores.

## How It Fits Together

```text
visit ─▶ which version, closed? (kept 5 s) ─▶ single visitor above the limit? ─▶ 429
            │
            ├─ /-/ and /shop-api/ ─▶ our own code, always fresh, never in the line
            ▼
       page kept? ──yes──▶ shown, and counted for the owner
            │no
       already being made? ──yes──▶ waits for that one
            │no
       room among the store's copies? ──yes──▶ the copy with the least work ─▶ kept 10 s
            │no
       has a cart, or was let in? ──yes──▶ waits inside
            │no
            ▼
       the line: a small page that goes on by itself
```

## Project Structure

### Documentation (this feature)

```text
specs/015-traffic-and-plans/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/api.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0046_traffic.py
├── src/store_builder/
│   ├── deployments/
│   │   ├── kept.py        # finished pages, files, and photos in memory. New.
│   │   ├── line.py        # how much at once, who waits, and the mark. New.
│   │   ├── copies.py      # several copies of a store, beside each other. New, out of gateway.py.
│   │   └── gateway.py     # uses them
│   ├── hosting/
│   │   ├── capacity.py    # places with sizes, servers for one store
│   │   ├── moving.py      # when a busy store moves. New.
│   │   └── requests.py    # asking for an own store server. New.
│   ├── accounts/plans.py, operator/plans.py, operator/servers   # reserved power
│   └── core/database.py, core/config.py
└── tests/ unit, integration, security
apps/workspace/src/   # prices, plan, the store's power, the operator's servers, texts en and so
tests/load/           # the traffic test. New.
infra/server/         # the setting TRAFFIC, and the guide
```

## Order of Work

| Step | What | Stories |
|------|------|---------|
| 1 | Kept pages, files, and photos | 1 |
| 2 | Limits at once, and the line | 2, 3 |
| 3 | **The traffic test, and its numbers** | 6 |
| 4 | Copies, starting beside, and moving | 2 |
| 5 | Plans with reserved power, and the pages for it | 4 |
| 6 | Asking for an own store server | 5, first half |

After step 3, the numbers say whether one program in front is enough, and whether Cloudflare is needed.

## Risks

| Risk | What is done |
|------|--------------|
| A page of one store or version is shown for another | The key holds both. A test tries to mix them. |
| An old price is ordered | Orders never use kept pages, as today. A test changes the price in between. |
| The memory of the program runs out | Fixed amounts for copies, and a test that fills them |
| One program in front is too slow | Measured in step 3, before anything is promised |
| Reserved power takes the few places of today | Six places in all: with 3 copies, one reserved store leaves room for three others. The page says "not available yet" when it is full. |

## Complexity Tracking

Nothing to justify.
