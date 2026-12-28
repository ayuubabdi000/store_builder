# Contract: What We Use of ChainPayments

Only these two addresses. Base: `https://chainpayments.io/api/public/v1`, fixed in the code, so that no setting can send the key elsewhere.

## `POST /payments`

```json
{
  "amount": 9.99, "chain": "tron", "token": "usdt",
  "externalId": "<number of the checkout>",
  "webhookUrl": "https://api.<your domain>/hooks/chainpayments",
  "successUrl": "https://<your domain>/account/plan",
  "cancelUrl": "https://<your domain>/account/plan"
}
```

Never sent: `customerEmail` and `metadata` (NFR-602).

The answer is refused, and the checkout becomes `failed`, unless `id` is a text, `checkoutUrl` begins with `https://chainpayments.io/`, `chain` and `token` are as asked, and `amount` is the price plus `amountOffset`. An offset above **1.00** is refused too: the owner has agreed to a price.

## `GET /payments/{id}`

The number is put into the address only if it has nothing but letters, digits, `-`, and `_`.

## Failures

| What happens | What the adapter says | What follows |
|--------------|-----------------------|--------------|
| No connection, or more than 10 seconds | `PaymentsAway` | Making: `payments_away`, and the owner can try again. We do not repeat it ourselves (U1). Asking: again after a minute. |
| `429`, `500`, `503`, or another 5xx | `PaymentsAway`, with their `Retry-After` up to 5 minutes | The same |
| `401`, `403` | `PaymentsRefused` | `payments_away` for the owner, and trouble in the operator's overview. Never repeated. |
| `400`, `409` | `PaymentsRefused` | The same, with the name of the field in the log, and never the text |
| `404` when asking | `PaymentMissing` | Again for an hour. Then `unclear` if money was seen, and otherwise `ended`. |
| Not JSON, or another form | `PaymentsAway` | Never treated as paid |
