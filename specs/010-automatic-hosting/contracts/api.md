# Contract: Pages

## For you (`/api/v1/operator`, with the second proof as today)

| Call | Does |
|------|------|
| `GET /servers` | Servers with places and use, open and past orders, the book, limits, waiting owners |
| `PUT /servers/limits` | `share`, `tax`, `highest_price`, `highest_month`, `allowed`, `most_places`, `grace_days` |
| `PUT /servers/switch` | `{"on": true}`. Refused while a limit is missing. |
| `POST /servers/orders/{id}/approve` | `{"needed": 5397}`: exactly the amount that was read. 409 if it changed or the money is not there. |
| `POST /servers/orders/{id}/end` | Ends an order that waits, or an unclear one: "nothing was bought" |
| `POST /servers/orders/{id}/found` | `{"provider_id": 17923}`: "this is the server" |
| `POST /servers` | `{"name", "address", "memory_gb"}`: adds one that you bought by hand. Answers with `id`, `state`, `places`, and the `script` to run on it. The same address again gives the script again, until the server is ready. 409 `hosting_settings_missing`, `main_server`, `server_in_use`. |
| `POST /servers/{id}/drain`, `/use` | No new stores, or again |
| `POST /servers/money` | An entry by hand, with a reason |

## For owners

`GET /account/plan` gets `room` (`free`, `upfront`, `none`), `months_needed`, and only offers that are possible. `POST /account/plan/wait` and `DELETE` for the waiting list.

New answers when publishing: `no_room` (409, with the way to the plans), `waiting_for_server` (the store goes online by itself later).
