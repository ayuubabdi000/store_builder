# Contract: The Owner's Routes

All below `/api/v1/workspaces/{id}`, for the signed-in owner. A foreign store is "not found". Errors have the usual form.

| Route | What it does | Answers |
|-------|--------------|---------|
| `PUT /images/more/{product}` | The other pictures of a product, in order. Up to 4 kept ones of this product, without the one in use. | 409 `image_changed` if one does not fit |
| `PUT /store/settings` | `language`, `listed`. Used by the next version. | 409 `language_not_ready`, or `only_real_stores` for `listed` |
| `GET /selling` | Ways to sell, permission, and what is missing | `methods`, `areas`, `collect`, `returns`, `return_days`, `pay_hours`, `revision`, `currency`, `real`, `missing` (list of `email`, `phone`, `method`, `delivery`, `returns`) |
| `PUT /selling` | Areas, collecting, returns with their days, hours. Needs `revision`. | 409 `selling_changed` if another window was faster, or `selling_needed` if a store with real orders would lose something that it needs |
| `PUT /selling/methods` | All payment methods. Needs `revision` and `password`. | 403 for a wrong password. Sends the message `payment_changed`. |
| `POST /selling/ask` | Asks for real orders | 409 `selling_incomplete` with all missing parts, `already_asked`, or `already_given` |
| `DELETE /selling/real` | Ends real orders. Open ones go on. | 204 |
| `GET /orders` | As today, and also `step=` with one of the steps, `under_way` (on the way or ready), or `to_return`, or `requests` | `waiting` has the counts, or nothing before the first real order. `late` counts payments to check that have waited longer than `pay_hours`. Each order has `real`: nothing for a test, or step, `choices`, phone, address, delivery, payment, `paid`, `missing_minor`, `to_return_minor` |
| `GET /orders/{number}` | As today, with delivery, payment, and all steps | Also `same_reference`: numbers of other orders with the same payment number |
| `POST /orders/{number}/step` | `to`, `revision`, and possibly `arrived_minor`, `paid`, `note` | 409 `order_changed`, `step_not_allowed`, `test_order`, or `not_available`. 422 with the field `paid` if cash is delivered without yes or no. |
| `POST /orders/{number}/returned` | `revision`, `note`: the money went back. With `arrived_minor` for money that came after an order had ended by itself. | 409 `nothing_to_return`, or `step_not_allowed` |
| `POST /orders/{number}/requests/{request}` | `do` is `accept` (with `way`, `money_minor`, `reply`), `refuse` (with `reply`), or `finish` (with `back_to_stock`). Needs `revision`. A replacement takes its pieces from the stock with the yes. | 409 `order_changed`, `request_over`, `not_available`, or `money_first`. 422 with `money_minor` if it is more than the shopper paid. |
| `POST /orders/{number}/link` | The shopper's private link, if they lost it | `address` |

`POST /orders/{number}/state` stays for test orders. For a real one it answers 409 `use_steps`. `POST /orders/{number}/forget` answers 409 `order_open` until a real order has ended, and `POST /customers/{number}/forget` as long as one of the person's orders is open.
`POST /orders/search` also finds a part of a phone number, and a whole payment number.
