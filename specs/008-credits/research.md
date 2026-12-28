# Research: Credits

What was found in this project on 2026-12-28, and what was decided from it.

## What Is Known About Costs

| Work | Use | Where it was measured |
|------|-----|-----------------------|
| Plan, brand, 4 products, and layout | 15,585 tokens, 9 calls | Once, with recorded products (`research.md` of 001) |
| Design change | About 610,000 tokens for 17, so about 36,000 each | One round of examples (the same file) |
| Picture | About 104 units, with 10,000 free ones a day | `research.md` of 001 |
| Search | 1 credit of the search service for each call. $1 for 1,000 on a paid plan, from $50 a month | The same file |

**Not known**: the price of tokens at your provider, what input and output cost apart, how far single jobs are from the average, and how often work fails with real owners. So **measuring comes first** (Phase 2), and it can begin before anything of credits is visible.

## Decisions

### A fixed price for each kind of work

- **Decision**: a price list in whole credits. No price depends on the tokens of a single job.
- **Rationale**: owners can decide before they press (FR-701). You carry the difference between cheap and dear jobs, and the most that a job may use limits it (FR-714).
- **Alternatives considered**: charging exact use, as services for programmers do. Owners cannot know beforehand what it will cost.

### Purses with an end, and a list that is only added to

- **Decision**: each account has purses: one for each month, and one for each purchase or gift, each with an end. Beside them is a list of all changes. Both are saved in the same transaction.
- **Rationale**: "monthly first, then the one that ends the soonest" needs the ends. The list proves the sum (FR-705), and explains each change to the owner.
- **Alternatives considered**: only one number (nobody could explain it), and only the list (adding all up each time, and no simple protection against spending twice).

### Holding and charging where it is done today

- **Decision**: `Take` in `enqueue` and `UsageData.settle` get a sister, `Hold`, for credits. Work starts and is settled in the same places.
- **Rationale**: these places are tested with 20 at the same moment, with failures, cancelling, and stops.
- **Alternatives considered**: a service of its own that is asked before and after. Then a stop in between could lose credits.

### Monthly credits are written down when somebody pays

- **Decision**: confirming a payment writes one entry for each month: when it begins, when it ends, and how many. A timer, and also each look at the purses, opens those that are due.
- **Rationale**: several months, paying early, and changing the plan all become the same simple case. Each entry has a number of its own, so it is opened once.

### Purchases in collections of their own

- **Decision**: `credit_payments` and `credit_checkouts`, with the same rules and the same code as `plan_payments` and `checkouts`.
- **Rationale**: after going back to the version before (FR-531 of 006), the older program would take a purchase of credits for a plan, and begin one. In a collection that it does not know, it cannot.
- **Alternatives considered**: a field `buys` in the present collections.

### Money for costs in millionths of a dollar

- **Decision**: whole numbers of a millionth of a dollar. A picture costs about 1,100.
- **Rationale**: one token costs far less than a cent, and floating numbers would not be exact (NFR-701).

### An example store that is a real store of yours

- **Decision**: you choose one of your own published stores as the example. It shows everything, and its ordering page says that it is an example.
- **Rationale**: it is always like the real thing, and needs no second kind of store.
- **What it costs**: **one of your 6 places.** If you do not want that, story 7 can wait, because nothing else needs it.
- **Alternatives considered**: pictures of a store (free, but nobody can click through it).
