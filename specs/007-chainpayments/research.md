# Research: ChainPayments

Read on 2026-12-28: the [documentation](https://chainpayments.io/docs), the [terms](https://chainpayments.io/terms), and the first page. **Nothing was tried with an account.** So this is what they say, and not what was seen.

## What the Documentation Says

| Topic | Answer |
|-------|--------|
| Address of the API | `https://chainpayments.io/api/public/v1` |
| Signing in | Header `Authorization: Bearer <key>`, or `x-api-key`. Real keys begin with `crypt_`, test keys with `test_`. Each sees only payments of its own kind. |
| Making a payment | `POST /payments`. Required: `amount`. Optional: `chain` with `token`, `externalId` (up to 200 letters), `webhookUrl`, `successUrl`, `cancelUrl`, `customerEmail`, `metadata`. |
| Its answer | `id`, `checkoutUrl`, `amount`, `amountOffset`, `chain`, `token`, `walletAddress`, `expiresAt` (one hour later), and a tag for XRP and Solana |
| Two kinds | **Flexible**: `amount` in dollars, and the buyer chooses the coin. **Fixed**: with `chain` and `token`, `amount` in units of that coin. |
| `amountOffset` | If the same price is open already on the same wallet, a small random amount is added, so that both can be told apart |
| Reading a payment | `GET /payments/{id}`: `status`, `paid`, `externalId`, `chain`, `token`, `expectedAmount`, `amountOffset`, `receivedAmount`, `txHash`, times, `isTest` |
| States | `pending`, `confirming`, `confirmed` (paid), `overpaid` (paid), `underpaid`, `expired`, `expired_received`. New ones may come, and mean "not paid". |
| Going on after the end | `underpaid`: 24 hours for the rest. `expired` and `expired_received` can still become paid after a review by their team. |
| Messages | `POST` for each change of state. `event`, `eventId` (`{id}:{status}:{receivedAmount}`), `payment`, `timestamp`. The message has no `isTest`. |
| Signature | `X-Signature`: hex HMAC-SHA256 of the raw body with the signing secret. **It is only sent if a secret is set.** |
| Answering | Any 2xx within 10 seconds, without a redirect. Otherwise again after 1, 5, and 15 minutes, 1 hour, and 6 hours. |
| Repeats | "At least once", so the same event can come again |
| Errors | `400`, `401`, `403`, `404`, `409` are not repeated. `429` and `503` name a `Retry-After`. `500` is repeated later. |
| Limits | 120 requests a minute for a real key, 30 for a test key |
| Test mode | "Simulate Payment" on their page. **Test payments send no messages.** "Send test" sends `webhook.test` without a payment. |
| Coins and networks | USDC: `eth`, `sol`, `bsc`, `polygon`. USDT: `eth`, `sol`, `bsc`, `polygon`, `tron`. Also ten coins with changing prices. |
| Paying again by itself | **Not documented.** So each period is a payment of its own. |
| Fees | 0.15% to 0.45%, billed to the merchant in USDT or USDC. New payments stop (`403`) while a bill is overdue. |

## Not Clear

None of these is guessed. The right column says how the plan stays safe either way.

| No. | What the documentation leaves open | What we do |
|-----|------------------------------------|------------|
| U1 | No key against making the same payment twice. If the answer to `POST /payments` is lost, a page may exist that we do not know. | Nobody has its address, so nobody can pay on it. It ends after an hour. The owner simply tries again. |
| U2 | A "usual margin" is named, but not its size. So "paid" may mean slightly less than agreed. | Less than agreed is never accepted by itself. The operator decides. |
| U3 | Whether a test key needs a saved wallet for a fixed coin | Tried first, with the owner's test key (T747) |
| U4 | Whether `amount` can have more digits than cents, and how numbers are rounded | We send at most two digits, and compare as decimal numbers, never as floating ones |
| U5 | No time in the signature, so an old message can be sent again | Each event counts once, and every message only makes us ask again |
| U6 | No list of addresses that messages come from | The signature is the proof |
| U7 | Changing the signing secret: whether both work for a while | Changed at a quiet time. Asking by ourselves covers the gap. |
| U8 | Refunds, and a payment that disappears from the network after `confirmed` | By hand, by the operator |
| U9 | How long a payment can be read | We keep what we need ourselves |
| U10 | Who the company is, and where | The owner decides, with a lawyer |

## Decisions

### Fixed payments in stablecoins

- **Decision**: always send `chain` and `token`, and offer only USDC and USDT.
- **Rationale**: the amount in the coin is then the price in dollars, so "is this exactly what was agreed?" has a clear answer. With a flexible payment, the amount is worked out by them when the buyer chooses, and the answer names no dollar price, so we could not check it.
- **Alternatives considered**: the flexible kind, which they recommend. It offers more coins, but breaks FR-606.

### A message is only a knock on the door

- **Decision**: after a right signature, always read the payment with `GET`, and act on that. A message is never the reason by itself.
- **Rationale**: it proves the kind (`isTest`, which messages do not have), makes mixed-up messages harmless, and gives one single way for messages, asking by ourselves, and test mode.
- **Alternatives considered**: acting on the signed message. Faster by a second, but with two ways that could differ.

### A collection of its own for checkouts

- **Decision**: `checkouts` and `payment_events` are new. Only a paid checkout writes a confirmed record into the present `plan_payments`.
- **Rationale**: after going back to the version before (FR-531 of 006), the older program still reads `plan_payments`, and would fail at states that it does not know.
- **Alternatives considered**: new states in `plan_payments`.

### One place that begins plans

- **Decision**: `accounts/activation.py` begins a plan and puts stores back, for payments by hand and for ChainPayments.
- **Rationale**: two copies would drift apart. It also closes a gap of today: if the program stops between "paid" and "stores are back", they stay offline until somebody notices.

### The present way of calling services

- **Decision**: `httpx`, one adapter behind a small interface, a pretended one for development, as for the marketplace, emails, and models. No new package.
- **Alternatives considered**: none. They offer no package of their own for Python.
