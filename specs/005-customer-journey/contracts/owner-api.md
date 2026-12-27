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
| `GET /orders` | As today, and also `step=` with one of the steps, `to_return`, and counts of what waits, with open requests | Each order has `is_test`, `step`, `paid`, `missing_minor` |
| `GET /orders/{number}` | As today, with delivery, payment, and all steps | Also `same_reference`: numbers of other orders with the same payment number |
| `POST /orders/{number}/step` | `to`, `revision`, and possibly `arrived_minor`, `paid`, `note` | 409 `order_changed`, `step_not_allowed`, or `not_available` |
| `POST /orders/{number}/returned` | `revision`, `note`: the money went back | 409 if nothing has to go back |
| `POST /orders/{number}/requests/{request}` | `do` is `accept` (with `way`, `money_minor`, `reply`), `refuse` (with `reply`), or `finish` (with `back_to_stock`). Needs `revision`. | 409 `order_changed` or `request_over` |
| `POST /orders/{number}/link` | The shopper's private link, if they lost it | `address` |

`PATCH /orders/{number}` stays for test orders. For a real one it answers 409 `use_steps`. `POST /orders/{number}/forget` answers 409 `order_open` until a real order has ended.
