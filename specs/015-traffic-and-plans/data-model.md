# Data Model: Traffic and Plans

Migration `0046_traffic.py`. It only adds. A version from before can go on working with the same data.

## Changed

| Collection | Field | Rule |
|------------|-------|------|
| `plans`, and what somebody has paid for | `reserved` | Whole number from 0 to `limits.online`. Missing means 0. How many stores get reserved power. |
| `places` | `size` | Whole number, at least 1. Missing means 1. How many places the store takes, one for each copy. |
| `places` | `moving` | Missing, or `{server_id, size, until}`. Counts on the new server too until it is done. |
| `servers` | `used` | Now the **sum of sizes**, also of places that move. Before it was their number. |
| `servers` | `only_for` | Missing, or the one store that may be there. |
| `stores` | `reserved_at` | When the owner gave this store the reserved power. Missing means shared. It stays for a day at least, and also when the plan ends, so that it is the same store when the plan begins again. |
| `stores` | `told_busy` | When its owner last read that reserved power would help |
| `servers` | `told_busy`, `told_full` | When the operator read that it is too full, and that no other one has room. Gone once it is calm. |
| `users` | `plan.before.reserved` | Reserved power of an earlier plan that is still paid |
| `users` | `asked_power`, `power_changed` | When somebody wanted reserved power that was not there, and when they last chose a store |

**Going back to the version before**: it counts places and not sizes. It would then think that there is more room than there is. So before going back, reserved power is switched off on the operator's page. The guide says so, and the migration test checks that nothing else breaks.

## New

### `traffic_settings` (one record)
| Field | Rule |
|-------|------|
| `copies` | Whole number from 2 to 8. **Missing until the operator chooses it**, and then nothing reserved can be sold. |
| `changed_at` | Time |

### `store_loads`
| Field | Rule |
|-------|------|
| `store_id`, `minute` | Key together |
| `pages`, `kept`, `made_ms`, `waited` | Whole numbers: pages shown, how many came from copies, time for making them, and how often somebody waited |
| `at` | Deleted after 7 days |

Only sums. Nothing about a person.

### `server_requests`
| Field | Rule |
|-------|------|
| `store_id` | At most one that is open for a store |
| `state` | `asked`, `offered`, `paid`, `given`, `refused`, `ended` |
| `price_minor`, `currency`, `months` | Set by the operator with `offered` |
| `server_id` | Set with `given` |
| `reference` | The number of the payment, as the owner has typed it |
| `payment_id` | Set once the operator has seen the money |
| `until`, `told_end` | Until when it is paid, and when the owner was told that it ends |
| `open` | The store, until the request is over. So there is at most one. |

`asked → offered → paid → given → ended`. `refused` from `asked` or `offered`. Only `paid` can become `given`.

## Rules That the Database Keeps

- `used` never goes above `most`: the change asks for `used + size <= most` in the same step.
- A server with `only_for` takes only this store.
- What was sold as reserved power and is not used yet stays free. A new store of somebody else cannot take it.
- The number of stores of an account with `reserved_at` is at most `reserved` of its plan, checked in the same change.
