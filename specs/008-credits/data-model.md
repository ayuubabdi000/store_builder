# Data Model: Credits

Migration `apps/api/migrations/0036_credits.py`. It only adds (`test_going_back.py`).

## Purses (`credits`, new, one record for each account)

| Field | Rule |
|-------|------|
| `_id` | The account |
| `purses` | Up to 100: `id`, `kind` (`month`, `bought`, `given`), `left` (whole, 0 or more), `until`, `began` |
| `turn` | The number of the newest entry of the list. Everybody changes this one record, so two changes at the same moment cannot both succeed. |

**What is left** is the sum of all purses that have not ended. Empty and ended ones are removed after their last change is written down.

## Change (`credit_changes`, new)

| Field | Rule |
|-------|------|
| `_id` | UUID |
| `key` | Text, unique. The same thing can never be written twice, such as `month:<payment>:0`, `hold:<job>`, `back:<job>`, `bought:<payment>` |
| `account_id`, `at` | |
| `turn` | 1, 2, 3 for each account, without a gap. Unique, so the list has one order, and a missing entry is noticed. |
| `what` | `month`, `bought`, `given`, `removed`, `held`, `back`, `ended` |
| `amount` | Whole, not 0. Less than 0 for `held`, `removed`, and `ended` |
| `after` | What was left afterwards, 0 or more |
| `job_id`, `on_store`, `work`, `by` | For work: which, where, its kind, and who began it |
| `why` | Up to 500 letters. Always for `given` and `removed`. |

There is only adding, and deleting the whole account. **No function changes an entry.** "Charged" is a `held` without a `back`, so successful work needs one entry and not two.

## Month (`credit_months`, new)

| Field | Rule |
|-------|------|
| `_id` | From the payment and the number of the month, so it is there once |
| `account_id`, `amount`, `begins`, `ends`, `opened` | |

Written in the same transaction that begins the plan, one for each month:

| Case | First one begins | It ends |
|------|------------------|---------|
| No plan, or its stores are offline already | Now | After a month |
| Paid late, in the 14 days after the end | Now | A month after the old end, because the plan goes on from there too (006) |
| Paid early, with as many credits or fewer | At the end of the paid time | A month later |
| Paid early, with more credits | Now | A month after the end of the paid time |

All others follow, each at the end of the one before.

## Price List (`prices`, new)

| Field | Rule |
|-------|------|
| `_id`, `begins`, `created_at` | The newest one that has begun counts |
| `credits` | For each kind of work a whole number, 0 to 1,000 |

At least one higher price: `begins` is at least 7 days later, once a day for credits is chosen. If some become cheaper at the same time, there are two entries: the cheaper ones begin now. A list that has not begun is replaced by the next one. If nothing in it is higher than what was announced, it keeps its day.

## Costs (`provider_costs` and `job_costs`, new, of the operator)

| Collection | Fields |
|------------|--------|
| `provider_costs` | `begins`, and in millionths of a dollar: `input` and `output` (for a million tokens, so that no price has to be rounded), `search`, `picture` |
| `job_costs` | `_id` (the job), `month`, `kind`, `cost`, `credits`, `input` and `output` (tokens), `searches`, `pictures`, `ended` (`succeeded`, `failed`, `cancelled`) |

`cost` is missing until you have typed what your providers charge. Then all entries without one get it. An entry that has a cost never changes.

`job_costs` has no account and no store, so it stays when somebody leaves, and says nothing about anybody.

## Purchases (`credit_payments` and `credit_checkouts`, new)

Like `plan_payments` and `checkouts` in 006 and 007, with the same states, indexes, and rules. Instead of `plan_id`, `months`, and `limits`: `credits`, 1 to 100,000.

## Present Ones, With New and Optional Fields

| Where | New |
|-------|-----|
| `plans`, `users.plan`, `plan_payments`, `checkouts` | `credits`: for each month. In payments it says what was agreed. |
| `users` | `credits_told`: `day` and `left`, the last message about the day |
| `jobs.reserved` | `credits`: the price, and `purses`: from which ones, so that exactly these get it back. Empty after the work has ended: everything went back, and nothing was charged. |
| `settings` | `credits_from` (a day), `pack` (`credits`, `price_minor`, `currency`), `example` (a store) |

## What Happens to a Purse

```text
work begins   -> monthly ones first, the one that ends the soonest -> "held"
it succeeds   -> nothing more
it fails      -> "back", into the same purses
its purse has ended meanwhile -> "back" into a new one for 7 days, at most one new purse a day
a purse ends  -> "ended", with what was left
the plan ends -> bought and given ones wait: they are counted, but cannot be used
```
