# Implementation Plan: The Complete Customer Journey, with Manual Payment

**Branch**: `005-customer-journey` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Before the cart, the shared storefront gets a search, several pictures, link previews, and one language for each store. From checkout on, real orders are an addition to the
test orders of today. The program that shows stores answers the order, payment, and following pages itself, below
`/-/`, as it already does with contact and reports. So a store's own code never sees a name, an address, or a payment number, and no design can change them.
The owner works with orders in the existing admin. No new package, no new service, and no payment company.

## Technical Context

**Language/Version**: Python 3.13, TypeScript 7

**Primary Dependencies**: the present ones only: FastAPI, Pydantic, PyMongo, Next.js 16, React 19

**Storage**: MongoDB with transactions. One new collection, new fields on `orders` and `stores` ([data-model.md](data-model.md)).

**Testing**: pytest with a real database, Playwright with Chrome and axe

**Target Platform**: the owner's server with Dokploy

**Project Type**: web application with an API, a worker, and a program that shows stores

**Performance Goals**: payment page readable within 5 seconds at 400 kilobits a second (NFR-404, proposed)

**Constraints**: the shopper's pages work without JavaScript. Store Builder never handles money. AI is not involved.

**Scale/Scope**: 6 stores online, up to 5,000 orders each

## Constitution Check

*Checked before and after the design, with version 1.5.0.*

| Principle | Result | How |
|-----------|--------|-----|
| I. Own commerce backend | Pass | All of it is in Store Builder. No payment company. |
| II. AI only in the frontend | Pass | The order pages are outside of a store's code. Search and words are in protected folders of the storefront. The agents get no new tool and no new permission. |
| III. Checked before use | Pass | Everything that people type is checked on the server |
| IV. Stores are apart | Pass | New records go through the same layer. The operator sees requests and steps, and no shopper's details. |
| V. Deterministic | Pass | Sums and steps are plain code |
| VI. Specification first | **Waits** | The widened version needs the owner's approval before any code. Every task names its requirement. |
| VII. People's data | Pass | Purpose, receiver, and time are at the form. Deletion and download cover the new details. |
| No payments | Pass | Changed on 2026-12-27: direct payment by hand is allowed, and holding money stays forbidden |
| Change gate: pull requests | **Exception** | Changes go to the main branch, as until now (GAP-024 of the system analysis). The owner decides about it separately. |

## The Parts

| Part | What it does | Where |
|------|--------------|-------|
| Search | Words over the products that the page has loaded anyway | `storefront/src/lib/search.ts`, `storefront/src/app/search/` |
| Words of a store | All fixed words, in English and Somali | `storefront/src/lib/words.ts` |
| More pictures | Up to 5 for a product | `images/storage.py`, `commerce/products.py`, page "Pictures" |
| Link previews | Picture, name, and price for messengers | `storefront/src/app/` |
| Information | Delivery, ways to pay, and returns | `shopping/pages.py`, at `/-/info` |
| Help and returns | Requests, answers, and money back | `commerce/requests.py` |
| Coming back | Orders of this device, and ordering again | `shopping/device.py` |
| Ways to sell | Payment methods, areas, collecting, returns. Asking for real orders. | API: `commerce/selling.py`, `commerce/selling_routes.py`. Page "Payment and delivery". |
| The operator's yes | Requests, yes, no, stop | `operator/routes.py`, page `/operator/requests` |
| Order pages | Details, check, payment, following | `shopping/pages.py`, `shopping/words.py`, answered by `deployments/gateway.py` |
| Private link | Made from the order's ID and a secret, so nothing is stored | `shopping/links.py` |
| Steps of an order | Which step may follow, and who may do it | `commerce/order_steps.py` |
| Time limit | Ends unpaid orders | `commerce/ending.py`, in the worker |
| Messages | One for each step, if there is mail and an address | `mail/texts.py`, `mail/sending.py` |

## How the Way of a Shopper Changes

```text
Link with a preview → home, collections, filters, /search/<words> → product (pictures, /-/info, question to the owner)
        ↓
Cart in the store → "Go to checkout" (/checkout)
   test store:  the store's own page, as today
   real store:  answered by Store Builder → /-/order (details) → check the sum → order
                → /-/order/<private link>  (pay, enter the number, follow, cancel, get help, say how it was)
                → /-/orders  (my orders on this device, order again)
```

A store becomes real when all three are true: the owner asked, the operator said yes, and a version **without the test notice** is online. Old versions still say
that everything is a test, so they can never take a real order.

## Project Structure

### Documentation

```text
specs/005-customer-journey/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md
├── checklists/requirements.md
└── contracts/  storefront.md  owner-api.md  shopper-pages.md  operator-api.md
```

### Source Code

```text
apps/api/
├── migrations/0019_manual_payment.py
├── src/store_builder/commerce/    selling.py selling_routes.py order_steps.py ending.py requests.py, and changes in
│                                  orders.py order_routes.py order_states.py customers.py overview.py store_config.py
├── src/store_builder/shopping/    pages.py words.py links.py device.py
└── tests/integration/             test_selling.py test_real_orders.py test_order_steps.py test_ending.py test_requests.py
apps/workspace/src/app/workspaces/[id]/selling/   the new page, and changes in orders, overview, customers
apps/workspace/src/app/operator/requests/
storefront/src/app/search/  lib/search.ts  lib/words.ts, and changes in app, components, sections, and lib/cart.tsx
```

**Structure Decision**: the shopper's pages get a folder of their own, because `trust/pages.py` is about something else and would grow too large.

## Complexity Tracking

| What | Why it is needed | Simpler way, and why not |
|------|------------------|--------------------------|
| Order pages outside of the storefront | A design by AI must not see or change payment details (FR-413) | The present form in the storefront. A store's own code runs beside it and could read it. |
| Two fields for the state (`state` and `step`) | Lists, search, and all old orders work with `state` | One field. Every old order and test would have to change. |
