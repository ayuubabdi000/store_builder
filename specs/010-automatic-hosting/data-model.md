# Data Model: Automatic Hosting

Your list of tables, and where each one is. Existing ones are not made twice.

| You asked for | Here |
|---------------|------|
| subscriptions | `users.plan` (006), with `credit_months` (008) |
| payments | `plan_payments`, `credit_payments`, `checkouts`, `credit_checkouts` |
| store_deployments | `deployments` |
| infrastructure_servers | **`servers`** |
| server_capacity | **`places`** and **`server_looks`** |
| provisioning_jobs | **`server_orders`** |
| infrastructure_costs | **`server_money`** |

Money is in whole US cents. Migration `0039_hosting.py` only adds.

## `servers`

| Field | Rule |
|-------|------|
| `_id` | `main`, or a UUID. For one added by hand it follows from the address, so adding it twice is the same server. |
| `state` | `setting_up` → `testing` → `ready` ⇄ `draining`; `ready` → `lost` → `ready`; → `broken`, `ended` |
| `address` | host and port of the Runner. Missing for `main`. |
| `provider_id`, `subscription_id` | from Hostinger; missing for one added by hand |
| `memory_mb`, `disk_mb`, `cpus` | above 0 |
| `most` | places, 1 to 50 |
| `used` | Changes only together with `places`. Above `most` only if `most` was lowered; then nothing new comes. |
| `paid_until`, `monthly` | end of the paid time, and the later price with taxes |
| `seen_at`, `trouble` | the last answer, and what is wrong: `memory` or `disk` above 80%, or `silent` for more than 5 minutes. On a `broken` new server: `size` (less memory than was said) or `test` (its test page failed). Missing when all is well. |

## `places` — one store on one server

`_id` is the **store's** ID, so a store can never have two. `server_id`, `state` (`kept`, `used`), `kept_until`, `at`. Index: `server_id`. A closed store gives its place back when the next store asks for one.

## `server_looks` — deleted after 30 days

`server_id`, `at`, `memory` and `disk` in percent, `load`, `open` containers. Index: `server_id, at`.

## `server_money` — only added to

| Field | Rule |
|-------|------|
| `key` | **unique**: `in:<payment>`, `reserve:<order>`, `free:<order>`, `spend:<order>:<n>`, `back:<payment>`, `by_hand:<id>` |
| `what` | `in`, `reserved`, `freed`, `spent`, `back`, `by_hand` |
| `amount` | above 0 |
| `turn` | 1, 2, 3 … without a gap, **unique** |
| `free_after`, `reserved_after` | `free_after` can be below 0 only through `back`, or `spent` when a bill was higher than what was reserved. Then nothing can be reserved. |
| `order_id`, `server_id`, `payment_id`, `by`, `why`, `at` | what belongs to it |

`hosting_money`, `hosting_limits`, and `hosting_offers` have one record each. They are apart from `settings`, whose strict rules stay as they are. `hosting_money` holds `free`, `reserved`, `turn`. Every change goes through it, so two requests can never use the same money.

## `server_orders`

```text
found ─▶ waits (for the owner) ─▶ reserved ─▶ sending ─▶ paying ─▶ bought ─▶ setting_up ─▶ testing ─▶ done
             │                        │            │         │                       │
             ▼                        ▼            ▼         ▼                       ▼
           ended                   refused      unclear   unclear              needs_owner
```

| Field | Rule |
|-------|------|
| `state` | see above. **Unique over all open states**: one `buy` at all, and one `renew` for each `server_id`. |
| `item_id`, `data_center_id`, `price`, `needed` | what was agreed. Never changed after `reserved`. |
| `hostname` | `sb-` and 12 letters of the ID, **unique** |
| `known` | servers and subscriptions that were there before sending |
| `subscription_id`, `provider_id`, `total` | what the provider said |
| `tries`, `look_at`, `claimed_until`, `why` | for safe repeating |
| `approved_by`, `approved_at` | the owner's yes, for exactly `needed` |

`kind` is `buy` or `renew`, and `server_id` belongs to a renewal. A renewal goes from `paying` to `done`.

## `waiting_owners`

`_id` is the account. `at`, `paid` (then first in line), `told_at`, and `publish` (`store_id`, `version_id`, `at`): the version that goes online by itself as soon as there is a place. The newest wish counts, and everything is checked once more before.

## `hosting_offers`

`at`, and `offers`: `item_id`, `name`, `price`, `first_price`, `months`, `memory_mb`, `disk_mb`, `cpus`; with `data_centers` and `templates` (`id` and `name`). Written only by the worker, all three together or not at all, every hour, and again after 10 minutes if it failed. Older than 24 hours counts as missing. After 5 failures in a row, the operator reads it as `hosting` on the overview.

## `hosting_limits`

`on`, `share` (1 to 100), `tax` (0 to 50), `highest_price`, `highest_month`, `allowed` (list of `item_id`, `data_center_id`, `template_id`), `most_places`, `grace_days` (0 to 60; missing means 14).

**No default for the first six.** One missing means: nothing can be bought.

## Existing Collections

- `plan_payments`: unchanged. The entry in the book is made in the same transaction as `confirmed`.
- `users.plan.late`: which notes were sent after the end, 7 days and 1 day before the stores go offline. `users.plan.unpaid`: how many full days nobody had paid for, written when the stores go offline. Both begin anew with each payment (migration `0041`).

## Renewals

- 7 days before the end, with the same conditions as a purchase, and one open renewal for each server (`renew:<server>`), beside any purchase. First the money is used that was reserved for later months when the server was bought.
- **The only proof is that the end has moved by at least a day** (`server_orders.ends_at` is the end before). A renewal is never sent again by itself. After 30 minutes without proof it is `unclear`.
- Not renewed: a server without stores that nobody waits for, and one that is `lost`. Whatever stands in the way gives an alarm 10 days before the end.
- A server that was bought by hand has no subscription here, so its owner renews it.

## A lost server

- Silent for 5 minutes: no new stores, and an alarm. For 15 minutes: `lost`, and its stores get places elsewhere, those whose plan began first come first. Again every minute, until all have one.
- A store has one place, and all visits go through the main server, so nobody ever sees two of it.
- It is `ready` again as soon as it answers. What has moved stays where it is.
- The main server is never left, because Store Builder itself runs there.

## The right to buy

All in one change with the reservation (FR-911, FR-913). A need alone buys nothing.

| Answer | When | Then |
|--------|------|------|
| `refused` | `undecided` or `off` · `book_wrong`: the sums do not fit the newest entry · `no_places` · `another_order` · `not_covered` | Nothing is written. A yes changes nothing. |
| `waits` | The money is there, and in the way are only: `price_above` · `month_above` · `not_allowed` · `size_unknown` · `own_money` | An order `waits`, with the reasons as sentences. Nothing is reserved yet. |
| `reserved` | Nothing is in the way, or the owner said yes to exactly `needed` | The money is reserved for this order. |

- **Cost** (`needed`): as many periods as cover 3 months, with the later price and taxes, rounded up. If the first period is dearer, it counts for the first.
- **`highest_price`** is compared for one month. **`highest_month`** is compared with what the provider takes at once, together with what was spent in this calendar month (UTC) and what open orders will still be charged.
- **Money of customers** is what is free, less everything that was added by hand.
- A yes is refused with `changed`, `not_waiting`, or any reason of `refused`.

## When a server is needed, and its steps

A server is **needed** when more owners have paid and wait than there are free places on servers that take stores. Of the operator's list, the offer with the lowest later price for one place and one month is taken. Unknown or missing offers, and those without a place, are left out. Without saved offers from the last 24 hours, nothing begins.

| Step | What is saved | What is asked of the provider |
|------|---------------|-------------------------------|
| `reserved` → `sending` | `known`, `sent_at`, `tries` | reads servers and subscriptions, adds the script |
| `sending` → `bought` | `total`, `provider_id`, `subscription_id`, the entry `spent`, and the server (`setting_up`), all in one change | `buy`, **after** `sending` was saved |
| `bought` → `setting_up` | | its own renewal off, and the firewall |
| → `testing` → `done` | follows the server, which is tested as one added by hand | drops the script |

- The server has the ID of its order. So the secret in the script is known before the server is there.
- **A lost answer** stays `sending`, and is looked for every minute: by our host name, or as the one new subscription. After 30 minutes it is `unclear`, still looked for every 10 minutes, and the operator decides.
- **A payment on its way** is `paying` for up to 24 hours, and then `unclear`. The server is recognized by its subscription, and set up by us.
- A new server that is neither named by us nor belongs to the subscription is never taken.
- Without a bill, the full price goes into the book, with a note that it is a guess.
- **Setting up** is tried 3 times on the same server (`setups`), and a server that is silent for an hour, or too small, is not tried again. Then `needs_owner`. If it works after all, the order is `done` by itself.
- After a refusal nobody asks again for an hour, and after the operator's no for a day (`look_at` of the order that is over).
- `script` says that a script with a secret may lie at the provider. It is taken away once the order is over.
- Just before sending, the price is asked for once more. If the cost would be above `needed`, the order is `ended`, its money is free, and the new prices are saved for the next one.
- The places are counted anew before a need is seen, so a closed store never costs a server.
- Switched off before sending: the order is `ended`, and its money is free. After buying, the server is still finished, because it is paid.
- What is left of `needed` stays `held` for the next months of this server.

## Room for one more owner

| `room` | When | Plans that are offered |
|--------|------|------------------------|
| `free` | More places are free than owners who have paid wait for. Also for everybody who needs none: a store that has its place, a plan that runs, or one that is late. | all |
| `upfront` | None is free, and one payment for 3, 4, 5, or 6 months would cover what customers' money lacks for the best allowed server | only those that cover it, in USD |
| `none` | Neither. Also while a server is being bought, because its places are for those who wait. | none |

- **Only while a provider is connected.** With `HOSTING_PROVIDER=off`, the page may say `none`, and plans are sold as before (NFR-905).
- What needs the operator's yes counts as not possible, so nobody pays for a promise that depends on it. That includes money that was added by hand.
- The places are counted anew first. It is looked at again when somebody pays, and once more when the payment is confirmed. Whoever finds no place then is on the list as `paid`, and so a server is needed.
- A place ends the waiting, and so does deleting the account. Those who only want to know are told once.
