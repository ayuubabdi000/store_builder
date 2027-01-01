# Research: Traffic Without a Visitor Limit, and Three Plans

**Date**: 2027-01-01. Read in our own code and in Cloudflare's documentation. Nothing was measured or tried.

## How a Visit Travels Today

1. Traefik passes the closed connection on to Caddy, which has the certificate, and Caddy to `store-builder-shops` (`deployments/gateway.py`).
2. That program asks the database which version the address shows, and whether the store is closed: **two to three questions for every request**, also for a small file.
3. It sends the request through a pipe into the store's box. `next start` makes the page, and asks for products through the same pipe, which is **one more question to the database for each page**.
4. Photos come from the database, in the size that was asked for.
5. Above 3,000 requests a minute for a store, or 1,500 for a visitor, the answer is "busy" (`core/limits.py`).

**What helps us**: a store never learns cookies or addresses (`ASKED` in `previews/pages.py`). So its pages **cannot** be personal, and the same page is right for everybody. The cart, orders, and private pages are answered by our own code (`/shop-api/`, `/-/`), never by the store.

## Decisions

### R1. Finished pages are kept in the memory of the program that shows stores
- **Decision**: `deployments/kept.py`. The key is the version that is shown, the host, the path with its question, and the few headers that change a page. Kept for 10 seconds, at most 128 MB in total and 16 MB for one store, the oldest go first. Only complete answers with status 200.
- If 1,000 people ask at the same moment, one page is made and all get it. The others wait for it.
- Design files never change within a version, so they are kept for an hour.
- `accept-language` is no longer passed on to published stores, because it would make a copy for each language setting. A store has one language.
- **Rationale**: no new program, no new company, and the right answer for a customer's own domain too.
- **Alternatives**: a cache in Caddy (an extra module to build and trust), Redis (a new program for what one process can hold), Next.js's own cache (it lies inside the store's box, where code is untrusted, and would still need the pipe).

### R2. What an address shows is remembered for 5 seconds
- **Decision**: which version, and whether the store is closed, in one question, kept for 5 seconds. If the database does not answer, nothing older is used.
- **Rationale**: closed, blocked, and deleted stores disappear after at most 5 seconds from here, and kept pages of theirs are never asked for again. The limit is one minute (FR-1406).

### R3. Photos are kept in memory too
- **Decision**: the same store of copies, for 60 seconds, at most 64 MB. A removed photo is gone within a minute.
- Browsers keep a photo for a day, as today. Nobody can call that back. The one minute of FR-1406 counts for copies on our side, not for what a visitor has already loaded.

### R4. Cloudflare in front is **not** part of the first version
- **Found in its documentation**:

| Fact | Source | Meaning |
|------|--------|---------|
| The free certificate covers `name.example.com`, not `name.shops.example.com` | [Limitations](https://developers.cloudflare.com/ssl/edge-certificates/universal-ssl/limitations/) | Today's addresses of stores do not work with it. Stores would need a domain of their own. |
| Customers' domains: "Non-enterprise: Enter payment information" | [Enable](https://developers.cloudflare.com/cloudflare-for-platforms/cloudflare-for-saas/start/enable/) | Against "only crypto" |
| Customers' domains without `www` only in the Enterprise plan | [Plans](https://developers.cloudflare.com/cloudflare-for-platforms/cloudflare-for-saas/plans/) | `aminashop.com` itself would not work |
| It may limit accounts that serve "a disproportionate percentage of pictures" | [Terms](https://www.cloudflare.com/service-specific-terms-application-services/) | An address only for photos could be switched off |
| The domain's name servers would move to Cloudflare | its setup guide | Other websites on the same domain would move with it |

- **Decision**: build and measure without it. It is added later only if the test shows that photos and files are the limit, and then only for the stores' free addresses, on a domain of their own.
- **Cost of this decision**: less protection against a large attack, and all photos go through your server. A first visit loads about 0.6 to 0.7 MB (measured on 2026-12-28), so a million first visits are about 0.7 TB. How much traffic the present server may send is not known, and is read in Hostinger's page.

### R5. Power is counted in copies
- **Decision**: a store with reserved power runs **several copies of itself**, and takes as many places. "How much power Reserved is" is one number: the copies. It has no value until the operator chooses it.
- **Rationale**: one store mostly uses one processor at a time, so a larger box would help little. Copies also use more servers later. The limits of a box, the Runner, and its safety stay as they are, and "never sold twice" is the present counting of places.
- **Alternatives**: larger boxes (new rights for the Runner, little gain), a promise of processor time (cannot be counted).

### R6. Fair sharing exists, and is measured
- **Found**: every box has the same weight (`--cpu-shares=256`), and may use up to two processors that nobody else needs. Our own programs weigh four times as much. So sharing and borrowing work in the system already.
- **Missing**: our own program in front handles all stores in one line. **Decision**: each store gets at most 8 pages in work at once for each copy, so that one store cannot fill the line.

### R7. Starting beside, then changing over
- **Found**: when a store's place changes today, the old copy stops at once and the new one starts after it. That is a break.
- **Decision**: `Shops` keeps the old copies until the new ones are ready. It is the same version, so nobody sees two. This is used for moving, for more, and for fewer copies.
- A place that moves counts on both servers until it is done, and gives up after 10 minutes.

### R8. When a store moves
- **Decision**: after 10 minutes above 70 percent, the store with the most work and without reserved power moves to the server with the most space, if that server stays below 70 percent and has a free place. One move at a time, and the same store at most once in an hour.

### R9. The line
- **Decision**: a page that is kept needs no line. Otherwise, if 8 pages for each copy are in work and 40 more wait, a **new** visitor gets a small page of our own (503, with "come back" for search engines), which asks again every 5 seconds with some chance added, so that not all come at once.
- Who was let in gets a signed mark for 15 minutes. It holds a time and the store, nothing about the person.
- Whoever has a cart does not wait. Since anybody could pretend to have one, 40 more such visitors may wait inside, and then the cart is really looked up.
- **Alternatives**: a line in the database with a number for each person. Fairer, but it makes the most work exactly when there is too much.

### R10. Today's limit for a store goes last
- **Decision**: a setting `TRAFFIC=off|on`, off at the beginning. Off means exactly today, with the limit of 3,000 (FR-1412, FR-1425). On means R1 to R9 without that limit. The limit for a single visitor stays in both.

### R11. An own store server, in two steps
- **Now**: a server can be marked for one store. No other one is ever put there, and the store gets as many copies as fit.
- **Later**: its visitors reach it directly, without the main server. That needs a program with certificates on that server, and a way for orders to the main one. **It is planned when the first customer asks** (Story 5, P3), because nobody can test it before there is a second server.
- Until then, the plan may be offered only as a request, and the page says nothing about the main server.

### R12. The test
- **Decision**: `tests/load/` with our own small program in Python, from packages that we have. It opens pages like a person, and orders in between. It accepts only `localhost`, `.localhost`, `.test`, and the address of the test copy, and only a copy that says that it is one.
- It runs from another computer than the one that it tests, otherwise it measures itself.

## Open Questions

1. How much traffic the present server may send in a month (the owner reads it at Hostinger).
2. Whether the one program in front is fast enough. If not, it runs several times. Then the limits and the kept pages are counted for each of them. Decided after the test.
3. Nothing is known yet about speed with gVisor under load.
