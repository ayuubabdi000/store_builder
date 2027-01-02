# Data Model: I Already Sell

Migration `0044_own_things.py`. It only adds, so the version before still works.

## New fields of `stores`

| Field | Rule | What |
|-------|------|------|
| `way` | `own` or `idea`. Missing means `idea`. | FR-1101. It can change until the store has a version. |
| `look` | `strong`, `soft`, `calm`, or missing | FR-1125. Missing is today's standard design. |
| `photos_allowed` | `at`, `user_id` | FR-1115: the owner may use what they bring in |
| `photos_to_ai` | date, null, or missing | FR-1116: the owner has read that photos go to an outside AI service, and wants it |

A whole idea in the brief is never written over by the few words of "What do you sell?". Then the brand holds those words.

The step where the owner continues is worked out from what is there, and not kept.

## `store_images`

| Field | Rule | What |
|-------|------|------|
| `kind` | also `logo` | At most one in use, as for the others |
| `job_id` | now optional | Own photos have no job |
| `own` | true, or missing | Brought in by the owner or a helper. AI pictures never have it. |
| `added_by` | a person | Only with `own` |
| `fingerprint` | 32 bytes | Of the file as it came. For the same photo twice in one store. |
| `colors` | at most 3 colors | Only for a logo, found by fixed rules |
| `tone` | `light`, `dark`, or `mixed` | Only for a logo: whether it could be lost on a light or a dark page |

A photo of a draft is `kept`, not `current`, and has the draft's number as `product_id`. The first photo becomes `current` when the draft becomes a product.

## New collection `photo_drafts` (belongs to a store)

| Field | Rule | What |
|-------|------|------|
| `_id` | | Also the number of the later product |
| `position` | from 1 | The order in which photos were chosen |
| `photos` | 1 or more pictures, each once. At first 5, and since 2027-01-01 as many as the store can hold (1,000) | The first is the main one |
| `name` | at most 120, or missing | |
| `description` | at most 2,000, or missing | |
| `category` | at most 60, or missing | |
| `price_minor` | above 0, or missing | **Never written by the AI** |
| `options` | as for products | Only after "It has sizes or colors" |
| `suggested` | some of `name`, `description`, `category` | Still as the AI wrote them |
| `looked` | `done`, `unclear`, `failed`, or missing | What came of the suggestion |
| `revision`, `created_at`, `updated_at` | | A newer change is never written over |

Rules:

- A suggestion is saved only into fields that are empty at that moment, in the same change that checks it.
- Typing into a field takes it out of `suggested`.
- A draft is **complete** with a name and a price.
- Together, drafts and products are at most 100.

```text
photo ─▶ draft ─▶ complete ─▶ product (waiting) ─▶ approved, as today
           │ ▲
           └─┴ put together, take apart
```

## `STORE_COLLECTIONS`, download, and deleting

`photo_drafts` is added to all three (FR-1128). Logos and photos are in `store_images`, which is there already.

## Settings of a store version

Two optional parts, which are left out completely when they are empty:

- `logo`: `id`, `width`, `height`, and `plate` (yes or no). The plate has the color of the text, which is always the opposite of the background.
- `look`: `strong`, `soft`, or `calm`

## Credits

| Work | Price | Without a plan |
|------|-------|----------------|
| `suggest_from_photos` | 1 for each 5 photos begun. Held before, and charged for what arrived. | No |
| `make_own_store` | Free, no AI | Yes |
| Photos, logo, putting together | Free, and no job | Yes |
