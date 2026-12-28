# Data Model: ChainPayments

Migration `apps/api/migrations/0035_checkouts.py`. It only adds, so the version before can go on (`test_going_back.py`).

## Checkout (`checkouts`, new, of an account)

| Field | Rule |
|-------|------|
| `_id` | UUID. Also the `externalId` that ChainPayments gets, and the only thing that they learn. |
| `account_id`, `plan_id` | UUID |
| `name`, `price_minor`, `currency`, `months`, `limits` | What was agreed, copied from the plan. `currency` is `USD`. `price_minor` at least 1. |
| `chain`, `token` | One of the documented stablecoin pairs |
| `state` | See below |
| `is_test` | bool, from the kind of the key |
| `payment_id` | Text up to 100 letters, unique. Missing until ChainPayments has answered. |
| `url` | Text up to 500 letters. Must begin with `https://chainpayments.io/`. |
| `due`, `offset` | Text with a decimal number: the amount that was asked for, and what was added |
| `received`, `tx` | Text: what arrived, and the number on the network |
| `why` | The reason why it is unclear, or the operator's reason, up to 500 letters |
| `expires_at`, `created_at`, `updated_at`, `look_at` | Dates. `look_at` is when to ask next, and is missing when there is nothing more to ask. |
| `paid_at` | Date. Set once, together with the plan. |
| `pretend` | Which button was pressed on the invented page. Only without a real service. |

**Indexes**: `payment_id` unique where it exists. `account_id` unique where `state` is `new` or `open`, so nobody has two pages. `look_at`. `account_id` with `created_at`.

### States

| State | From ChainPayments | Can go to | Protects from going offline |
|-------|--------------------|-----------|-----------------------------|
| `new` | No answer yet | `open`, `failed` | No |
| `open` | `pending` | every other one | No |
| `seen` | `confirming` | `paid`, `short`, `unclear`, `ended` | Yes |
| `short` | `underpaid` | `paid`, `unclear`, `ended` | Yes, for 24 hours |
| `ended` | `expired` | `paid`, `unclear` | No |
| `unclear` | `expired_received`, or paid with a difference | `paid`, `refused` | Yes |
| `failed` | The page could not be made | none | No |
| `refused` | The operator said no | none | No |
| `paid` | `confirmed`, `overpaid`, and everything fits. Or the operator said yes. | **none, never** | |

An unknown state of theirs changes nothing, and is asked for again.

## Message (`payment_events`, new)

| Field | Rule |
|-------|------|
| `_id` | Their `eventId`, up to 300 letters. This makes each one count once. |
| `payment_id`, `event`, `at` | Without amounts and without the body |
| `gone_at` | 90 days later. Then it is deleted by itself. |

It is saved **after** the work is done, not before. A stop in the middle then leads to a repeat, and never to a lost payment. Repeating is harmless, because beginning a plan is safe by itself.

## Payment (`plan_payments`, present)

New and optional: `by` (`chainpayments`), and `checkout_id`, unique where it exists. **This index is what makes "exactly once" true**, also if everything else fails. `reference` holds the first 40 letters of the number on the network.

## Plan (`users.plan`, present)

New and optional: `put_back`, true from the moment a plan begins until its stores are back. The timer looks for it.
