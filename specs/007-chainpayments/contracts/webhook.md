# Contract: Messages from ChainPayments

## `POST /hooks/chainpayments`

Reached at `https://api.<your domain>/hooks/chainpayments`. It is outside of `/api/v1`, because that part refuses everything that does not come from our own website.

| Step | Check | Otherwise |
|------|-------|-----------|
| 1 | The feature is on | `404` |
| 2 | At most 64 kilobytes | `413` |
| 3 | `X-Signature` is the hex HMAC-SHA256 of the **raw** body, compared in constant time | `401`, nothing is saved |
| 4 | It is JSON with the documented form | `400` |
| 5 | `event` begins with `payment.` | `200`, nothing to do (such as `webhook.test`) |
| 6 | `payment.id` or `payment.externalId` belongs to a checkout of ours | `200`, nothing to do |
| 7 | `eventId` was not handled yet | `200`, nothing to do |
| 8 | Set `look_at` to now, and answer | `200` |
| 9 | The worker reads the payment, compares, and begins the plan | It is asked again |

**Why the answer comes before the work**: they wait 10 seconds, and reading the payment can take longer. The worker looks every 5 seconds. If it stops, the checkout is still due.

**The header `X-Webhook-Id` is not used**, because it is not signed. The `eventId` in the body is.

## Comparing (FR-606)

All of these, on the answer of `GET /payments/{id}`:

| What | Rule |
|------|------|
| `id` | The saved `payment_id` |
| `externalId` | The number of the checkout |
| `isTest` | The same as `is_test` |
| `chain`, `token` | As agreed |
| `expectedAmount` | The saved `due`, which is the price plus the saved offset |
| `receivedAmount` | At least `due` |
| `paid` | `true` |

One difference with `paid: true` → `unclear`, with the reason, for the operator. Numbers are read as decimals.
