# Contract: Addresses

All below `/api/v1`, with the present sign-in, origin check, and form of errors.

## Everybody, Without an Account

| Address | Answer |
|---------|--------|
| `GET /prices` | Plans, extra credits, the credits for each work, new prices with their day, and the example store. Nothing about costs. |

## Owners

| Address | What it does |
|---------|--------------|
| `GET /account/credits` | What is left, of the month and bought, with their ends, the newest 100 changes, and purchases. `?before=` for older ones. |
| `POST /account/credits/payments` | Buys by hand: `{"credits", "price_minor", "currency", "reference"}` |
| `POST /account/credits/checkouts` | Buys with a coin: `{"credits", "price_minor", "chain", "token"}`. Both only with a running plan: otherwise 409 `no_plan`. |
| `GET /workspaces/{id}/prices` | The credits for each work, and `left` for the owner. **Helpers get no `left`.** |

## Beginning AI Work

`POST /workspaces/{id}/jobs` and the ones for pictures and products get one more field: `credits`, the price that was on the button.

| Status | Code | When |
|--------|------|------|
| 409 | `no_plan` | No running plan. The page leads to the plans. |
| 409 | `no_credits` | Too few. `fields` names the price and what is left. For helpers without numbers: "Ask the owner of this store." |
| 409 | `price_changed` | It costs something else now. Load the page again. |

Before the day in `credits_from`, the field is ignored, and the present limits count.

## Operator

| Address | What it does |
|---------|--------------|
| `GET, PUT /operator/prices` | The price list. A higher price begins after 7 days, and the answer names the day. |
| `GET, PUT /operator/provider-costs` | What your providers charge |
| `GET /operator/earnings?month=2027-01` | For each kind: how many, average and highest cost, and what its credits bring in. And the whole month. |
| `POST /operator/accounts/{id}/credits` | Gives or removes: `{"amount", "why"}`. Never below zero. |
| `PUT /operator/credits` | The day on which it begins (at least 30 days away), extra credits, and the example. It can be stopped until that day. |
| `GET /operator/plan-payments`, `/checkouts` | Also purchases of credits, marked as such |
