# Feature Specification: Traffic Without a Visitor Limit, and Three Plans

**Feature Branch**: `015-traffic-and-plans` (no branch was made; the work goes on in `main`)

**Created**: 2027-01-01

**Status**: Approved by the owner on 2027-01-01, with all numbers in ***bold italics***. Nothing is built.

**Input**: "some stores may have small traffic while others might have millions", "i dont want to limit vistors i want to manage traffic only", "Yes, use these three", and "write the spec for traffic and the three plans". The agreed picture is in [cloud-architecture.md](../../docs/cloud-architecture.md).

## In Short

Every store may have as many visitors as come. Instead of closing a busy store, Store Builder spreads the work: copies of photos and pages are kept close at hand, free power goes to whoever needs it, and only if nothing else helps do new visitors wait a moment.

Owners can buy power that is always theirs: **Shared**, **Reserved**, or **Own store server**.

**The one rule**: a busy store never slows down the others, and a person who is ordering always goes first.

### What Exists, and What Is New

| Part | Today | Story |
|------|-------|-------|
| A store above 3,000 requests a minute shows "This store is very busy" | ❌ Must go, but only when the rest is there | 1 |
| Keeping photos and design files in the visitor's own browser | ✅ | 1 |
| Keeping copies for all visitors, in front of the servers | ❌ | 1 |
| Keeping finished pages for a few seconds | ❌ Each visit asks the database | 1 |
| Using processor power that is free, up to a fixed limit | ✅ The same limit for every store | 2 |
| Moving a store to another server | 🔨 Only when a server is lost | 2 |
| A waiting line | ❌ | 3 |
| Plans with months, stores, credits, and crypto | ✅ They say nothing about power | 4 |
| Store servers that are added by hand | ✅ Built, not tried with a real one | 5 |
| One store on several servers, or on a server alone | ❌ | 5 |

### What You Must Know First

1. **Unlimited visitors is not unlimited power.** A very busy "Shared" store stays open, but can get slower. The page with the plans says so.
2. **Nobody has measured yet** what one store or the main server can take. So this specification promises no number of visitors, and the first real number comes from the test in Story 6.
3. **Cloudflare would stand in front of all stores.** Its free plan does not count traffic ([source](https://blog.cloudflare.com/cloudflares-commitment-to-free)), and includes 100 domains of customers, then $0.10 a month for each ([source](https://developers.cloudflare.com/cloudflare-for-platforms/cloudflare-for-saas/plans/)). It sees the visits of shoppers, so the privacy text must name it. **Found by the plan**: it wants payment information for customers' domains, so it is not part of the first version.
4. **Six stores fit on your server today.** Reserved power takes places away from them.
5. **If the main server stops, all stores stop.** This feature does not change that.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Many visitors, and the store stays open (Priority: P1)

Amina's video becomes famous, and thousands of people open her store in an hour.

**Why this priority**: It helps every store at once, and costs least.

**Independent Test**: Let many pretended visitors open one store, and compare how often the database is asked and how fast pages are, before and after.

**Acceptance Scenarios**:

1. **Given** 1,000 people who open the same product within 10 seconds, **Then** the product is read from the database at most ***5*** times.
2. **Given** a changed price, text, photo, or stock, **Then** visitors see it after at most ***10 seconds***.
3. **Given** an old price on a page that is still open, **When** the person orders, **Then** the real price and stock count, and they see the change before they order.
4. **Given** a store that is closed, blocked, or deleted, **Then** none of its pages and photos are shown any more after at most ***1 minute***, also no kept copies.
5. **Given** the cart, an order, or a private page, **Then** it is never kept for another visitor.
6. **Given** that Cloudflare is switched off or does not answer, **Then** it can be taken out of the way, and the stores work without it.

---

### User Story 2 - One busy store harms nobody (Priority: P1)

Amina's rush does not slow down Yusuf's small store on the same server.

**Why this priority**: Without it, unlimited visitors for one means a broken store for another.

**Independent Test**: Put heavy load on one store, and measure another one on the same server.

**Acceptance Scenarios**:

1. **Given** one very busy store, **Then** pages of the others need at most ***20 percent*** longer than before.
2. **Given** power that nobody uses, **Then** the busy store may use it, and gives it back at once when others need it.
3. **Given** a server that stays above ***70 percent*** for ***10 minutes***, **Then** the busiest store that has no reserved power moves to a server with space, without being offline, and the operator gets one message.
4. **Given** no server with space, **Then** nothing moves, and the operator reads that a new server is needed.
5. **Given** a single visitor who asks for thousands of pages a minute, **Then** only this visitor is stopped.

---

### User Story 3 - A short line instead of a closed door (Priority: P2)

There is no free power left, and more people come.

**Why this priority**: It is the last step, and rarely needed when Stories 1 and 2 work.

**Independent Test**: Load a store beyond everything that is free, with some people in the middle of an order.

**Acceptance Scenarios**:

1. **Given** that a store cannot take more, **When** somebody new comes, **Then** they see a page in the store's language that says that they wait, and it goes on by itself.
2. **Given** somebody with a full cart or in an order, **Then** they never wait in this line.
3. **Given** somebody who was let in, **Then** they do not wait again for ***15 minutes***.
4. **Given** a search engine, **Then** it is told to come back later, so that the store is not forgotten.

---

### User Story 4 - Buy power with the plan (Priority: P1)

Amina wants her store to be fast also while others are busy, and chooses "Reserved".

**Why this priority**: It brings the money that pays for the power.

**Independent Test**: Choose each plan with a test payment, and look at what the store really gets.

**Acceptance Scenarios**:

1. **Given** the page with prices, **Then** each plan says "Unlimited visitors. Speed depends on your plan.", and in plain words what Shared, Reserved, and Own store server mean.
2. **Given** a plan with reserved power, **When** the payment is proven, **Then** the owner chooses which store gets it, and it has it within ***10 minutes***, at the same address and with the same design.
3. **Given** that no server has space for it, **Then** it cannot be bought, and the page says "not available yet". The operator is told that somebody asked.
4. **Given** that the space is gone between choosing and paying, **Then** the payment is not lost: it waits for space, and both the owner and the operator read so.
5. **Given** that the plan ends or is changed to a smaller one, **Then** the store goes back to "Shared", stays online as long as today's rules say, and loses nothing.
6. **Given** an owner with a shared store that is often busy, **Then** they read once a ***week*** at most that "Reserved" would help, without pressure and without a closed store.

---

### User Story 5 - A server for one store alone (Priority: P3)

A well-known shop wants a server that nobody else uses.

**Why this priority**: Only few will ask, and it costs real money. It is built when the first customer asks.

**Independent Test**: Add a server by hand, give it to one store, and order something there.

**Acceptance Scenarios**:

1. **Given** the page with plans, **Then** an own store server can only be asked for, not bought with a button.
2. **Given** a request, **When** the operator has named a price, and the payment is proven, **Then** the operator buys the server by hand and gives it to this store.
3. **Given** an own store server, **Then** no other store is ever put there, and its pages do not pass through the main server. *(The plan, R11: the second half is built when the first customer asks.)*
4. **Given** an order in this store, **Then** it is checked and saved by the same backend as all others.
5. **Given** that this server stops, **Then** the store runs on a shared server after at most ***25 minutes***, if there is space.
6. **Given** the plan's text, **Then** it says that orders run on the shared system, and that the owner gets no login to the server.

---

### User Story 6 - Know what it can take (Priority: P1)

The operator wants to promise only what is true.

**Why this priority**: Without numbers, nobody can set a price or the size of "Reserved".

**Independent Test**: Run the test on a copy with invented stores, never on the real website.

**Acceptance Scenarios**:

1. **Given** the test, **Then** it says how many page views a minute one shared store, one reserved store, and the main server take, until pages need more than ***3 seconds***.
2. **Given** the operator's page "Servers", **Then** it shows how full each server is, which stores are busiest, and when somebody last had to wait in line.
3. **Given** the numbers, **Then** they are written down with the day and the kind of server, before prices are set.

---

### Edge Cases

- **An attack looks like success**: a single visitor is stopped. Against very many at once, Cloudflare helps, and the line protects the other stores.
- **Visitors are counted**: pages that come from a kept copy count too, so that the owner's numbers stay right. Nobody is followed.
- **The address of a visitor**: with Cloudflare in front, all visits come from Cloudflare. The limit for a single visitor must still see who is who, and nobody may be able to pretend.
- **The last piece of a product**: two people see it, and only one can order it, as today.
- **A store has reserved power, and its server is lost**: it is moved first.
- **Two stores on one server become famous together**: both share what is free. Reserved power is never taken away for them.
- **The operator removes a server**: reserved places on it must be moved before.
- **Photos of a deleted store**: the kept copies are deleted too, also at Cloudflare.
- **Pages in the line**: they are small, and come from no store's own code.

## Requirements *(mandatory)*

### Functional Requirements

**Less work**

- **FR-1401**: No plan MUST have a limit for visitors or visits, and no store MUST be closed for having many.
- **FR-1402**: Finished public pages MUST be kept for at most ***10 seconds*** and used for all visitors. A change by the owner MUST be visible after that time at the latest.
- **FR-1403**: The cart, orders, private pages, and everything with personal details MUST NOT be kept for others.
- **FR-1404**: Prices, discounts, and stock MUST be read fresh for every order. If something has changed, the person MUST see it before ordering.
- **FR-1405**: Photos and files MUST be able to come from copies in front of the servers. The operator MUST be able to switch this on and off, and all stores MUST work without it. *(The plan, R4: first on our own server. Cloudflare only later, if the test shows that it is needed.)*
- **FR-1406**: If a store is closed, blocked, or deleted, or a photo is removed, all kept copies MUST be gone after at most ***1 minute***.
- **FR-1407**: Pages from kept copies MUST be counted for the owner's visitor numbers like all others.

**Sharing**

- **FR-1408**: Each store MUST have a guaranteed share of its server, and MUST be able to use more while nobody else needs it.
- **FR-1409**: A store without reserved power MUST be moved to another server when its own stays too full, without being offline and without ever showing two versions.
- **FR-1410**: The operator MUST be told at ***70 percent***, and when no space is left. One message for each case, not many.
- **FR-1411**: A single visitor MUST stay limited. The visitor's real address MUST be used, and a pretended one MUST NOT help.
- **FR-1412**: Today's limit for each store MUST stay until FR-1402, FR-1408, and FR-1413 work, and MUST go then.

**The line**

- **FR-1413**: If a store cannot take more, new visitors MUST wait in a line that goes on by itself.
- **FR-1414**: Whoever has something in the cart, or is ordering, MUST NOT wait in it.

**Plans**

- **FR-1415**: The operator MUST be able to say for each plan how many stores get reserved power. The amount of power is one setting for all, and has **no value until the operator chooses one after the test**.
- **FR-1416**: Reserved power MUST be sold only while it is really there, and MUST be kept for the payer all or nothing, so that it is never sold twice.
- **FR-1417**: The owner MUST be able to choose which store has the reserved power, and to change it at most once a ***day***.
- **FR-1418**: The store's address, design, products, and orders MUST NOT change when its power changes.
- **FR-1419**: The plans MUST say that visitors are unlimited and that speed depends on the plan, and MUST NOT name a number that was not measured.
- **FR-1420**: An own store server MUST be asked for, and MUST be given only after the agreed price is paid and proven. It MUST hold only this store.
- **FR-1421**: A store server, also an own one, MUST NOT hold the database, a key, or saved details of shoppers.

**The operator**

- **FR-1422**: The operator MUST see how full each server is, the busiest stores, who has reserved power, and when a line was needed.
- **FR-1423**: There MUST be a test that measures what stores and the main server can take. It MUST refuse to run against the real website.

**For all of it**

- **FR-1424**: Before copies are kept at Cloudflare, it MUST be named in the privacy text and the list of personal data.
- **FR-1425**: With everything of this feature switched off, all stores MUST work exactly as today.
- **FR-1426**: All new texts MUST exist in English and Somali, as today's rule says.

### Key Entities

- **Plan**: as today, and now for how many stores it has reserved power.
- **Reserved place**: the store, its server, since when, and until when it is paid.
- **Request for an own store server**: the store, the agreed price, its payment, and the server.
- **State of a server**: how full it is, its stores, and what is reserved.
- **Result of a test**: the day, the kind of server, and how many page views a minute it took.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1401**: One store can take at least ***10 times*** as many page views a minute as before this feature, on the same server.
- **SC-1402**: While one store is under the heaviest load of the test, pages of the others need at most ***20 percent*** longer.
- **SC-1403**: During that load, ***all*** of 50 pretended orders go through, each once, with the right price and stock.
- **SC-1404**: Of 100 changed prices, none is shown in its old form after ***10 seconds***, and no order has an old price that the person did not agree to.
- **SC-1405**: Of 20 owners who buy the last reserved place at the same moment, exactly one gets it, and no other has paid for nothing.
- **SC-1406**: After a store is deleted, none of its pages and photos are found anywhere in front of the servers after ***1 minute***.
- **SC-1407**: ***5 of 5*** people can say in their own words what "Unlimited visitors. Speed depends on your plan." means. *(needs five people)*

## Assumptions

- The names Shared, Reserved, and Own store server are working names. The operator sets names and prices.
- Servers are bought by hand with crypto, and added with the page that exists (010). Nothing here buys a server.
- The operator uses the Cloudflare account that already makes pictures, if Cloudflare allows it.
- Some places are kept free for a rush at the beginning. An empty server that is always ready comes later.
- Hosting, a free address, and buying a domain on the cards of plans are in `specs/014-hosting-and-domains`.
- In 010, all visits go through the main server. Story 5 changes this for own store servers only.

## Out of Scope

- A backend or a database of its own for one customer.
- A second main server that takes over.
- Adding servers automatically.
- Selling a number of visitors, or a boost for some days.
- The backup in another place. It comes before this, as a small piece of work of its own.

## What Waits for You

| What | When it is needed |
|------|-------------------|
| Your yes to this specification | ✅ Given on 2027-01-01 |
| A server for the test, like your real one | For Story 6 |
| How much power "Reserved" guarantees, and the prices | After the test |
| Cloudflare in front | Only if the test shows that it is needed |
| A second server | Before "Reserved" is sold to several owners |
