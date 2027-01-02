# Data Model: Email With Lettr, and Deleting a Store at Once

Migration `0045_mail.py`. It only adds, so the version before can still run (NFR of 006). Every collection has a checked form, as today.

## `messages` (exists)

| Field | New | Rule |
|-------|-----|------|
| `kind` | more kinds | also `new_order`, `new_orders`, `stock`, `week`, `delete_store`, `store_gone`, `gone_for_operator`, `amount_low`, `news_confirm`, `news` |
| `rank` | ✅ | 1, 2, 3, or 4 (newsletters). Messages from before count as 2. |
| `once` | ✅ | optional name, unique. A second one with the same name is not added. |
| `email` | | removed as soon as the message is over |
| `on_store`, `order_id`, `news_id`, `reader_id` | some | numbers only |
| `state` | more | `waiting`, `sent`, `failed`, `unknown` |
| `unclear_since` | ✅ | the first try of which nothing is known (research R3) |
| `reports` | ✅ | list of `delivery`, `bounce`, `spam`, each at most once |
| `over_at` | ✅ | when it is deleted: 3 days after it was asked for while waiting, 30 days after it was sent |

- The rule "deleted 3 days after it was made" is replaced by one on `over_at`. Existing messages get it in the migration.
- Order of sending: `rank`, then `next_at`. Index `(state, rank, next_at)`.

```text
waiting ──▶ sent ──▶ (+ delivery | bounce | spam)
   │ ├────▶ failed     refused, or 3 days are over
   │ └────▶ unknown    nothing known for 23 hours
   └─ stays waiting while the amount is used up, or the setting is wrong
```

## `links` (exists)

| Field | New | Rule |
|-------|-----|------|
| `kind` | also `delete_store` | 60 minutes, once |
| `on_store` | ✅ | only with `delete_store`. A new one ends earlier ones for the **same store**. |
| `message_id` | ✅ | links of the same message do not end each other |

## `users` (exists)

| Field | Rule |
|-------|------|
| `email_changed_at` | date, set when the address changes. For 7 days, no store can be deleted at once. |

## `mail_days` (new, belongs to nobody)

One record for each day and kind. No address, no store.

| Field | Rule |
|-------|------|
| `day`, `kind` | together unique |
| `sent`, `arrived`, `bounced`, `spam`, `failed`, `unknown` | whole numbers from 0 |
| `over_at` | 40 days later, so that a whole month can be counted |

A second small record in the present collection `server`, `_id: "mail"`, holds what Lettr said last: what is left of the hour, day, and month, until when to wait, whether the setting is wrong, and for which day and month the operator was warned.

## `silent_addresses` (new, belongs to nobody)

| Field | Rule |
|-------|------|
| `_id` | fingerprint of the address in small letters. Never the address itself. |
| `reason` | `no_mailbox`, `blocked`, or `refused` |
| `since` | date |
| `asked_again` | date, if the owner said that it works now |
| `over_at` | 180 days later. Then it is tried again. |

## `mail_choices` (new, belongs to a store)

| Field | Rule |
|-------|------|
| `store_id`, `user_id` | together unique |
| `orders`, `stock`, `week` | yes or no. Without a record: yes, yes, no. |
| `stop_key` | random, 32 letters. It can only switch off. |

## `readers` (new, belongs to a store)

| Field | Rule |
|-------|------|
| `email` | the address. Unique in a store. |
| `state` | `asked` or `reads`. Who leaves is deleted at once. |
| `asked_at`, `agreed_at` | dates. `asked` is deleted after 7 days. |
| `words` | the number of the text that they agreed to, and its language |
| `stop_key` | random, 32 letters |

At most ***2,000*** for each store.

## `newsletters` (new, belongs to a store)

| Field | Rule |
|-------|------|
| `subject`, `text` | words only, at most 120 and 3,000 letters |
| `state` | `draft`, `sending`, `sent`, `stopped` |
| `to`, `arrived`, `spam` | whole numbers |
| `sent_at` | at most 4 in 30 days for each store |

## `stores` (exists)

| Field | Rule |
|-------|------|
| `stock_told` | which products were told to be low or sold out |
| `news` | `allowed` or `stopped`, by the operator. Not there: not allowed. |

## With the store, and with the owner

`mail_choices`, `readers`, and `newsletters` are in `STORE_COLLECTIONS`, so the store filter holds, they are deleted with the store, and they are in the owner's download. Deleting an account also deletes its choices in the stores of others.
