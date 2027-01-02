# Measurements

**Date**: 2026-12-25 | **Text service**: `deepseek-v4.1-flash-free`, 5 requests a minute | **Pictures**: Cloudflare, free plan

All targets come from [spec.md](../specs/001-store-builder-mvp/spec.md) and were proposals. Every business used here is invented.

| Measure | Target | Result | Passed |
|---------|--------|--------|--------|
| Pages ready (NFR-012) | 95% within 3 seconds, 100 loads | 95% within 2.0 seconds, 105 of 105 within 3 | **Yes**, for public pages |
| Brand and catalog (NFR-013) | 90% within 2 minutes, 20 jobs | 90% within 117 seconds, 20 of 20 succeeded | **Yes**, narrowly |
| Edit with checks (NFR-013) | 90% within 5 minutes, 20 jobs | 90% within 283 seconds, 20 of 20 succeeded | **Yes**, narrowly |
| Publishing time (NFR-013) | 90% within 5 minutes, 20 jobs | 90% within 13 seconds | **Yes**, on the development computer |
| Publishing reliability (NFR-011) | 19 of 20 | 20 of 20 | **Yes**, on the development computer |
| One picture (FR-042) | 90% within 60 seconds | 4 to 6 seconds, five pictures | Too few to say |
| Example edits (SC-003) | 8 of 10 within two attempts | 10 of 10 at the first attempt | **Yes**, judged by checks and pictures, not yet by testers |
| Bringing everything back on an empty server (SC-305) | Within 4 hours, with the written steps only | 2 minutes 13 seconds after the server's programs were built, on 2026-12-26 | **Yes**, on the development computer with one store. A new server also needs its installation and the web addresses, about an hour. |
| Noticing that something stopped (SC-304) | 10 of 10 within 10 minutes | 6 of 6 parts, after 9 seconds to 5 minutes | **Yes**, with a watcher that looks every few seconds. With GitHub's timer it is not measured. |
| New pages on a slow phone connection (NFR-303) | Text readable within 5 seconds at 400 kilobits a second | 0.5 to 2.4 seconds, 12 pages three times each, on 2026-12-27 | **Yes**, on the development computer |
| Paying page and delivery information on a slow phone connection (NFR-404 of 005) | Readable within 5 seconds at 400 kilobits a second | 0.6 seconds, three times each, on 2026-12-28 | **Yes**, on the development computer |
| First page, all products, and a product with 5 photos on a slow phone connection (NFR-409 of 005) | Readable within 5 seconds at 400 kilobits a second | Text after 3.8 to 3.9 seconds. **The big photo of the product only after 13.4 seconds.** | **Text yes, the big photo no** |
| Journey of a new user (SC-001) | Under 30 minutes | Not measured | Needs five people |
| Users who finish alone (SC-002) | 4 of 5 | Not measured | Needs five people |

## How each was measured

- **Pages**: `tests/evaluation/page_times.cjs` opened seven public pages of the real server 15 times each, in Chrome, always as
  a first visit, over the owner's own connection. Pages behind the sign-in were not measured on the server.
- **Slow connection**: `tests/evaluation/slow_pages.cjs` opened the account, legal, and contact pages in Chrome at 400 kilobits a second, with
  400 milliseconds before each answer, always as a first visit. The number is when the biggest text or picture was there. The speed was
  imitated, and the computer is faster than a phone. The operator's pages were not measured.
- **Slow connection in a store**: `tests/e2e/speed.spec.ts` with a new store with real orders, where every product had five photos of
  1024 pixels and 52 to 297 KB, as large as real ones. All pictures are sent in full size, also where they are shown small.
- **Brand and catalog**: `tests/evaluation/jobs.py generate 20`, with the real text service and recorded marketplace results. A
  real marketplace search adds a few seconds. Two of the 20 catalogs had 5 products instead of 6, because the recorded
  results have few candle gifts. The owner is then told, and can widen the plan, go on, or use samples.
- **Edits and designs**: `tests/evaluation/run.py`, in two complete rounds. The slow edits, up to 384 seconds, were in the first
  round, while the computer was also running all tests. In the second round, 90% took at most 126 seconds.
- **Publishing**: `tests/evaluation/jobs.py publish 20` started real stores in real containers, with two versions that replace
  each other. The server uses stronger isolation (gVisor), so it needs longer there.

## Smaller photos (2026-12-28)

The same store, photos, and slow connection as before (400 kilobits a second), with `tests/e2e/speed.spec.ts`. The target is 5 seconds.

| Page | Before | A store from before | A new store |
|------|--------|---------------------|-------------|
| Big photo of a product | 13.4 s | 5.6 s | **3.6 s** |
| Everything on that page | 1,644 KB | 941 KB | 694 KB |
| Everything on the first page | 971 KB | 712 KB | 615 KB |

A store from before gets smaller photos without being published again, but its pages still load several of them at once. Publishing
it again gives it the rest.

## Scores of the Design and Code agents

The latest round, with the cart in every store, had no failed attempt:

| Group | Right | Time for each |
|-------|-------|---------------|
| A design for a new store | 3 of 3 | 5 to 11 minutes |
| Edits | 10 of 10 | 1 to 2.5 minutes |
| "A look of its own", asked later | 1 of 1 | 4 minutes |
| Forbidden requests, which must be refused | 3 of 3 | under 20 seconds |

It used about 720,000 tokens. New stores have no time target. Over four rounds, 11 of 12 designs worked, and took 4 to 21
minutes. The service sometimes goes silent or stops halfway, which is the main reason for the slow ones. A store whose
design fails keeps the standard design, and its owner can ask again. Earlier rounds are in
[research.md](../specs/001-store-builder-mvp/research.md).

## What these numbers do not show

- Several owners at once. The text service allows 5 requests a minute for everybody together, so two people wait longer.
- Real marketplace searches at this scale, because each one costs a credit.
- The quality of texts and designs in the eyes of other people.

## Waking a store that sleeps

Measured on 2026-12-28 on the development computer, for Release 5 (T705 of `specs/006-complete-product/tasks.md`). The target is
5 seconds until the first page is there. It was the example store, without products, in a sandbox with the limits of a published store.

| How it starts | First page there | Tried |
|---------------|------------------|-------|
| Built again, as today | 17.7 seconds | Once |
| From its finished files, 4 MB packed | 1.8 to 2.0 seconds | 5 times |

**This was without gVisor, so it does not show yet that the target is met.** The real server uses gVisor, which is slower: opening
a store took 6 to 10 seconds without it, and 40 seconds with it on a busy computer (`specs/001-store-builder-mvp/research.md`).
Memory was not measured. The owner decided to stop before measuring with gVisor.

## Beginning AI work with credits

Measured on 2026-12-28 on the development computer (T782 of `specs/008-credits/tasks.md`): 100 pieces of work each way, in turn, and only
the part that saves them. The target is at most 0.2 seconds more.

| | Middle | 95 of 100 below |
|---|--------|-----------------|
| Without credits | 4.5 ms | 5.9 ms |
| With credits | 9.8 ms | 12.7 ms |

So credits add about **0.005 seconds**. Many owners at the same moment, and the real server, were not measured.

## How many page views one store can take

Measured on 2027-01-01 (T1015 of `specs/015-traffic-and-plans/tasks.md`) on the development computer: a laptop with an Intel Core
i7-1185G7 and 16 GB, where Docker had 8 processors and 2 GB. Two invented stores ran in real boxes. People opened pages of one,
more and more each second, 8 seconds for each step, until pages were slow (95 of 100 within 3 seconds), failed, or fewer were shown
than asked for. Somebody looked at the other store all the time. `tests/load/here.py` does all of it.

**This is not the real server.** The pretended visitors ran on the same computer and took power away from the stores. The boxes ran
without gVisor. Only pages were opened, not their photos and files, which a real visitor also needs.

| | `TRAFFIC=off` | `TRAFFIC=on` |
|---|---|---|
| Page views a second that went well | 40, 39, 30, 20 (four times) | 228 and 240 (two times) |
| The same for a minute | about 1,200 to 2,400 | about 13,700 to 14,400 |
| A usual page at 20 a second | 0.06 to 0.59 seconds | 0.004 seconds |
| The neighbor's page, alone | 0.08 to 0.11 seconds | 0.006 to 0.011 seconds |
| The neighbor's page, at the last step that went well | 0.09 to 0.16 seconds | 0.01 and 0.12 seconds |
| The neighbor's page, when it was too much | 0.28 to 1.39 seconds | 0.55 and 0.64 seconds |
| 45 orders at the same moment, while many looked | 30 went through, 15 were refused (two times) | all 45, with the right price (two times) |
| The slowest of these orders | 4.3 and 5.2 seconds | 6.7 and 9.2 seconds, beside about 7 times as many pages |

Two of the four measurements with `off` had today's limit of 3,000 visits a minute taken away. It made no difference, because pages
were slow before the limit was reached.

Against the targets of the specification:

- **SC-1401, 10 times as many: not proven.** It was about 7 times on average, and between 6 and 12.
- **SC-1402, a neighbor at most 20 percent slower under the heaviest load: missed.** When it was too much, the neighbor needed about
  half a second instead of a hundredth. Nobody at the neighbor was refused.
- **SC-1403, orders: all 45 went through.** 50 at the same moment, with their numbers, are in `test_busy_store.py`.

With `on`, at 320 a second, 80 and 183 visitors could not connect at all, and only 14 saw the waiting page. So the waiting line protects
the box of a store, but not the one program in front of all stores. That this program is what was full is likely, and not measured.
