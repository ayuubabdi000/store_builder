# Data Model: Workspace Redesign

No collection, field, or record changes. Two things are calculated or kept outside the database.

## Step

Calculated for one store each time it is asked for. Never saved.

| Field | Values |
|-------|--------|
| `id` | `brief`, `plan`, `brand`, `products`, `pictures`, `store`, `change`, `publish`, `orders`, always in this order |
| `state` | `done`, `waiting` (the owner has something to do), `open` (possible, and nothing is needed), `locked` (not possible yet) |
| `count` | A number that belongs to the step, or nothing |

### Rules

The first matching column wins, from left to right.

| Step | `locked` | `waiting` | `done` | `open` | `count` |
|------|----------|-----------|--------|--------|---------|
| Brief | Never | Not submitted | Submitted | | |
| Plan | Brief not submitted, and no plan exists | No confirmed plan | Confirmed | | |
| Brand | Plan not confirmed, and no brand exists | The newest brand is not approved | Approved | | |
| Products | Plan not confirmed, and no products exist | Some are not approved, or need an answer | All approved | | Answers that are missing |
| Pictures | No brand exists | A draft waits for a decision | | Otherwise | Drafts |
| Your store | Not created, and the brand or the products are not approved | Not created, or an update is offered | Created and up to date | | |
| Change the look | Store not created | A change is ready to look at | | Otherwise | Ready changes |
| Publish | Store not created | The newest version is not online | It is online | | |
| Test orders | Never published | | | Otherwise | Orders |

A change that was made for an earlier version can no longer be accepted, so it does not count as ready.

A step can go back from `done` to `waiting`, for example when an approved brand is edited. This is the same moment at which its page
asks for a new approval.

## Light or dark

| Where | Value |
|-------|-------|
| Cookie `theme`, one year, for the whole workspace, readable by its own pages only | `light` or `dark`. Anything else counts as not chosen. |

It contains nothing about the person, and signing out does not remove it (FR-115).
