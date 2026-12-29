# Contract: Pages

## For you (`/api/v1/operator`, with the second proof as today)

| Call | Does |
|------|------|
| `GET /servers` | `servers` (the main one first; places, use, state, trouble, cost, paid time), `money` (`came_in`, `spent`, `given_back`, `reserved`, `free`), `costs` (`each_month`, `this_month`), `orders` (those that are not over, then the newest 50), `waiting` (who paid first), `unpaid` (`email` and full `days` online after the end), limits, and entries (`can_give_back`). Never which stores are on a server, and no secret. |
| `PUT /servers/limits` | `share`, `tax`, `highest_price`, `highest_month`, `allowed`, `most_places`, `grace_days` |
| `PUT /servers/switch` | `{"on": true}`. Refused while a limit is missing. |
| `POST /servers/orders/{id}/approve` | `{"needed": 5397}`: exactly the amount that was read. 409 `order_changed`, `not_covered`, `buying_off`, `decisions_missing`, or `book_wrong`. |
| `POST /servers/orders/{id}/end` | Ends an order that waits ("no", and nobody asks again for a day), or an unclear one ("nothing was bought") |
| `POST /servers/orders/{id}/found` | `{"provider_id": 17923}`: "this is the server", for an unclear order. 409 `server_known` for one that was there before, because it would get the firewall. |
| `POST /servers/orders/{id}/again` | Sets up the same server once more, after `needs_owner` |
| `POST /servers` | `{"name", "address", "memory_gb"}`: adds one that you bought by hand. Answers with `id`, `state`, `places`, and the `script` to run on it. The same address again gives the script again, until the server is ready. 409 `hosting_settings_missing`, `main_server`, `server_in_use`. |
| `POST /servers/{id}/drain`, `/use` | No new stores, or again. 409 `not_possible_now` for a server that is not `ready` or `draining`, so no button skips the test. 404 `server_not_found`. |
| `POST /servers/money` | `{"id", "amount", "why"}`: an entry by hand, with a reason. The same `id` counts once. |
| `POST /servers/money/{turn}/back` | This plan payment was given back, by you and outside of Store Builder. Exactly what it brought leaves the book, once. 409 `no_payment` for any other entry. |

## For owners

`GET /account/plan` gets `room` (`free`, `upfront`, `none`), `months_needed`, and only offers that are possible. `POST /account/plan/wait` and `DELETE` for the waiting list, and `waits` (`told`, `paid`, or nothing). Paying for a plan that is not possible is refused with 409 `no_room`, and waiting for what is there with 409 `room_free`. Nothing here tells an owner about the operator's money.

New answers when publishing, while a provider is connected: `no_room` (409, without a plan), and `waiting_for_server` (409, with a plan: the store goes online by itself later). `GET …/deployments` then says `waits`, and `DELETE …/deployments/waiting` takes the wish back. `server_lost` says there, and in `GET /workspaces`, that a published store cannot be opened, because its server is gone and no other one has room.
