# Tracker: Traffic Without a Visitor Limit, and Three Plans

**Last changed**: 2027-01-01 | **State**: 🙋 everything is built and checked here. One test on a real server needs you. Nothing changes until you set `TRAFFIC=on`.

⬜ not begun | 🔨 in work | ✅ built, server tests green | 🙋 needs you

| Part | State | Tasks | What it means |
|------|-------|-------|---------------|
| Specification, plan | ✅ | | Approved on 2027-01-01, without Cloudflare at the beginning |
| Task list | ✅ | | Approved on 2027-01-01 |
| 1. Pages are remembered | ✅ | 7 of 7 | A page that many people open is made once in 10 seconds. Today's limit for each store is still there. |
| 2. Fair sharing and the line | ✅ | 7 of 7 | No visitor limit any more, once you switch it on. With it, the database change T1016. |
| 3. The traffic test | ✅ | 3 of 3 | First numbers are there. Two targets are missed or not proven. We look at them together. |
| 4. Copies and moving | ✅ | 5 of 5 | A store can run as several copies, and get more or another server without being offline |
| 5. Plans with reserved power | ✅ | 6 of 6 | Owners can buy it, as soon as you decide how much it is |
| 6. Own store server | ✅ | 3 of 3 | A big customer can ask for one. You name a price, and give the server after the payment. |
| Final checks | 🙋 | 6 of 7 | The traffic test on a real server needs you (T1036) |

## Waiting for You

| What | When |
|------|------|
| How much traffic your server may send in a month (Hostinger) | Any time |
| A server for the real traffic test (T1036) | At the end |
| The number of copies for "Reserved", and the prices | After that test |

## Not Proven

| Question | Answer |
|----------|--------|
| Are fewer pages made? | Yes, with a pretended store: 1,000 visits at once made one page |
| How many page views does a store take now? | On this computer 228 to 240 a second, before 20 to 40 (`docs/measurements.md`). **On the real server: not measured.** |
| Does one store slow another? | Yes, when the program in front of all stores is full: half a second instead of a hundredth. **Target missed.** |
| Does everybody see the waiting page when it is too much? | **No.** Most of those who were too many could not connect at all. |
| Does it work with a real store in its box? | Yes, in the traffic test, with one copy. Several copies and moving were tried only with pretended boxes. |
| How much faster is a store with reserved power? | **Not measured.** The numbers above show that the program in front fills up first, so more copies may help less than one thinks. |
| Does moving work with a real second server? | Not tried. There is no second server yet. |
| Do the new pages work in a browser? | Looked at on this computer, also at the width of a phone. The browser test `traffic.spec.ts` is written and **has never run**. GitHub runs it. |
| Do people understand "Unlimited visitors. Speed depends on your plan."? | Not asked. It needs five people (SC-1407). |
| What is different with the switch on? | Closing, opening, and changing a store shows after up to 5 seconds, and a changed price after up to 10. Orders always use the real price. |

With the switch on, a store takes up to 600 orders a minute, before 30. Until now, many orders at the same moment in one store could
also get in each other's way, and some were refused. That is repaired, with the switch on or off.

**What the final checks found, and what was repaired**

- The operator's new page showed the names of stores. They need a reason, so it shows the address and the owner's email now.
- The privacy page of each store named only one cookie. In a rush there is a second one, and now it is named.
- If more reserved power was sold than there is room for, the last places were kept for everybody and given to nobody.
- The program that shows stores could hang when it was switched off, if a store in it had failed.
- 31 protections were taken away one at a time in a copy, and a test noticed each of them. Three tests had to become stricter first.

**How steps 4 to 6 work**

- "Reserved" is a number of copies of a store. You choose it on the page "Servers". Until then, nobody can buy it.
- What was sold is kept free. New stores of others cannot take it. If it is gone all the same, the payment counts, and the store waits and gets it by itself.
- A store that moves runs on both servers for a moment. The old copies stop only when all new ones are ready. After 10 minutes without success, it stays where it was.
- The busiest store leaves a server that was above 70 percent for 10 minutes. This needs `TRAFFIC=on`, because only then is counted who is busy.
- An own server is paid by hand, and you confirm it. Paying for it on the page of ChainPayments is not built. Buying the server is always your step.
- Visitors of an own server still come through the main server. The direct way gets a plan when the first customer asks.

**Decided by the owner on 2027-01-01**: the program in front of all stores stays one program for now. It is looked at again after the test on
a real server (T1036), or when a store really gets that busy. Until then, the two targets above stay missed.

With the switch on, six older tests fail as expected: three want the old limits, and three want a store to close or open at once.

Every number of visitors in our talks before this test was calculated.
