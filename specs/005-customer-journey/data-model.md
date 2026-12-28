# Data Model: The Customer Journey

Money is a whole number in the smallest unit of the store's currency. Times are in UTC. Migration `0019_customer_journey` only adds fields and rules. Old records stay valid.

## Product (`products`, new field)

| Field | Rule |
|-------|------|
| `pictures` | 0 to 4 more pictures, in the owner's order. Each: `ref` (a kept picture of this product, but not the first one), `alt` (1 to 200) |

A product keeps its earlier pictures already, so no new kind of picture is needed. They count toward the 200 of a store. The public product gets `pictures` too.

## Settings of a store (`store_configs.settings`, new fields)

| Field | Rule |
|-------|------|
| `language` | `en` or `so`. Missing means `en`. |
| `listed` | Search engines may list the store. Missing means no. Only used in a real store. |
| `real` | This version is made for real orders, and has the other notice. Missing means no. |

The owner's choice is kept in `stores.language` and `stores.listed`. Each new version copies it into its settings, together with the notice in that language. The usual
menu words for Home, Shop all, and About change with it. Words that somebody chose freely stay.

## Ways to sell (`selling`, new, one for each store)

| Field | Rule |
|-------|------|
| `store_id` | Required, unique |
| `methods` | 0 to 10. Each: `id`, `kind` (`mobile`, `bank`, `cash`), `service` (1 to 60, not for cash), `number` (4 to 40, not for cash), `name` (2 to 80, not for cash), `highest_minor` (cash only, or empty), `on` |
| `areas` | 0 to 20. Each: `id`, `name` (1 to 60, different in one store), `price_minor` (0 or more), `time` (0 to 60, such as "1 to 2 days") |
| `collect` | `on`, `place` (0 to 200), `time` (0 to 60) |
| `returns` | 0 to 2,000 letters |
| `return_days` | 0 to 60 days for returning without a reason. 14 at the start. |
| `pay_hours` | 6 to 168. 48 at the start. |
| `revision` | Goes up with each change |

## Permission (`stores.real`, new)

| Field | Rule |
|-------|------|
| `state` | `asked`, `given`, `refused`, or `stopped`. Missing means test orders. |
| `reason` | 1 to 500 letters, for `refused` and `stopped` |
| `asked_at`, `decided_at` | Times |

Owner: missing, `refused`, or `stopped` → `asked`. The owner can also end it (the field is empty then). Operator: `asked` → `given` or `refused`, and `given` → `stopped`.

**A store takes real orders when**: `real.state` is `given`, the version online has the notice for real orders, and the ways to sell are complete.

## Order (`orders`, new fields)

| Field | Rule |
|-------|------|
| `is_test` | Now also `false` |
| `step` | Real orders only: `to_pay`, `to_check`, `to_deliver`, `on_the_way`, `ready`, `delivered`, `canceled` |
| `steps` | 1 to 50. Each: `step`, `at`, `by` (`shopper`, `owner`, `time`), `note` (0 to 200). Only added to. |
| `customer_phone` | + and 7 to 15 digits, or empty |
| `customer_address` | 0 to 300 letters, or empty |
| `customer_email` | May be empty from the start |
| `language` | `en` or `so`, for messages |
| `delivery` | `kind` (`area`, `collect`), `name`, `price_minor`, `time`. A copy. |
| `payment` | `kind`, `service`, `number`, `name` as a copy, `reference` (4 to 40, or empty), `reported_at`, `arrived_minor`, `confirmed_at`, `to_return_minor`, `returned_at`, `returned_note` (0 to 200) |
| `goods_minor` | Sum of the products. `total_minor` is this and the delivery. |
| `pay_until` | Only in `to_pay` |
| `ended_at` | Set with `delivered` and `canceled` |
| `details_until` | Placed + 180 days, then ended + 30 days, and at least 30 days after the last request was finished |
| `requests` | 0 to 5, see below |
| `answer` | `good` (yes or no), `text` (0 to 500), `at`. Once, after `delivered`. |

`state` follows from `step`: `delivered` is `done`, `canceled` is `canceled`, everything else is `new`.

### Request for help (`orders.requests`)

| Field | Rule |
|-------|------|
| `id`, `at` | |
| `reason` | `not_arrived`, `damaged`, `wrong`, `not_wanted` |
| `items` | 1 to 100 lines of the order, each with a quantity |
| `text` | 0 to 500 |
| `state` | `asked` → `accepted` or `refused`, and `accepted` → `finished` |
| `way` | `money` or `replace`, for `accepted` |
| `reply` | 0 to 500, required for `refused` |
| `money_minor` | For `money`: up to the sum of the lines and the delivery. Goes to `to_return_minor`. |
| `back_to_stock` | Yes or no, with `finished` |
| `answered_at`, `finished_at` | Times |

`not_arrived` is offered from `on_the_way` on, once the promised time has passed, and until 30 days after `delivered`. `damaged` and `wrong`: until 30 days after `delivered`. `not_wanted`: until `return_days` after
`delivered`. Only one request may be open.

### Steps

| From | To | Who | With it |
|------|----|-----|---------|
| - | `to_pay` | Shopper | Takes the pieces. Sets `pay_until`. |
| - | `to_deliver` | Shopper, with cash | Takes the pieces |
| `to_pay`, `to_check` | `to_check` | Shopper | `reference`. Removes `pay_until`. |
| `to_pay`, `to_check` | `to_deliver` | Owner | `arrived_minor`, `confirmed_at` |
| `to_check` | `to_pay` | Owner | A new `pay_until` |
| `to_pay` | `canceled` | Shopper, owner, time | Returns the pieces |
| `to_check` | `canceled` | Owner | Returns the pieces |
| `to_deliver` | `on_the_way` (area), `ready` (collect) | Owner | - |
| `to_deliver`, `on_the_way`, `ready` | `delivered` | Owner | With cash: `arrived_minor`, `confirmed_at`, only after a yes. After a no it is delivered and not paid. |
| `to_deliver`, `on_the_way`, `ready` | `canceled` | Owner | Returns the pieces. Paid money goes to `to_return_minor`. |
| `canceled` by time | `to_deliver` | Owner | Takes the pieces again, or is refused |

One step back, by the owner: `delivered`, `on_the_way`, and `ready` to the step before. Every change needs the `revision` that was seen.
A shopper can correct the payment number until there are 20 steps, and the owner can go back until there are 40, so that the 50 are never reached before the end.
An order that ended by itself cannot come back once its details are deleted.

**Money**: paid is `confirmed_at`. Missing is `total_minor` - `arrived_minor`, if above zero. Extra is the opposite, and goes to `to_return_minor`.

**Sales** of a store: real orders with `confirmed_at` that are not canceled. While a store never had a real order, tests are shown as today, with the word "test".

**One customer**: the same `customer_phone`, or for tests the same `customer_email`.

## Indexes

`orders`: `store_id, step, number`, and `pay_until` (only where it exists), and `store_id, payment.reference` (only where it exists). `stores`: `real.state` (only where it
exists). `selling`: `store_id`, unique.

## Added while building

- `orders.return_days`: a copy of the owner's days for returns. A later change does not shorten what a shopper read before ordering.
- `payment.returned_minor`: everything that was ever sent back for this order, so that nothing goes back twice.
- While a request is open, the order cannot be canceled, a delivered one cannot go a step back, and the details stay. After its end they are deleted 30 days later.
- "It did not arrive" is offered for a delivery on the way after the time that the owner wrote for the area. The biggest number and its unit count, such as 2 days in "1 to 2 days". Without a number it is 1 day.

## Messages and reports

`messages` can have `order_id`, `on_store`, and `step` instead of an address. The address and the private link are read from the order when it is sent, so neither is kept a second time.
Nobody gets a message once the details are deleted, and one address gets at most 50 a day. Without an email service, the worker drops them.

`reports` can have `order_number`.

## Events

`selling.changed` (which part, never a number), `real.asked`, `real.decided`, `order.step` (number, before, after, by), `order.request` (number, before, after). No personal detail in any of them.

## Deletion and download

`selling` is a store collection, so it goes with the store. Deleting a shopper's details also empties `customer_phone`, `customer_address`, and `payment.reference`, and
the notes of all steps and of money that went back, and the texts of requests and of the answer. The download has all new fields.
