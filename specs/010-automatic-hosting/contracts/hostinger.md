# Contract: Hostinger

Base address `https://developers.hostinger.com`, header `Authorization: Bearer <token>`, JSON. 90 requests a minute. `Retry-After` on 429.

**Only these calls exist in the adapter.** None can delete, stop, or recreate a server.

| Ours | Theirs | Repeat it? |
|------|--------|-----------|
| `offers()` | `GET /api/billing/v1/catalog?category=VPS` | Yes |
| `servers()` | `GET /api/vps/v1/virtual-machines` | Yes |
| `server(id)` | `GET /api/vps/v1/virtual-machines/{id}` | Yes |
| `subscriptions()` | `GET /api/billing/v1/subscriptions` | Yes |
| `buy(order)` | `POST /api/vps/v1/virtual-machines` | **Never** |
| `set_up(id, …)` | `POST /api/vps/v1/virtual-machines/{id}/setup` | Only in the state `initial` |
| `renew(subscription)` | `POST /api/billing/v1/subscriptions/{id}/renew` | **Never** |
| `stop_renewing(subscription)` | `DELETE /api/billing/v1/subscriptions/{id}/auto-renewal/disable` | Yes |
| `add_script(name, text)` | `POST /api/vps/v1/post-install-scripts` | After looking for the name |
| `drop_script(id)` | `DELETE /api/vps/v1/post-install-scripts/{id}` | Yes |
| `close_doors(id)` | `POST /api/vps/v1/firewall`, `…/rules`, `…/activate/{id}` | After looking for the name |

## Answers of `buy`

| Answer | Means | We |
|--------|-------|----|
| 200 with `order` and `virtual_machine` | Bought | `bought`, and note `total` |
| 202 with `subscription_id` | Payment is being processed. **Not set up.** | `paying`, and look every minute |
| 401, 422 | Refused | `refused`, and free the money |
| 429 | Not accepted | Wait, and send again: it was not processed |
| 500, no answer, or an answer that we do not understand | **Not known** | Look, never send again |

`order.status` other than `completed`, `pending`, `processing`, `payment_initiated`, `awaiting_payment` counts as refused.

Never written down: the token, the billing address in an answer, and the script's text.
