# Contract: Our Own Addresses

Problems have the present form: `code`, `message`, `next_action`, `work_saved`.

## Deleting at once

| Address | Who | What |
|---------|-----|------|
| `GET /workspaces/{id}/deletion/now` | owner | whether it is possible, and if not, why: `open_orders` (with their numbers), `blocked`, `reported`, `not_confirmed`, `address_silent`, `address_new` (with the day), `no_mail` |
| `POST /workspaces/{id}/deletion/now` | owner | `name`, `password`, and `code` if the second step is on. Sends the link. Changes nothing else. At most ***5*** an hour. |
| `POST /auth/links/look` (exists) | everybody with the link | for `delete_store`: the store's name, and how many products, orders, and receipts. Only for the signed-in owner. Others get "Sign in as the owner first" without the store's name. |
| `POST /workspaces/{id}/deletion/now/confirm` | owner, signed in | `key` of the link. Checks everything again, uses the link up, and makes the deletion due. |

New problems: `delete_now_closed` (409, with the reason), `link_over` (410, as today), `not_your_link` (403).

What the page never does: delete by opening the link, or with `GET`.

## Emails of an owner

| Address | Who | What |
|---------|-----|------|
| `GET`, `PUT /workspaces/{id}/emails` | owner, helpers for themselves | `orders`, `stock`, `week`, and whether newsletters are open |
| `POST /mail/stop` | everybody with the key | `key`, `what`. Switches off, and never on. The page `/emails/stop#…` shows one button first. |
| `GET /notes` (exists) | signed in | also `address_silent` |
| `POST /account/address-works` | signed in | takes our mark away, at most once a day |

## Operator

| Address | What |
|---------|------|
| `GET /operator/mail` | the numbers of 30 days by kind, what is left of the day and month, what waits, whether the setting is wrong |
| `POST /operator/newsletters` | allows or stops newsletters of one store, by its address |

The answer of `health/status` gets three more alarms: `mail_setting`, `mail_amount`, `mail_silent` (more than ***5 percent*** bounced on a day with at least 20 emails).

## Shoppers

| Address | What |
|---------|------|
| `/-/logo.png` | the logo as PNG, at the address of the store, and only while it is open |
| `/-/news/<key>` | one page of the store for saying yes and for leaving, in English and Somali, with one button. These pages have no script, so the key is in the address, and is never passed on to another page. |
| the order form | one empty tick more, only if newsletters are on for this store |

## Newsletters of an owner

`GET`, `POST /workspaces/{id}/newsletters`, `POST …/{news}/send`, `GET`, `DELETE /workspaces/{id}/readers`. Without `NEWSLETTERS=on` and the operator's yes: 404. Never for helpers.
