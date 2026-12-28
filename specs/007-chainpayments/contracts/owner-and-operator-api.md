# Contract: Owner and Operator

All below `/api/v1`, with the present sign-in, origin check, and form of errors. Helpers have no access.

## `GET /account/plan`, new parts of the answer

```json
{
  "coins": [{"chain": "tron", "token": "usdt"}, {"chain": "polygon", "token": "usdc"}],
  "checkout": {
    "id": "…", "name": "Small", "price_minor": 999, "chain": "tron", "token": "usdt",
    "state": "open", "url": "https://chainpayments.io/…", "expires_at": "…",
    "due": "9.99", "received": null, "why": null
  }
}
```

`coins` is empty while the feature is off, or if there is no plan in US dollars. `checkout` is the newest one that is not over, or `null`. `url` only in the state `open`.

## `POST /account/plan/checkouts`

`{"plan_id": "…", "price_minor": 999, "chain": "tron", "token": "usdt"}` → `201` with the whole plan view.

If the same plan and coin are open already, the answer has the same page. With another choice, the old one ends here first. It is still watched, in case somebody pays it.

| Status | Code | When |
|--------|------|------|
| 404 | `not_found` | The feature is off |
| 409 | `plan_ended`, `price_changed` | As today |
| 409 | `payment_seen` | An earlier payment was seen, and is not finished |
| 422 | `invalid_input` | A coin that is not offered, or a plan in another currency |
| 429 | `too_many_attempts` | More than 10 in 15 minutes |
| 503 | `payments_away` | ChainPayments does not answer, or refuses the key. The text names the way by hand. |

## `POST /account/plan/checkouts/look`

Asks ChainPayments now, for the owner who comes back. Answers with the plan view. At most 30 times in 15 minutes. It changes nothing by itself: the worker asks.

## Operator

| Address | What it does |
|---------|--------------|
| `GET /operator/checkouts` | The unclear ones first, then the newest, with what was agreed and what arrived |
| `POST /operator/checkouts/{id}` | `{"decision": "paid" or "refused", "why": "…"}`, only in the states `unclear`, `short`, and `ended`. 409 `decided_already`. The reason is always needed. |
| `GET /operator/overview` | New: `checkouts` (how many are unclear), and `payments` in the list of parts with trouble |
