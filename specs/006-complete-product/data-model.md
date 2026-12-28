# Data Model: Release 1

Everything here is new, and only adds to what is there. Old records stay valid.

## Rule (`rules`, belongs to nobody's store)

| Field | Rule |
|-------|------|
| `name` | English and Somali, 1 to 80 letters |
| `text` | What it means, in both languages, 1 to 500 letters. Public. |
| `clear` | 0 to 100 words or phrases that refuse at once. Not public. |
| `unclear` | 0 to 100 words or phrases that ask a person. Not public. |
| `except` | 0 to 100 phrases that are harmless |
| `on`, `changed_at` | |

The words are not public, because the list would show how to walk around it.

## Question for a person (`reviews`)

| Field | Rule |
|-------|------|
| `on_store`, `account_id` | Not `store_id`, because it is the operator's to see |
| `about` | `brief`, `product`, or `store` |
| `product_id` | Only for a product |
| `rule_id` | |
| `found` | The words that were found with up to 60 letters around them. Never the whole text. |
| `by` | `word`, `agent`, `objection`, or `new_rule` |
| `state` | `waiting` → `allowed` or `refused` |
| `objection` | 0 to 500 letters from the owner |
| `answer` | 0 to 500 letters from the operator, required for `refused` |
| `at`, `decided_at` | |

At most one waiting question for each store, rule, and subject. `allowed` holds for this store and rule, until the rule changes.

## Product (`products`, new field)

`held`: the rule that keeps it from shoppers. Missing means free. It is not a new `status`, so that nothing else has to learn it.

## Small photo (`image_sizes`, belongs to a store)

`image_id`, `width` (160, 400, 800, 1200), `data`, `created_at`. One for each picture and width. Goes with its picture and its store.

## Account (`users`, new field)

`second_step`: `number` (random, 16 bytes), `on_since`, `spare` (fingerprints of the codes that are left, at most 8), `last_step` (so that a code works once). Missing means off.

## Session (`sessions`, new fields)

`about` (1 to 60 letters, such as "Chrome on Android"), and `seen_on` (a day). Changed at most once a day.

## Events and records

`rule.refused` (rule and subject), `product.held`, `product.freed`. In the operator's record: `rule_changed`, `review_decided`, `second_step_removed`.

## Deletion and download

`image_sizes` is a store collection. `reviews` go with the store, and the owner's download has their objections and the answers. The download names since when the second step is on, and never the number or the codes.
