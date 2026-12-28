# Plan of Release 2: Selling Better

**Date**: 2026-12-28 | **State**: approved on 2026-12-28 | **Wishes**: Stories 4 and 5, FR-509 to FR-515, in [spec.md](spec.md) | **Tasks**: Phases 6 to 9 in [tasks.md](tasks.md)

## Summary

Owners lower prices for a time, make codes such as "EID10", and every paid real order gets a receipt with tax. No new package, no new service, and no AI.

**Main idea**: one place, `commerce/sums.py`, calculates everything: price, lowered price, code, delivery, and tax. Cart, order, and receipt ask it, and nobody else calculates.
The order keeps a copy of the result, so later changes never touch it.

## Decisions

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| S1 | A product has at most one lowered price, with a beginning and an end. It is calculated when somebody looks. | It begins and ends by itself, also while the worker is down | A job that changes prices at midnight |
| S2 | The old price beside it is the **lowest one that was asked in the 30 days before**. The server remembers price changes from the day of this release. | FR-509. Nobody can raise a price for a day and then "lower" it. | Letting the owner type an old price |
| S3 | Stores from before show the lower price at once. The old price beside it needs publishing again. | They ask the server for prices already | Changing their pages from outside |
| S4 | One code for each order. It counts on the products, never on the delivery, and also on lowered prices. | Easy to explain. The owner sees a warning when both meet. | Several codes together |
| S5 | A shopper can type the code in the cart, and on the page for ordering, which the server makes itself. | The second one also works in stores from before | Only in the cart |
| S6 | "Once for each phone number" is checked when the number is typed. Only a fingerprint of the number is kept, until 30 days after the code has ended. | The number itself is deleted 30 days after the order | Keeping the numbers |
| S7 | A canceled or never paid order gives its use of the code back. | Otherwise somebody could use a code up without paying | Counting every try |
| S8 | A percentage is rounded once for the whole order, to the smallest unit, and then shared out over the lines. | Every line, the tax, and money that goes back fit to the last cent | Rounding each line |
| S14 | The day on a receipt is in universal time (UTC), for shopper, owner, and table | Otherwise the same paper would have two days, or be in two months | The clock of whoever looks |
| S9 | A receipt is made in the same moment in which the money is confirmed: by the owner, or for cash with the delivery. Its number is the next one of this store, saved together with the step. | FR-512: no gaps, also when many confirm at once | A number from the order. Those have gaps. |
| S10 | A receipt never changes. Money that went back, and a confirmation that was a mistake, get a second paper with a number of its own. | FR-515 | Changing the first one |
| S11 | The tax is inside the price. It is calculated from the sum of each rate, half up. The delivery has the store's rate too. | FR-514 | Adding it at the end |
| S12 | A receipt is a page that prints well. "Save as file" is the browser's own printing into a PDF. | No new package, and it works on phones | A program that makes PDFs |
| S13 | Receipts carry **no private name, phone, or address**. A company's name and tax number are only there if the shopper typed them. | Shoppers' details are deleted 30 days after the end | Names on every receipt |

**Open, and not mine to decide**: how long receipts must be kept, and whether something is missing on them. Until an accountant answers, they stay as long as the store exists. An owner who
deletes a store is told to download them first.

## What Is Saved

| Where | New | Rules |
|-------|-----|-------|
| `products` | `lowered`: `kind` (`percent` or `sum`), `value`, `begins`, `ends`. `prices`: earlier prices with the day of the change, also lowered ones. | 1 to 90 percent. A sum must be below the price. `ends` at most one year ahead. The last 50 changes. |
| `products` | `tax_free` | Yes or no |
| `codes` (new, of a store) | `word`, `kind`, `value`, `begins`, `ends`, `smallest_minor`, `most_uses`, `once_each`, `on`, `used`, `revision` | `word`: 3 to 20 letters and digits, the same in small and capital letters, once for each store |
| `code_uses` (new, of a store) | code, order, fingerprint of the phone number, `until` | One for each order. With `once_each`, also one for each fingerprint. |
| `selling` | `tax`: `rate` in hundredths of a percent, `number`, `address` | 0 to 5,000. Empty means no tax on receipts. |
| `orders` | `discount`: `word`, `minor`. For each line `usual_minor`, `discount_minor`, `tax_rate`. `company`: name and tax number. | Copies. Older orders stay valid without them. |
| `receipts` (new, of a store) | `number`, `kind` (`paid` or `back`), `order_id`, `of` (the first paper), seller, lines, sums, tax, way of paying, `at` | Number once for each store. Nothing can change or delete one, except deleting the store. |

## Addresses

| Address | What it does | Answers |
|---------|--------------|---------|
| `PUT`, `DELETE /workspaces/{id}/products/{product}/lowered` | Lower a price for a time | 422 with the field |
| `GET`, `POST /workspaces/{id}/codes`, `PUT /workspaces/{id}/codes/{code}` | The owner's codes, with how often each was used | 409 `word_taken`, 409 `changed` |
| `PUT /shop-api/cart/code`, `DELETE` | A shopper's code | 409 `code_unknown`, `code_over`, `code_not_yet`, `code_used_up`, `code_too_little` with the missing sum |
| Ordering | As today, with the code from the cart | 409 `code_once` for a number that used it already. The page then shows the full price before anybody orders. |
| `GET /-/order/{key}/receipt/{number}` | The receipt of an order, for whoever has its private address | 404 |
| `GET /workspaces/{id}/receipts?month=2027-01` | The owner's receipts | |
| `POST /workspaces/{id}/receipts/download` | All of a month, with one table of sums | 409 `nothing_there` |

At most 20 wrong codes from one address in 15 minutes, so that nobody can guess them.

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| I, II. Own backend, AI only in the frontend | Pass | Sums and codes are in Store Builder. No agent sees or changes them. |
| IV. Stores are apart | Pass | All three collections belong to one store, and are tried with two owners |
| V. Deterministic | Pass | Sums are calculated by code, and compared with 100 examples that were calculated by hand |
| VII. People's data | Pass | S6 and S13. Download and deletion cover the new data. |
| No payments | Pass | A receipt says that the owner got money. Store Builder never receives, holds, or sends any. |

## Risks

| Risk | What helps |
|------|------------|
| A sum differs between cart, order, and receipt | One calculation, and a test that compares all four places (FR-511) |
| An old store does not understand a new answer from the server | New fields are only added. A store from before is tried first of all (T630). |
| Two shoppers take the last use of a code | It is counted in the same step that saves the order, like the last piece in stock |
| Tax rules that I do not know | Store Builder suggests no rate, and tells the owner to ask an accountant |
