# Contract: Pages

## For the owner of a store (`/api/v1/workspaces/{id}`). Closed for every helper.

| Call | Does |
|------|------|
| `GET /sourcing` | `margin`, `kilo_minor`, `kilo_currency`, `customs`, `currencies`, `rates_day`, and `changes` that are not seen |
| `PUT /sourcing` | The first four, each a number or nothing, with `revision`. 409 `changed_elsewhere`. |
| `PUT /products/{product_id}/costs` | `own_minor`, `own_currency`, `shipping_minor`, `shipping_currency`, `customs`, `other_minor`, `weight_grams`. Nothing means: as for the whole store. |
| `POST /products/{product_id}/look` | Looks now. 409 `looked_today`, `looks_used_up`, or `no_supplier`; 503 `search_unavailable`, and then it does not count as today's. |
| `POST /sourcing/changes/{change_id}/seen` | Also takes the new supplier's price over (data-model.md) |

`GET /products` gets, for the owner only, in `private`: `facts`, `reason`, `looked_at`, and `costs`:

```json
{"piece": 480, "shipping": 120, "customs": null, "other": 0, "known": 600, "complete": false,
 "price_without_tax": 1500, "earned": null, "at_least_lost": null, "first_order": 48000,
 "suggested": 1440, "weight_grams": 300, "weight_from": "marketplace", "rate": "0.149009", "rate_day": "2026-12-29"}
```

`null` means "not known", and never zero. For helpers, `private` has only `photo_url` and `photo_rights_confirmed`, which they need for pictures.

## Selling below cost

These answer 409 `below_cost` with `losses` (`product_id`, `name`, `lost_minor`, `complete`), unless `loss_agreed` is sent with exactly the sum of all `lost_minor` that was read. So nobody agrees to a loss that has grown meanwhile.

`POST /products` · `PATCH /products/{id}` · `POST /catalog/approve` · `PUT /products/{id}/lowered` · `POST /codes` · `PUT /codes/{id}` · `POST /products/table`

A helper who is not the owner gets no amount: 409 `below_cost_for_owner`, "Ask the owner of the store".

## Searching

`GET /product-searches…` gets for each result `facts`. `POST /product-searches` takes `only_verified` and `only_ready`. 1688 says neither, so it is then not asked, which saves money, and `not_searched` names it. Choosing only 1688 with one of them is refused with 422.

## For you (`/api/v1/operator`)

| Call | Does |
|------|------|
| `GET /search-use` | `searches`, `looks`, `looks_a_month`, and the same of last month |
| `PUT /search-use` | `looks_a_month`. 0 switches the looks off. |

## Emails

`supplier_changed`: "Something has changed at your suppliers", at most one a day for each owner, with a link and without any amount. In both languages.
