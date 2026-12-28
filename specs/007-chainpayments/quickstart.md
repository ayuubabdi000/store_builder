# Trial Guide: ChainPayments

Use invented owners. **Never use a real key for steps 1 and 2.**

## 1. On this computer, without an account

`PAYMENT_PROVIDER=pretend`. Nothing goes to the internet.

1. As the operator, make a plan in US dollars. As an owner, choose it and a coin. **Expected**: you read the price, coin, network, and warning, and then an invented payment page opens.
2. Press "Pay". **Expected**: back on "Your plan", first "being checked", and within 10 seconds the plan runs.
3. Again with "Too little", "Too late", and "Nothing". **Expected**: what User Story 3 says.
4. Open `/account/plan` by hand in another account. **Expected**: nothing changes.

## 2. With a test key (needs the owner)

You make the account and type the settings in yourself: `CHAINPAYMENTS_API_KEY` (begins with `test_`), `CHAINPAYMENTS_WEBHOOK_SECRET`, and `CHAINPAYMENTS_ENVIRONMENT=test`.

1. Choose a plan and a coin. **Expected**: their page opens. This also answers question U3.
2. Press "Simulate Payment". **Expected**: the plan runs within 5 minutes, because test payments send no messages.

Messages cannot be tried here, because their servers do not reach this computer. The tests do it with messages that we sign ourselves.

## 3. One small real payment (needs the owner)

Only after steps 1 and 2, all tests, a backup, and the answer of your lawyer.

1. Set the real key, and `CHAINPAYMENTS_ENVIRONMENT=live`. In their settings, press "Send test". **Expected**: it says that it worked, and nothing changes here.
2. Make a plan for 1 dollar, and buy it with a second account of your own, not the operator's. Until then, offer no other plan in US dollars.
3. **Expected**: the money is in your wallet, the plan runs within a minute, and your overview shows one payment.
4. In ChainPayments, send the last message again. **Expected**: still one payment, and the same end of the plan.
5. Write the date into [TRACKER.md](TRACKER.md). Only now may it be called ready.
