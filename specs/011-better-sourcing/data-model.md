# Data Model: Better Sourcing

Migration `0042_sourcing.py`. It only adds, so the version before still works. All money is in whole cents.

## New fields of `product_sources` (belongs to a store)

| Field | Rule | What |
|-------|------|------|
| `facts` | optional, exactly the fields below | What the marketplace said about the supplier |
| `facts.verified`, `facts.ready_to_ship` | true or false, or missing | Missing means "not known" |
| `facts.years` | 0 to 100 | |
| `facts.score`, `facts.count` | 0 to 500 (hundredths), 0 or more | Both or none |
| `facts.response`, `facts.on_time` | 0 to 100 | Percent |
| `facts.delivery` | 1 to 100 characters | As the marketplace writes it |
| `facts.at` | date | When it was read |
| `reason` | 1 to 300 characters | Why it was chosen (FR-1005) |
| `weight_grams` | 1 to 1,000,000 | Only from the marketplace |
| `variant_costs` | at most 50: `choices`, `cost_minor` | Of the versions, as far as known |
| `look_at` | date | When it is looked at next. Missing: when it is first due |
| `looked_at` | date | The last clear answer |
| `asked_at` | date | The owner's last "look now" |
| `now_minor` | above 0 | The newest supplier's price. `cost_minor` stays what it was when the owner last agreed. |
| `gone_since` | date | The first 404 |

Migration `0043_looks.py` adds three more:

| Field | Rule | What |
|-------|------|------|
| `title` | 1 to 300 characters | In the marketplace, for R7. Missing for products from before: the first look writes it down. |
| `asking` | true, or missing | The owner waits for a look now |
| `now_variant_costs` | as `variant_costs` | The newest prices of the versions, as far as their names are still the same |

## New collections that belong to a store

They go into `STORE_COLLECTIONS`, the owner's download, and deleting (FR-1021).

**`sourcing`**: one for each store.

| Field | Rule |
|-------|------|
| `margin` | 1 to 90 percent of the price without tax, or missing |
| `kilo_minor`, `kilo_currency` | 0 or more, and one of our currencies. Both or none. **0 means free, missing means not known.** |
| `customs` | 0 to 200 percent, or missing |
| `revision`, `updated_at` | |

**`product_costs`**: what the owner says about one product. It always comes before the marketplace, and no look ever changes it.

| Field | Rule |
|-------|------|
| `product_id` | One record for each product |
| `own_minor`, `own_currency` | For a product without a supplier here. Both or none. |
| `shipping_minor`, `shipping_currency` | For one piece. Both or none. |
| `customs` | 0 to 200 percent |
| `other_minor` | 0 or more, in the store's currency |
| `weight_grams` | 1 to 1,000,000 |

**`source_changes`**: one for each change that the owner should know.

| Field | Rule |
|-------|------|
| `product_id`, `at` | |
| `what` | `dearer`, `loss`, `gone`, `changed` |
| `because` | for `loss`: `supplier` or `money` |
| `before_minor`, `after_minor`, `currency` | for `dearer` |
| `open`, `seen_at`, `told_at` | `open` until it is seen. At most one open one for each product and `what` |

## New collections of Store Builder

| Collection | Fields | How long |
|------------|--------|----------|
| `exchange_rates` | `_id` (the day), `made_at`, `read_at`, `rates` for one US dollar, as text so that no digits are lost | 400 days |
| `search_answers` | `_id` (fingerprint), `found`, `delete_at`. No owner, no store, no words. | 24 hours |
| `search_use` | `_id` (the month), `searches`, `looks` | For good. Only two numbers. |
| `settings` | new field `looks_a_month`, 0 to 1,000,000 | |

## A look, step by step

| Answer | Then |
|--------|------|
| The same product | `looked_at`, `now_minor`, `facts`, and `weight_grams` are new, `gone_since` goes away, and the next look is in 7 days |
| At least 5 percent dearer than `cost_minor` | also `dearer` |
| The owner earns less than nothing, and did not before | also `loss`: because of the money if the supplier's price is the same |
| Not found, for the first time | `gone_since`, and the next look is in 24 hours |
| Not found again, on another day | `gone`, and no more looks until the owner asks |
| Another product (R7) | `changed`, and nothing is compared |
| No answer | Nothing changes. The next look is in 6 hours. |
| An answer that nobody can read | Nothing changes. The next look is in 7 days, because it was paid for. |
| Something that was told before does not hold any more | Its open note goes away |

What a product costs is always counted with `now_minor`. "I have seen it" for `dearer` and `loss` takes it over into `cost_minor`, with which the next looks are compared. For `changed`, it means that the product is right, so its new title counts. After `gone` or `changed`, nothing is looked at before the owner acts. The selling price always stays.
