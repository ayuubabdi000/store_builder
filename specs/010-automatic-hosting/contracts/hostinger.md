# Contract: Hostinger

Base address `https://developers.hostinger.com`, header `Authorization: Bearer <token>`, JSON. 90 requests a minute. `Retry-After` on 429.

**Only these calls exist in the adapter.** None can delete, stop, or recreate a server.

| Ours | Theirs | Repeat it? |
|------|--------|-----------|
| `offers()` | `GET /api/billing/v1/catalog?category=VPS` | Yes |
| `data_centers()`, `templates()` | `GET /api/vps/v1/data-centers`, `…/templates` | Yes |
| `servers()` | `GET /api/vps/v1/virtual-machines` | Yes |
| `server(id)` | `GET /api/vps/v1/virtual-machines/{id}` | Yes |
| `subscriptions()` | `GET /api/billing/v1/subscriptions` | Yes |
| `buy(order)` | `POST /api/vps/v1/virtual-machines` | **Never** |
| `set_up(id, …)` | `POST /api/vps/v1/virtual-machines/{id}/setup` | Only in the state `initial` |
| `renew(subscription)` | `POST /api/billing/v1/subscriptions/{id}/renew` | **Never** |
| `stop_renewing(subscription)` | `DELETE /api/billing/v1/subscriptions/{id}/auto-renewal/disable` | Yes |
| `add_script(name, text)` | `GET` (every page), then `POST /api/vps/v1/post-install-scripts` | Yes: it looks for the name first |
| `drop_script(name)` | `GET` (every page), then `DELETE /api/vps/v1/post-install-scripts/{id}` | Yes |
| `close_doors(id, main)` | `GET` (every page) and `POST /api/vps/v1/firewall`, `…/rules`, `…/activate/{id}` | Yes: it looks for the name first. The rule comes before `activate`, because a later one would need another step. |

## Answers of `buy`

| Answer | Means | We |
|--------|-------|----|
| 200 with `order` and `virtual_machine` | Bought | `bought`, and note `total` |
| 202 with `subscription_id` | Payment is being processed. **Not set up.** | `paying`, and look every minute |
| 401, 422 | Refused | `refused`, and free the money |
| 429 | Not accepted | Wait, and send again: it was not processed |
| 500, no answer, or an answer that we do not understand | **Not known** | Look, never send again |

`order.status` other than `completed`, `pending`, `processing`, `payment_initiated`, `awaiting_payment` counts as refused.

## What we send

- `item_id`, and in `setup`: template, place, host name, script, **`enable_backups: false`** (weekly backups are on if nothing is said, and a store's server keeps nothing), and `install_monarx: false`.
- No password (Hostinger then makes one that nobody sees), no coupon, and no `payment_method_id` (the owner's usual one is used).

## Mistakes, for the caller

| Ours | Means |
|------|-------|
| `ProviderAway(after)` | Nothing was done. It may be asked again after so many seconds (60 if a 429 names none, at most 300). |
| `ProviderRefused` | A clear no |
| `Unclear` | Only from `buy` and `renew`: money may have been spent. Look, never send again. |

A server that cannot be read makes the whole list `ProviderAway`. Left out, it would look as if it had not been bought.

Never written down: the token, the billing address in an answer, and the script's text.
