# Tracker: Better Sourcing

**Last changed**: 2026-12-30 | **State**: 🙋 everything is built, and all 35 tasks are done. Whether the new order of suppliers is better waits for a person who chooses.

⬜ not begun | 🔨 in work | ✅ built, server tests green, pages not tried in a browser here | 🙋 needs you

| Part | State | Tasks | What it means |
|------|-------|-------|---------------|
| Specification, plan, tasks | ✅ | | |
| Setup | ✅ | 2 of 2 | API.SH was asked 6 times, and answers as described |
| 1. Close the gap | ✅ | 2 of 2 | Helpers do not see suppliers or purchase prices |
| 2. Better suppliers first | 🙋 | 9 of 9 | Facts, a fixed order, filters, and one sentence that says why. The 20 real searches wait for somebody who chooses. |
| 3. The real cost | ✅ | 10 of 10 | What you earn on one piece, and a question before every loss |
| 4. Weekly looks | ✅ | 6 of 6 | Dearer, lost money, gone, or another product, with one message a day |
| Final checks | ✅ | 6 of 6 | |

## Proven or Not

| Question | Answer |
|----------|--------|
| Are the sums right? | 20 were worked out by hand, and all are right to the cent (SC-1002). |
| Can somebody sell with a loss without reading it? | Not by changing a price, approving, lowering, a new or changed code, or a table (SC-1003). **Not asked**: when a price is changed while a code runs, whether both together are too low. |
| Can shoppers, helpers, or other owners see a cost? | No page shows one in the tests (SC-1006). A helper who tries many prices can still find out roughly where the cost lies, because low ones are refused. |
| Does any price or product change by itself? | Not in any test |
| Is a price that rose told within 8 days? | Yes in the tests, while the monthly limit is not used up (SC-1004) |
| How many looks do 20 products need? | At most 89 in a month of 31 days (SC-1005) |
| Do the real answers of API.SH have these facts? | **Yes**, seen on 2026-12-30 in one search and one product of each marketplace (research.md, R1). A weight was not seen yet. A missing fact is shown as "not known". |
| Is the new order better than the old one? | **Not proven.** Claude chose the new order in 9 of 20 pairs, and 14 are the goal (SC-1001). That is only a hint, because Claude wrote the new order. A person has not chosen yet. |
| Do the exchange rates really come? | One real answer was read on 2026-12-30, and the program could use it. Reading it every day on the server was not seen yet. |
| Does a new owner understand it within a minute? | **Not known.** It needs five people (SC-1007). |
| Do the pages look right? | Not tried in a browser on this computer. GitHub tries the journey "numbers, search, cost, loss, look now" (`tests/e2e/costs.spec.ts`). |

## Waiting for You

| What | Cost |
|------|------|
| Somebody who chooses between two lists 20 times, on the page in `docs/scores/`, which is not in the repository | Nothing |
| Asking API.SH in writing whether their data and photos may be used commercially | Before the first real customers |
| Five people who have never sold anything | |
| An email service. Without one, owners read changes only on their pages. | |
| A Somali speaker for the new texts (`docs/somali-texts.md`, 190, 198, 851, and 852) | |

## What Happened

| Day | What |
|-----|------|
| 2026-12-29 | Specification and plan approved. Parts 1 and 2 built. |
| 2026-12-30 | Parts 3 and 4 built, and merged with pull request 5. |
| 2026-12-30 | GitHub found an old test that sells something for one cent. The program was right to ask, and the test was corrected. |
| 2026-12-30 | Found by tests before anything was sent: the address of "look now" also caught the one for tables. |
| 2026-12-30 | API.SH was asked 6 real questions. Two small things were improved: 1688 names the smallest order, and old delivery dates are not kept. |
| 2026-12-30 | GitHub found a browser test with an old sum in it. The order of suppliers from part 2 had put another product second. The page was right. |
| 2026-12-30 | All 2,745 server tests green on this computer. |
| 2026-12-30 | Each of 58 safeguards was taken out once. No test noticed 8 of them. 6 have tests of their own now: the monthly limit, two workers at once, and one message a day. "Told only once" and a wrong exchange rate are each guarded twice, so one of the two alone changes nothing. No mistake in the program was found by it. |
| 2026-12-30 | 20 real searches made with 40 calls, for comparing the old and the new order. |
| 2026-12-30 | You decided that 1688 is not searched any more. Products that stores already took from it stay. The page for comparing both orders was made again with Alibaba only, without new calls. |
| 2026-12-30 | Claude chose between the 20 pairs, as the owner asked, without opening the key first: 9 for the new order, 11 for the old one. The new order ignores how large the first order must be, and puts paid places far down, also those of good suppliers. |
