# Tracker: Automatic Hosting

**Last changed**: 2026-12-29 | **State**: 🙋 everything is built that needs no real server and no real money. Two tasks are left, and both need you. **Nothing real can be bought: the program refuses it until T871.**

⬜ not begun | 🔨 in work | ✅ built, server tests green, pages not tried in a browser | 🙋 needs you

| Part | State | Tasks | What it means |
|------|-------|-------|---------------|
| Specification, plan, tasks | ✅ | | |
| The book and the limits | ✅ | 10 of 10 | No amount counts twice, and nothing is decided for you |
| Places, and a second server by hand | ✅ | 8 of 8 | You can add a server that you bought yourself |
| Your page "Servers" | ✅ | 3 of 3 | Servers, money, orders, limits, and unpaid days |
| Buying a server | ✅ | 10 of 10 | **Only with the pretend provider** |
| When something breaks | ✅ | 4 of 4 | Never a second server for one order |
| Ending and coming back | ✅ | 5 of 5 | You set the days. Notes 7 days and 1 day before. Stores come back by themselves. Servers are renewed 7 days before their end. |
| A lost server | ✅ | 3 of 3 | An alarm after 5 minutes. After 15, its stores move to free places. |
| Final checks | 🙋 | 6 of 8 | T870 and T871 need you |

## Proven or Not

| Question | Answer |
|----------|--------|
| Is a server ever bought or renewed twice? | Not in any test, also after lost answers and stops. The provider was always an invented one. |
| Does it work with the real Hostinger? | **Not known.** The connection follows their official description, and was never used with a real key. |
| Does a second real server work? | **Not known.** Tried only between two programs on one computer, through the real secure door. |
| Does the script set up a real, empty server? | **Not known.** Only its text was checked. |
| Is a moved store open again within 25 minutes? | It moves after 15 in the tests. How long it then takes to start on a real server is not measured. |
| How many visits can the main server pass on to others? | Not measured |
| What if the **main** server is lost? | Everything is lost that has no backup elsewhere. This feature does not change that. |
| Do the pages look right? | Not tried in a browser on this computer. GitHub tries some of the journeys. |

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
| **T870**: finished programs on GitHub, and one server that you buy and add by hand. The steps are in `infra/server/README.md`, "More servers for more stores". | First |
| **T871**: the Hostinger token in Dokploy, and one real purchase and renewal together | Last |

## What Happened

| Day | What |
|-----|------|
| 2026-12-29 | Ending, renewals, refunds, unpaid days, and lost servers built. Settings, privacy notes, and the guide written. |
| 2026-12-29 | Found by tests: the database keeps times less exactly, so a server looked as if it was renewed already. Now its end has to move by at least a day. |
| 2026-12-29 | Each safeguard was taken out once. Four of renewals were missed by all tests, and have a test of their own now. |
