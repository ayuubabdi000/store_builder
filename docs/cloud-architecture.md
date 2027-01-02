# Cloud Architecture

**Date**: 2027-01-01 | **State**: agreed in parts with the owner. What is new here is **not built**, and needs a specification first. For traffic and the three plans it is
`specs/015-traffic-and-plans/spec.md`, approved on 2027-01-01.

## Decided by the Owner

| What | Decision |
|------|----------|
| Visitors | **Unlimited in every plan.** Nobody pays for each visit, and no store is closed because it is popular. Traffic is managed instead. |
| What owners buy | Guaranteed power: **Shared**, **Reserved**, or **Own store server** |
| Paying | Only crypto, and no company that asks for an ID |
| Domains | Customers buy them inside Store Builder, through Porkbun (`specs/014-hosting-and-domains`, waits for the owner's yes) |

## The Three Plans

| | Visitors | Power | Bought how |
|---|----------|-------|------------|
| **Shared** | Unlimited | A guaranteed share, and more while others do not need it | In the plan |
| **Reserved** | Unlimited | More, and it always belongs to this one store | In a bigger plan, only while there is really space |
| **Own store server** | Unlimited | A whole server for this one store | The owner asks, a price is agreed and paid, and only then the server is bought |

The page with the plans says honestly: "Unlimited visitors. Speed depends on your plan." Names and prices are the owner's.

## How Traffic Is Managed

| Step | What happens | Today |
|------|--------------|-------|
| 1. Less work | Cloudflare delivers photos and files. Pages are remembered for a few seconds. | Not built |
| 2. Fair sharing | Each store has its share of power | In part: fixed limits for each store |
| 3. Borrowing | A busy store uses what others do not need | In part: up to the same fixed limit for every store |
| 4. Moving | A busy store moves to a server with space | In part: only when a server is lost |
| 5. Waiting line | New visitors wait a moment, and people who are paying go first | Not built |

- The fixed limit of 3,000 requests a minute for each store goes away **only when these steps are there**. Until then it protects the other stores.
- A limit for a **single visitor** stays, against attacks and robots.
- A paid order never waits behind somebody who only looks.

## The Parts

| Part | What it does | Today |
|------|--------------|-------|
| Cloudflare, in front of all stores | Photos, files, and protection against attacks | Not built. The privacy text must name it. Counting visitors and the limit for a single visitor must then read the visitor's address from it. |
| Main server | Pages for owners, orders, plans, AI work, the database, and all keys | Runs |
| Store servers | Only show stores. No database, no keys. | Built, not tried with a real one |
| Own server of a big store | Like a store server, for one store. Visits do not go through the main server. | Not built |
| Outside services | DeepInfra, Cloudflare, Lettr, Porkbun | Each can be replaced |

Orders, payments, and stock always go to the main server, so that nothing is sold twice.

## Not Decided Yet

| What | Suggestion |
|------|------------|
| Where the backup goes | A small server of another company. Only locked copies. **Before the first real customer.** |
| Space for a sudden rush | Keep some places free at the beginning, and an empty server later |
| How long the main server is paid in advance | Longer than one month |
| How much power "Shared" and "Reserved" guarantee | After a test with real traffic |

## Known Weak Points

- If the main server stops, all stores stop. A second main server is for much later.
- Servers are bought by hand, so a new one is not there within minutes.
- Nobody has measured how many visits one store or the main server can take.
- **Found on 2027-01-01**: Cloudflare wants payment information for customers' domains, and may limit free accounts that send mostly
  pictures. So the plan of 015 keeps copies on our own server first. Cloudflare comes only if the traffic test shows that it is needed.
