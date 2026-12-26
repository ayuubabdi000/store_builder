# Data Model: Store Admin

One migration: `0012_store_admin.py`. It can run while the earlier program is still working, and can run twice.

## Order (changed)

All fields of today stay as they are. New fields are optional in the database, because older orders do not have them.

| Field | Values | Missing means |
|-------|--------|---------------|
| `state` | `new`, `done`, `canceled` | `new` |
| `revision` | A whole number from 1, one higher after each change | 1 |
| `state_changed_at` | A time | Never changed |
| `stock_taken` | Up to 100 entries of `product_id`, `variant_id` or nothing, and `quantity` from 1 to 20 | Nothing was taken |

### Changes of state

| From | To | Condition | Also happens |
|------|----|-----------|--------------|
| `new` | `done` | The owner saw this revision | Event `order.changed` |
| `done` | `new` | The same | The same |
| `new` | `canceled` | The same, and the owner confirmed | The pieces in `stock_taken` go back, in the same transaction |
| Anything else | | | Refused with 409 |

## Stock (new collection `stock`)

| Field | Values |
|-------|--------|
| `_id`, `store_id` | As everywhere |
| `product_id` | A product of this store |
| `variant_id` | One of its versions, or nothing if the product has none |
| `quantity` | A whole number from 0 to 99,999. The database refuses less than 0. |
| `updated_at` | A time |

Only one record can exist for the same store, product, and version. **No record means: not counted.**

A record is ignored, and deleted at the next change of the stock page, when its product was removed, or no longer has that version.

### Available to shoppers

A product or version is available when today's rules allow it **and** it is not counted, or has at least as many pieces as wanted. In
lists and on product pages, one piece is enough. In a cart, the wanted number counts.

A product with versions is available as long as one version is.

## Calculated, never saved

**Dashboard** for 7 or 30 days, in the owner's time zone. The last day is today.

| Value | Rule |
|-------|------|
| Sales, orders | All orders of these days that are not canceled |
| Difference | Compared with the same number of days before, in percent. Nothing, if there were none before. |
| Days | One sum and one count for each day, also for days with none |
| Best sellers | Up to 5, by pieces, then by sum. Grouped by product, with the name of the newest order. |
| Latest orders | 5, of any state |
| Needs attention | Number of new orders, of sold-out, and of almost sold-out products (1 to 3 pieces) |

**Customer**: all orders of this store with the same email address that is still known. The name is that of the newest order. Canceled
orders are listed, but do not count for the sum.

## Events

`order.changed` with the order's number and both states. `stock.changed` with the product's ID and both numbers. `customer.forgotten` with
the number of orders. None of them holds a name or an email address.

## Indexes

| Collection | Fields | For |
|------------|--------|-----|
| `orders` | `store_id`, `state`, `number` | Tabs and counts |
| `orders` | `store_id`, `created_at` | Dashboard |
| `orders` | `store_id`, `customer_email`, only where known | Customers |
| `stock` | `store_id`, `product_id`, `variant_id`, unique | One number for each |

## Keeping and deleting

Names and email addresses are deleted after 30 days as today, or earlier by the owner (FR-219). They can stay in the nightly copies of
the database for up to two more weeks, which is a known limit of the project. The page says so before the owner confirms.
