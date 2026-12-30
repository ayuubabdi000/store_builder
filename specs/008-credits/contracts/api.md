# Contract: Addresses

All below `/api/v1`, with the present sign-in, origin check, and form of errors.

## Everybody, Without an Account

| Address | Answer |
|---------|--------|
| `GET /prices` | Plans, extra credits, the credits for each work, new prices with their day, and the example store with its business idea. Nothing about costs. 404 before a day is chosen, because until then nothing is sold. |
| `GET /example` | The same example store, for the front page. It does not need the day on which credits begin. 404 while none is chosen, or while it is closed. |

## Owners

| Address | What it does |
|---------|--------------|
| `GET /account/credits` | What is left, of the month and others, with their ends, when new ones come, and the newest 100 changes. `?before=` the number of a change for older ones. Also what can be bought now (`offer`), whom to pay, the coins, and earlier purchases. |
| `POST /account/credits/payments` | Buys by hand: `{"credits", "price_minor", "currency", "reference"}` |
| `POST /account/credits/checkouts` | Buys with a coin: `{"credits", "price_minor", "chain", "token"}`. Both only with a running plan: otherwise 409 `no_plan`. If the offer has changed: 409 `price_changed`, or `pack_ended`. |
| `POST /account/credits/checkouts/look` | For an owner who comes back from the payment page. That alone changes nothing. |
| `GET /workspaces/{id}/prices` | `on`, the credits for each work, and `left` for the owner. `runs`: whether a plan is paid. Before the day: `on` is false, and nothing else. **Helpers get no `left`.** |

## Beginning AI Work

Every address that begins AI work reads the header `X-Credits`: the price that was on the button. A header, because some of them have no body, and one has a photo as its body.

| Status | Code | When |
|--------|------|------|
| 409 | `no_plan` | No running plan. The page leads to the plans. |
| 409 | `no_credits` | Too few. The message names the price, what is left, and how many are missing. For helpers without numbers: "Ask the owner of this store." |
| 409 | `price_changed` | It costs something else now, or no price was sent. The button gets the new price by itself. |

Before the day in `credits_from`, the header is ignored, and the present limits count.

## Operator

| Address | What it does |
|---------|--------------|
| `GET, PUT /operator/prices` | `now`, and `next` with its day. `PUT {"credits": {…}}` needs every kind. Cheaper ones count at once, dearer ones after 7 days. Before a day for credits is chosen, all count at once. |
| `GET, PUT /operator/provider-costs` | What your providers charge |
| `GET /operator/earnings?month=2027-01` | For each kind: how many, average and highest cost, and what its credits bring in. And the whole month. |
| `POST /operator/accounts/{id}/credits` | Gives or removes: `{"amount", "why", "turn"}`. `turn` is the newest change that you saw, so pressing twice gives once. Never below zero. |
| `GET /operator/overview` | Also `dear`: work of this month that costs more than 30 percent of what it brings in |
| `GET /operator/accounts/{id}` | Also `credits`: what is left, and the newest 10 changes |
| `GET, PUT /operator/credits` | `pack`: the extra credits that are sold, or `null`. The answer also has `begins`, `earliest`, and `without_plan`: how many owners have a store and no plan. Also `example`, and `stores`: your own ones that are online. |
| `PUT /operator/credits/example` | `{"store": "…"}`, or `null`. Only a store of yours that is online. |
| `PUT, DELETE /operator/credits/day` | `{"day": "2027-02-01"}`: at least 30 days away, and only if a plan with credits is offered. It can be moved and stopped until that day, and never afterwards. |
| `GET /operator/plan-payments`, `/checkouts` | Also purchases of credits, marked with `buys`: `plan` or `credits` |
