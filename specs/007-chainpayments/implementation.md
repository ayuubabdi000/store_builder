# Implementation Guide: ChainPayments

For whoever builds it. [plan.md](plan.md) says what and why, [tasks.md](tasks.md) in which order. This says **how**, where it is easy to get wrong. **Built on 2026-12-28**, with a pretended ChainPayments. What is proven is in [TRACKER.md](TRACKER.md).

## Rules While Building

1. Tests first, for each task. ChainPayments is pretended with `httpx.MockTransport`.
2. No real key, and no request to the real service, in any test. The tests refuse a key from the settings of the computer.
3. Only what the tasks name. The present payment by hand must behave as before.
4. If the documentation and an answer differ, stop, write it into `research.md`, and tell the owner.

## Step 1: Settings (T721)

- Both secrets are `SecretStr`. `Settings.secrets_stay_out_of_logs` then hides them in every log.
- Check the beginning of the key against `CHAINPAYMENTS_ENVIRONMENT`. The error names the setting, and never the value.
- `CHAINPAYMENTS_COINS` is compared with a fixed list in the code: `eth`, `sol`, `bsc`, `polygon` with `usdc` or `usdt`, and `tron/usdt`.

## Step 2: Beginning a Plan (T723, T724)

This is the heart. One function for both ways to pay:

1. In one transaction: the source goes to its last state **only if it is not there yet**, a confirmed payment is written, and the plan is written with `put_back: true`.
2. If the source was changed already, stop. Somebody else was faster, and that is no error.
3. After the transaction: put the stores back, then remove `put_back`.
4. The timer looks for `put_back: true`, and does step 3 again.

The unique `checkout_id` in `plan_payments` is the last guard. If it ever fires, treat it like point 2.

Take the present `PlanData.confirm` apart for this, and do not copy it.

## Step 3: The Adapter (T725 to T727)

- Build it like `marketplace/apish.py`: fixed address, `follow_redirects=False`, 10 seconds, an injected `transport`.
- Read numbers with `json.loads(text, parse_float=Decimal, parse_int=Decimal)`. `response.json()` would give floating numbers, and `9.99` would not be `9.99` any more.
- Send the amount as a number with two digits. Build it from whole cents, and never by dividing floating numbers.
- Three errors only: `PaymentsAway` (try later), `PaymentsRefused` (try never), `PaymentMissing`.
- It logs the kind of an error and our own number. Never the key, the body, or their text.

## Step 4: Making a Checkout (T728 to T731)

1. Check plan, price, coin, and limits for the owner.
2. Save the checkout as `new`. The unique index refuses a second open one. Then return the present one, if it is the same choice.
3. Ask ChainPayments. **Not inside a transaction**, because it can take 10 seconds.
4. Save `payment_id`, `checkout_url`, `due`, `offset`, and `open`. If this fails, the page is unknown to everybody, and nothing is lost (U1).

The website then leaves with `window.location.assign(url)`. A form would be stopped by our own rule `form-action 'self'`. Check once more in the browser that the address begins with `https://chainpayments.io/`.

## Step 5: Messages (T735, T738)

- Take the raw bytes: `await request.body()`, and compute the signature **before** reading them as JSON.
- `hmac.compare_digest` with the hex text in small letters. Refuse a signature that is not 64 hex letters before comparing.
- Do not use the present reading of forms or a Pydantic body in the route, because both read the body before you do.
- Answer first, work later. The route only writes `look_at` and the event.
- `/hooks/` is not below `/api/v1`, so the origin check does not touch it. **Do not loosen the origin check.**

## Step 6: Comparing (T736, T737)

One pure function without database or network: `compare(checkout, answer) -> "paid" | "wait" | "short" | "ended" | Unclear(reason)`. So all differences can be tested in milliseconds.

- Begin with `wait`, and return `paid` only at the very end, after every check.
- An unknown `status` is `wait`. Only together with `paid: true` it is `unclear`, so that a person looks at it.
- `receivedAmount` missing with `paid: true` is `unclear`.

## Step 7: Asking (T732)

- The worker takes what is due by moving `look_at` forward in the same step, so two workers never ask for the same one.
- Look for due ones every 5 seconds. Without an open checkout, that is one small question to our own database.
- After an error, ask again after a minute, or after their `Retry-After` up to 5 minutes. After a refusal, every 5 minutes.

## Step 8: Server (T745)

- Add ``Path(`/hooks/chainpayments`)`` to the rule `sb-public`. Nothing else becomes public.
- API and worker get the key, and only the API the signing secret. Previews, stores, and the runner get neither.
- Run `python infra/copy/make.py`, and add `PAYMENT_PROVIDER` and the keys to its list, so that the copy never holds one.

## What You Set Up at ChainPayments (needs you)

1. Make an account, and add your wallet for each coin that you offer. Never type its secret words anywhere.
2. **API Keys**: make a test key. Later a real one, only for this website.
3. **Settings, Webhooks**: add `https://api.<your domain>/hooks/chainpayments`, and set a signing secret. **Without the secret, messages have no signature, and we refuse all of them.** Press "Send test" once the real website has its settings.
4. **Settings, Payments**: leave "Count a full late payment as paid" off at first. Late ones then come to you.
5. Type both secrets into Dokploy yourself.

## What You Get at the End

| You asked for | Where |
|---------------|-------|
| Working integration | T724 to T744 |
| Database migration | T722 |
| Environment documentation | T746, `README.md` |
| API documentation | [contracts/](contracts/), kept up to date |
| Webhook setup | T746, `infra/server/README.md` |
| Automated tests | T720 to T749 |
| Summary | T751, `TRACKER.md` |

## When Is It Ready?

| Word | Means |
|------|-------|
| **Built** | All tests green with a pretended ChainPayments |
| **Tried** | T747 worked with a test key |
| **Ready for owners** | T748 is answered, and T750 worked with real money on the real server |

Nobody may call it ready before the last row is true.
