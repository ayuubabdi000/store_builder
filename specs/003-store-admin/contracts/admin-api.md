# Contract: Store Admin

All addresses are below `/api/v1/workspaces/{workspace_id}` and need the signed-in owner. Signed out: 401. Another owner's or an unknown
workspace: 404. Sums are whole numbers in the smallest unit, as everywhere.

## Orders

| Request | Answer |
|---------|--------|
| `GET /orders?page=1&state=new` | `counts` of `new`, `done`, `canceled`; `total` for this choice; `orders`, 25 for each page, newest first. `state` can be left out. |
| `POST /orders/search` with `{"text": "...", "page": 1}` | The same form. Digits, with or without `#`, find that number. Anything else is looked for in names and email addresses, without regard to capital letters. 1 to 9 digits, or a text of 2 to 100 characters. |
| `GET /orders/{number}` | One order with `state`, `revision`, and `state_changed_at` |
| `POST /orders/{number}/state` with `{"state": "done", "revision": 1}` | The changed order |

A text for the search is never treated as a pattern. It is sent in the body, so that it is in no address and no log.

Problems with 409: `order_changed` (it was changed since), `order_canceled` (a canceled order stays canceled), `cannot_cancel` (only a new order can be
canceled).

## Dashboard

`GET /overview?days=7&zone=Africa/Nairobi`. `days` is 7 or 30, and `zone` a time zone that the database knows. Otherwise: 422. `currency` is nothing before the
first order. `sold_out` and `almost_sold_out` count products of which at least one
version is.

```json
{
  "published": true, "currency": "USD", "days": 7,
  "sales": { "now": 12600, "before": 9000 },
  "orders": { "now": 8, "before": 6 },
  "by_day": [{ "day": "2026-12-20", "sales": 0, "orders": 0 }],
  "best_sellers": [{ "product_id": "…", "name": "Morning candle", "pieces": 9, "sales": 9000 }],
  "latest": [{ "number": 17, "state": "new", "total_minor": 1000, "created_at": "…" }],
  "attention": { "new_orders": 3, "sold_out": 1, "almost_sold_out": 2 }
}
```

## Stock

| Request | Answer |
|---------|--------|
| `GET /stock` | Every approved product with its versions, as `lines`, the number of pieces or nothing, and `level`: `not_counted`, `sold_out`, `low`, `enough` |
| `PUT /stock` with `{"product_id": "…", "variant_id": null, "quantity": 10, "seen": 5}` | The same list. `quantity` nothing: stop counting. `seen` is the number that the owner saw. |

Problems: `stock_changed` (409, the number is no longer the one that was seen), 404 for a product or version that this store does not have.

## Customers

| Request | Answer |
|---------|--------|
| `GET /customers?page=1` | `total`, and 25 customers for each page: `order` (the number of their newest order), name, email address, number of orders, sum, last order. Newest first. Also `without_details`: how many orders no longer have a name. |
| `GET /customers/{order}` | The customer who placed this order, with all their orders. 404 when the details are deleted. |
| `POST /customers/{order}/forget` | `{"orders": 3}`: how many orders lost the name and email address |

## For shoppers

No answer changes its form. `availability` and `available` now also depend on the stock. When more is wanted than exists, the existing problem
`not_available` says "Only 2 left." This is the only place where a number is visible (FR-217).

## Steps

`GET /steps` keeps its form and its nine entries. The entry `orders` has the state `waiting` when there are new orders, and its `count` is the number of new
orders. A new entry `stock` follows, with the number of sold-out products as its `count`. `overview` and `customers` need no mark of their own.
