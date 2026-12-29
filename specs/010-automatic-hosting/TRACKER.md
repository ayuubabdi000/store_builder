# Tracker: Automatic Hosting

**Last changed**: 2026-12-29 | **State**: 🔨 the book and the limits are built. **Nothing can be bought.**

| Part | State | Tasks |
|------|-------|-------|
| Specification, plan, tasks | ✅ | |
| The book and the limits | 🔨 server tests green | 10 of 10 |
| Places, and a second server by hand | ✅ server tests green; not tried with a real second server yet (T870) | 8 of 8 |
| Your page "Servers" | ✅ server tests green; built, and not tried in a browser | 3 of 3 |
| Buying a server | ✅ server tests green, pages not tried in a browser. the connection to Hostinger and a pretend one are built, and never tried with a real key. The worker saves the offers every hour. The six conditions and the steps of an order are built. **They work only with the pretend provider**, which is locked in the program. Owners are offered only plans that bring them a place, and read why, with a waiting list | 10 of 10 |
| When something breaks | ✅ server tests green, 300 random orders without a second server; pages not tried in a browser | 4 of 4 |
| Ending and coming back | 🔨 its tests are written: 8 hold already, and 9 wait | 1 of 5 |
| A lost server | ⬜ | 0 of 3 |
| Final checks | ⬜ | 0 of 8 |

## Decided by You

In full in [decisions.md](decisions.md).

| What | Answer |
|------|--------|
| Who buys | Store Builder by itself, only within limits that you set. Everything else waits for your button. |
| Money that you add by hand | Pays for a server only with your button. Customers' money is used first. |
| Grace period (BD-EXP-001) | 14 days, changeable |
| Share of plan payments for servers | **Not chosen yet.** Until then nothing can be bought. |

## Waiting for You

| What | When |
|------|------|
| The share, your tax percentage, the highest price of one server and for one month, allowed sizes and places | Before the first purchase |
| Finished programs on GitHub, a Hostinger token in Dokploy, and one real purchase together | At the end |
