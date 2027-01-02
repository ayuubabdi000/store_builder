# Contracts

## For Owners
| Call | What it does |
|------|--------------|
| `GET /prices`, `GET /account/plan` | Each offer also has `reserved`, and `reserved_room`: `yes` or `not_yet` |
| `GET /account/power` | The power of each store, whether it was chosen, and the newest request for an own server |
| `PUT /workspaces/{id}/power` `{"reserved": true}` | Gives this store the reserved power, or takes it back a day later at the earliest. `409 once_a_day`, `409 none_left`. Without room at this moment the store waits, and gets it by itself. Only the owner. |
| `POST /account/power/ask` | "I want reserved power", while there is none. The operator gets at most one email in a week about each owner. |
| `POST /workspaces/{id}/own-server` | Asks for an own store server. Asking twice is the same request. |
| `POST /workspaces/{id}/own-server/payment` `{"reference": "…"}` | The owner has paid the named price. It counts once the operator has confirmed it. |

Paying for a plan with reserved power that is not there is refused with `409 no_reserved_power`.

## For the Operator
| Call | What it does |
|------|--------------|
| `GET /operator/traffic` | What was sold, which stores have it, the five busiest stores of the last hour, when somebody waited last, who wants it, and all requests for own servers |
| `PUT /operator/traffic` `{"copies": 3}` | How much power "Reserved" is. `409 too_many` if what was sold would not fit any more. |
| `POST /operator/server-requests/{id}/offer`, `/refuse`, `/payment`, `/give` | A price, a no with its reason, "the money is there" or not, and the server. Only a paid request gets one, and only an empty server or the one that this store has already. |

## What a Visitor Gets
| Case | Answer |
|------|--------|
| A page, kept or new | As today. The browser is told `no-store`, as today, so that a new price is there at the next visit. |
| The line | `503`, `Retry-After: 30`, a page of our own in the store's language that goes on by itself |
| A single visitor above the limit | `429`, as today |
| `/-/…` and `/shop-api/…` | Never kept, and never in the line |

## Setting
`TRAFFIC=off` or `on`, for the program that shows stores. Off is exactly today.
