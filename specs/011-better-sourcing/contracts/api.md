# Contract: Pages

## For the owner of a store (`/api/v1/workspaces/{id}`). Closed for every helper.

| Call | Does |
|------|------|
| `GET /sourcing` | `margin`, `kilo_minor`, `kilo_currency`, `customs`, `currencies`, `revision`, and `rates_day` |
| `PUT /sourcing` | The first four, each a number or nothing, with `revision`. 409 `changed_elsewhere`. |
| `PUT /products/{product_id}/costs` | `own_minor`, `own_currency`, `shipping_minor`, `shipping_currency`, `customs`, `other_minor`, `weight_grams`. Nothing means: as for the whole store. |
| `POST /products/{product_id}/look` | Asks for a look now, and answers 202 with all products. Only the worker reaches the marketplace, so the page waits while `looking` is true. 409 `looked_today`, `looks_used_up`, `no_supplier`, or `no_plan`. Without an answer of the marketplace, it does not count as today's. |
| `POST /sourcing/changes/{change_id}/seen` | Also takes the new supplier's price over (data-model.md) |

`GET /products` gets, for the owner only, in `private`: `facts`, `reason`, and `looked_at`. Beside it is `costs`, because a product without a supplier can have costs too. For helpers, it is `null`. `given` is what the owner said about this product:

```json
{"piece": 480, "shipping": 120, "customs": null, "other": 0, "known": 600, "complete": false,
 "price_without_tax": 1500, "earned": null, "at_least_lost": null, "first_order": 48000,
 "suggested": 1440, "weight_grams": 300, "weight_from": "marketplace", "rate": "0.149009", "rate_day": "2026-12-29", "price": 1500, "given": {"own_minor": null}}
```

`costs` also has `changes` that are not seen (`id`, `what`, `because`, `before_minor`, `after_minor`, `currency`, `at`), `looked_at`, `gone_since`, `looking`, and `can_look`. `GET /notes` has `suppliers`: how many changes each store of this owner has.

`null` means "not known", and never zero. For helpers, `private` has only `photo_url` and `photo_rights_confirmed`, which they need for pictures.

## Selling below cost

These answer 409 `below_cost` with `losses` (`product_id`, `name`, `currency`, `lost_minor`, `pieces`, `complete`, `rate_day`), unless `loss_agreed` is sent with exactly the sum of all `lost_minor` that was read. So nobody agrees to a loss that has grown meanwhile.

`PATCH /products/{id}` · `POST /catalog/approve` · `PUT /products/{id}/lowered` · `POST /codes` · `PUT /codes/{id}` · `POST /products/table`

- `POST /products` does not ask, because nobody knows yet what a new product costs. Approving it asks.
- Saving a product asks only if its price, its versions, or its tax changed. A product with a loss that the owner has agreed to can get a new text without being asked again.
- A discount that begins later counts at once. `pieces` is above 1 only for a code that takes a sum off an order of at least so much. The loss is then that of the whole order.
- A table asks about products that are there already. `loss_agreed` is in its address, because its body is the file.

A helper who is not the owner gets no amount: 409 `below_cost_for_owner`, "Ask the owner of the store".

## Searching

`GET /product-searches…` gets for each result `facts`. `POST /product-searches` takes `only_verified` and `only_ready`. 1688 says neither, so it is then not asked, which saves money, and `not_searched` names it. Choosing only 1688 with one of them is refused with 422.

## For you (`/api/v1/operator`)

| Call | Does |
|------|------|
| `GET /search-use` | `now` and `before` (last month), each with `month`, `searches`, `looks`, and `looks_a_month` |
| `PUT /search-use` | `looks_a_month`. 0 switches the looks off. |

## Emails

`supplier_changed`: "Something has changed at your suppliers", at most one a day for each owner, with a link and without any amount. In both languages.
