# Contract: Pages

All under `/api/v1/workspaces/{id}`, unless it says something else. **H** means that helpers for products may use it too. Everything else is only for the owner.

## The way

| Call | Does |
|------|------|
| `POST /workspaces` | Also takes `way`: `own` or `idea`. Without it: `idea`. |
| `GET /own` | `way`, `next` (`business`, `products`, `selling`, or `look`), the business, the logo with its colors, other colors to choose from, `look`, `photos_allowed`, `photos_to_ai`, and `needs_plan`. `GET /photo-drafts` also has `can_suggest` and `to_look_at`. |
| `PUT /own/way` | Changes the way. Nothing that was entered changes. 409 `store_exists` once there is a version, and `job_running` while there is work. |
| `PUT /own/business` | `name`, `what`, `phone`, `whatsapp`, `country`, `currency`, `color`. Saves the brief, the contact, and the brand, and approves the brand, because all words are the owner's. 422 names each wrong field. 409 `other_way` in a store that began with an idea. |
| `PUT /own/look` | One of the three |

## Photos

| Call | Does |
|------|------|
| `POST /own/photos-allowed` | The owner's word for this store (FR-1115) |
| `PUT /own/photos-to-ai` | Yes or no (FR-1116) |
| `POST /photo-drafts?id=&at=` **H** | The body is one photo, and `at` is its place among all that were chosen. Answers with its draft. |
| `GET /photo-drafts` **H** | All drafts, with what is missing, and how many places are left |
| `PATCH /photo-drafts/{draft}` **H** | Name, text, category, price, options, with `revision` |
| `POST /photo-drafts/price` **H** | One price, only for drafts without one |
| `POST /photo-drafts/join` **H** | Puts drafts together into the first one. Its words stay, and empty ones are taken from the others. |
| `POST /photo-drafts/{draft}/split` **H** | One photo becomes a draft again |
| `DELETE /photo-drafts/{draft}` **H** | With its photos |
| `POST /photo-drafts/suggest` | Starts the AI, with the number of `photos` and the price that were shown. 409 `seeing_off`, `photos_not_shared`, or `draft_changed` if the number is another one by now. |
| `POST /photo-drafts/finish` **H** | Turns all drafts into products that wait. 409 `drafts_incomplete` says how many. Then today's `POST /catalog/approve` follows. |
| `POST /products/{product}/photos?id=` **H** | The body is one photo. The first one replaces the placeholder. |

Which photo comes first and in which order uses today's `POST /images/{id}/keep` and `PUT /images/more/{product}`.

Refusals for photos, each with one sentence that says what to do: `photos_not_allowed` (helpers read "Ask the owner"), `photo_unusable` with the reason, `photo_there_already`, `too_many_photos`, `too_many_images`, `too_many_products`, `uploads_used_up`.

## Logo

| Call | Does |
|------|------|
| `GET /logo` | The logo with its colors, or nothing |
| `PUT /logo` | The body is the picture. Answers with the logo and up to 3 colors. |
| `DELETE /logo` | The name is shown again with the next version |

## The store

`POST /jobs` with `make_own_store` makes the first version, and every newer one, by fixed rules. 409 `not_approved` and `store_up_to_date` as today, and `other_way` in a store that began with an idea. Previewing and publishing stay as they are.

`GET /store` also has `way` and `look`.

## What changes in present answers

- `GET /images`: each picture has `own`.
- `GET /products`: each product has `number`, its number from a table, so that photos can find it by the name of their file.
- `GET /steps`: for `own`, also `selling`. The menu shows four steps in place of brief, plan, and brand.
- `POST /images/missing` and pictures made with a store: products with an own photo have a picture already, so they are left out as today.

## The AI that sees photos

One small interface, `look(photo, categories) → name, description, category, clear`, with three kinds in `SEEING_MODEL_PROVIDER`:

| Value | Does |
|-------|------|
| `off` (used if nothing is set) | Everything works, without suggestions |
| `stand_in` | Invented answers for tests. Refused on a real website. |
| `cloudflare` | Uses `IMAGE_MODEL_ACCOUNT` and `IMAGE_MODEL_TOKEN`, which are there already |
