# Implementation Guide: Credits

For whoever builds it. [plan.md](plan.md) says what and why, [tasks.md](tasks.md) in which order. This says **how**, where it is easy to get wrong. **All steps are built. The final checks (T780 to T785) are left.**

## Rules While Building

1. Tests first. Pretended AI and pretended payments only.
2. Before the chosen day, **everything behaves as today**. All present tests stay as they are, and stay green.
3. Whole numbers everywhere: credits, cents, and millionths of a dollar. Never a floating number.
4. Every change of credits goes through one function in `CreditData`. Nothing else writes to `credits` or `credit_changes`.

## Step 1: Measuring (T754 to T758)

- Write the cost where a job is settled, and with the job's number as `_id`. So it is there once, also after a repeat.
- `usage` of a job has input and output tokens, searches, and pictures already. Nothing has to be counted anew.
- Jobs that nobody pays for (your own, and those without limits) are not settled today: `reserved` is missing. Write their cost too, at the end of every job.
- Calculate once at the end, with the provider price of that day. A later price never changes old months.
- **Not counted**: a request whose answer never arrived, because it took too long or the work was cancelled meanwhile. Nobody tells us what it used. T758 compares with the bill.
- Failed work costs you money and brings in nothing. Show it as a line of its own.

## Step 2: Purses (T759, T760)

One function changes them, inside the transaction of whoever calls it:

1. Read the record. If it is not there, make an empty one.
2. Take away what has ended, and write `ended` for each.
3. Change the purses, or stop with `NoCredits`.
4. Write the entry with its `key`, and `after`.
5. Save. If somebody else has changed the record meanwhile, the database repeats the whole transaction.

The calculation is `Ledger` in `API/credits/purses.py`, without any database. `CreditData.change` reads it, lets it work, and saves it.

**It does not ask whether a plan runs.** Bought credits wait without one, so T764 and T769 must ask that in the same transaction, before holding.

**The key is what makes everything safe to repeat.** If it is there already, the change was made, and that is no error.

- Holding takes from several purses if needed, and writes one entry. Which purses is written into the job.
- Bought ones count for "what is left" only while a plan runs. Show the waiting ones apart, or owners will ask where they are.
- Each hour, compare each record with the sum of its list. A difference is an alarm for you, and is never corrected by itself.

## Step 3: Months (T761, T762)

- Write all months in `PlanData._begin`, which both ways to pay use since 007. Do not add a second place.
- Use `add_months` from the **first** day of the plan for each month, and not from the month before. Otherwise January 31 becomes the 28th for ever.
- Open them in the timer, and also when purses are read. So nobody waits an hour for the first ones.

## Step 4: Holding and Settling (T763, T764)

- `Hold` stands beside `Take` in `enqueue`, in the same `save_together`. If the job cannot be saved, nothing was held.
- After the chosen day, `Take` only counts stores online. AI work, searches, and pictures are then a question of credits alone.
- `settle` decides already what is free. Use exactly that decision: everything back, or nothing back. Never a part.
- Cancelled work costs its price if `calls`, `searches`, or `images` is more than 0, and otherwise nothing. This is said beside the button "Cancel".
- A job that waits for the owner's answer keeps its credits held. Today such a job can wait for a long time, so show it in the list as "held".

## Step 5: The Price on the Button (T765, T766)

- One component for all buttons. It gets the kind of work, and reads price and rest from the workspace.
- Send the price that was shown. The server compares it, and refuses a different one.
- **A new AI button** needs both: `<Price kind="…">` inside, and `price("…")` as the last word of `act`. Without the second, the server refuses with `price_changed`.
- Several pictures: price times number, and the button changes with the number.
- Too few: the button stays there, and pressing says what is missing. A button that is only gray explains nothing.
- Helpers see the price, and never what is left.

## Step 6: Without a Plan (T768 to T770)

- Refuse in `enqueue`, and not only in the routes. It is the only door to the AI, and must stay the only one.
- The test goes through `registry.KINDS`. A new kind without a price then fails at once.
- Products by hand needed a business plan until now, and only the AI makes one. From the day on they need only the currency of the brief (`currency_by_hand`), or a new account could not prepare anything.
- Putting a store back online after the owner took it offline needs a running plan too. Free work (`update_store`, `publish_store`) holds a price of 0, which asks only for the plan.
- "Running" means that `paid_until` is in the future. The 14 days afterwards keep stores online, and nothing else.
- Publishing again within these 14 days is refused as well, because it would be a way to a new online store. Changes of products by hand reach shoppers as before.

## Step 7: Purchases (T771 to T773)

- Give `CheckoutData` and the functions for payments the name of the collection. Copy nothing.
- Built as `PaymentData` with two kinds, `PlanData` and `PurchaseData`, which only differ in `_fulfil`: what a paid one gives. `CheckoutData(database, "credits")` is the same class for the other collection.
- `Watch` looks at both (`desks`). A message knocks at both.
- If the plan ends while somebody pays, the credits still arrive, and wait. The money is there.
- What a paid one does is the only difference: a purse instead of a plan.

## The Example Store (T778, T779)

- `takes` of `API/commerce/selling.py` says `example`, before it looks at anything else. All ways to order ask it, so one place is enough: the cart leads to `/-/order`, which says that it is an example, and the address for test orders refuses.
- It works for a store that was made for tests and for one that was made for real orders. Nothing has to be published again.
- Its cart is still kept, without any detail about a person.

## Prices and Gifts (T774, T775)

- Given credits last 12 months, like bought ones, and wait without a plan.
- The warning is in your overview and on "Earnings". It is **not** in `/status`, because that wakes you up when something has stopped, and a price can wait until morning.
- Your own work counts for the costs, and not for the warning: it brings in nothing, which says nothing about a price.

## Step 8: The Day (T776, T777)

- Everything asks one function, `credits_on(now)`. It reads the day, and remembers it for a minute.
- On that day, owners without a plan get the plan "Before": ended on that day, with their present limits for stores, and no credits.
- Never do this for your own account, or for somebody who only helps in stores of others.
- **Everybody with a store of their own that is older than that day** is "from before". Somebody who only has an account is treated like a new one.
- **A plan that was paid before plans had credits** brings credits for the rest of its paid time: those that the same plan has now, or else those of the cheapest one offered. Otherwise somebody would lose what they have paid for. The specification did not name this case.
- A day cannot be chosen before a plan with credits is offered, because nobody could go on then.
- Until that day you can stop it. Afterwards there is no way back in the program, because people have paid.

## When Is It Ready?

| Word | Means |
|------|-------|
| **Built** | All tests green, and still switched off |
| **Measured** | T758: two weeks of real costs, and less than 5 percent away from your provider's bill |
| **Ready to switch on** | Also the lawyer's answer (T783), prices from real costs (T784), and paying works: by hand, or 007 is tried with real money |
