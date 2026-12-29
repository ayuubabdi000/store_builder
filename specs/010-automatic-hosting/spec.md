# Feature Specification: Automatic Hosting

**Feature Branch**: `010-automatic-hosting` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-28

**Status**: Building since 2026-12-29 under the owner's [decision register](decisions.md). BD-FIN-001 is pending, and until it is decided nothing can be bought.

**Input**: "Automated Infrastructure Provisioning and Billing": an owner pays, Store Builder verifies the payment, checks capacity, buys and sets up a server only when collected money covers it, puts the store there, and manages hosting until it ends.

## In Short

Today all stores run on one server with 6 places. When it is full, nobody else can publish. With this feature, Store Builder knows how full each server is, and gets another server when **verified payments** cover it. The store then goes online there by itself.

**The one rule**: customers' payments fund servers. Nothing is bought with money that has not arrived.

### What Exists, and What Is New

| You asked for | Today | New |
|---------------|-------|-----|
| Payments, verified by the server | ✅ By hand, and with a coin through ChainPayments (007) | Nothing. It is reused. |
| Each payment counts once | ✅ | The same for servers |
| Plans that end, notes, taking offline, coming back | ✅ (006) | Upfront months for a new server |
| Limits for each store's container | ✅ | Nothing |
| Checking a store before it goes online | ✅ | Also on other servers |
| Several servers | ❌ One, with a fixed number | **New** |
| Knowing how full a server is | ❌ | **New** |
| Buying and setting up a server | ❌ | **New** |
| A record of money for servers | ❌ | **New** |
| Stores that move when a server is lost | ❌ | **New** |

### What You Must Know First

1. **Two different pots.** Owners pay into your wallet or your account. Hostinger charges **the payment method saved in your Hostinger account**. Store Builder can only keep a book of what came in and what was used. You must keep enough money where Hostinger takes it.
2. **One owner rarely pays for a whole server.** A server has room for several stores. So the money of all owners together must cover it.
3. **An order at Hostinger is not protected against being sent twice.** If an answer is lost, Store Builder looks for the server instead of ordering again. If that gives no clear answer, it asks you.
4. **The first period is often cheaper than the next ones**, and prices are shown without taxes. Store Builder always counts with the higher price, and with taxes.
5. **Your main server stays the heart.** Everything is lost if it is lost without a backup elsewhere. This feature protects against losing the *other* servers.

## Clarifications

### Session 2026-12-28

- Q: Who decides to buy a server? → A: Store Builder finds out by itself **when** one is needed and which one. It buys by itself **only within strict limits that the owner sets**. Everything outside of them waits for the owner's button.
- Q: How are business and money decisions made? → A: The owner decides, from clear options. Nothing about money is assumed. Bought credits always count 0 percent.
- Q: What holds for stores whose time is over? → A: The time until they go offline can be set by the owner. Owners are told before and during it, unpaid use is shown, shoppers cannot open a store that is offline, nothing is deleted, and it comes back after a payment.
- Q: How long is the further time? → A: **BD-EXP-001, approved: 14 days.** The store keeps its place for that time. An unpaid store goes offline after exactly 14 days, without anything being deleted. The owner can change the time later.
- Q: Which share of a plan payment may pay for servers? → A: **Not answered yet.** So it is a setting without a value, and nothing can be bought before the owner chooses 50, 70, 100, or another percentage.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - There is room, so the store goes online (Priority: P1)

An owner pays for one month and publishes. A server has room, so the store runs there.

**Independent Test**: Two servers, one of them full. A new store gets a place on the other one, and shoppers can open it.

**Acceptance Scenarios**:

1. **Given** a verified payment and a free place, **When** the owner publishes, **Then** one place is kept, the store starts there, and it is shown as online only after it has answered.
2. **Given** one free place and two stores at the same moment, **Then** exactly one gets it.
3. **Given** a store that does not start, **Then** its place is free again, and the owner reads that it did not go online.

### User Story 2 - No room, so a server is bought with money that is there (Priority: P1)

All places are taken. An owner pays several months in advance. Together with what is in the book, it covers a server. It is bought once, set up, and the store goes online.

**Independent Test**: With a pretended provider, fill all places, pay, and see one server and one store online.

**Acceptance Scenarios**:

1. **Given** no free place, **When** an owner looks at the plans, **Then** they read **before paying** that 3 to 6 months are needed, and why.
2. **Given** money that covers the server, **When** the payment is verified, **Then** the amount is reserved first, and exactly one server is ordered.
3. **Given** money that does **not** cover it, **Then** nothing is ordered, no payment is asked for, and the owner can be told when there is room.
4. **Given** ten owners who pay at the same time, **Then** the same money is never reserved twice, and no server too many is bought.

### User Story 3 - Something breaks while buying (Priority: P1)

The answer is lost, the payment is still being processed, or the new server cannot be set up.

**Independent Test**: Break each step of a pretended purchase, and count servers and money afterwards.

**Acceptance Scenarios**:

1. **Given** an order without an answer, **Then** Store Builder looks for the new server and its subscription, and never orders again by itself.
2. **Given** a server that was bought and cannot be set up, **Then** setting up is tried again on **the same** server. After three times, you are asked.
3. **Given** an order that was refused, **Then** the reserved money is free again.
4. **Given** any of these, **Then** no owner reads that their store is online.

### User Story 4 - You see and decide (Priority: P1)

You see servers, places, money, and costs, and you hold the switch.

**Acceptance Scenarios**:

1. **Given** your page "Servers", **Then** it shows each server with places, use, state, cost, and its paid time, and the book: came in, reserved, used, free.
2. **Given** that buying is switched off or a limit is missing, **Then** nothing can be bought, whatever else happens.
3. **Given** a purchase within your limits and covered by money, **Then** it happens by itself, and you are told.
4. **Given** a purchase outside your limits, **Then** it waits, and you read what it costs, which money covers it, and which owners wait.

### User Story 5 - Hosting ends, and comes back (Priority: P2)

**Acceptance Scenarios**:

1. **Given** a plan that ends, **Then** the owner is reminded before, as today, and again 7 days and 1 day before the store goes offline.
2. **Given** nobody pays in time, **Then** the store goes offline, its place becomes free, and **nothing is deleted**.
3. **Given** a later payment, **Then** the store comes back if there is room, on any server.
4. **Given** a server's own paid time ends, **Then** it is renewed only if the money is there. If not, you are told at least 7 days before.

### User Story 6 - A server is lost (Priority: P2)

**Independent Test**: Stop a pretended server with three stores. They run elsewhere, as far as there is room.

**Acceptance Scenarios**:

1. **Given** a server that does not answer for 5 minutes, **Then** you get an alarm, and it gets no new store.
2. **Given** it is still gone after 15 minutes, **Then** its stores start on other servers with free places, those that paid the longest ago first.
3. **Given** no room elsewhere, **Then** the owners' pages say so plainly, and no server is bought without money.
4. **Given** the server comes back, **Then** no store runs twice for shoppers.

### Edge Cases

- A payment is verified, and meanwhile somebody else took the last place → the owner waits first in line, reads it, and you see it.
- A payment is taken back after a server was bought → the book shows less than nothing. Nothing more is bought until it is balanced.
- The provider's price rose between looking and ordering → nothing is ordered above what was reserved.
- The provider is away or asks for fewer requests → waiting work stays, and stores that run are not touched.
- The server is healthy, and its connection to the main server is not → for shoppers it is the same as lost.
- All stores leave a server → it stays until its paid time ends, and is then not renewed.
- A server that you bought by hand → you can add it, and it is treated like the others.

## Requirements *(mandatory)*

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

### Functional Requirements

| ID | Requirement | How it is proven | Story |
|----|-------------|------------------|-------|
| **FR-901** | Only payments that a payment service has proven or you have confirmed MUST count as money for servers. | A reported, a false, and a repeated payment | 2 |
| **FR-902** | The book MUST only be added to. Each entry has a reason and a key, and the same key counts once. | Every entry twice | 2 |
| **FR-903** | Bought credits MUST NOT count as money for servers, because the AI work for them is still owed. | A sale of credits | 2 |
| **FR-904** | Of each plan payment, exactly the share that the owner has set, rounded down to a cent, MUST count as money for servers. **It has no value until the owner chooses one**, and then nothing can be bought. | A sum by hand | 2 |
| **FR-905** | Store Builder MUST know each server's places, processor, memory, and disk, and look at them at least every ***5 minutes***. | A server that fills up | 1, 4 |
| **FR-906** | A server MUST get no new store above its places, above ***80%*** of its memory or disk, or while it is not healthy. | Each limit | 1 |
| **FR-907** | Keeping a place MUST be all or nothing, and MUST end by itself after ***30 minutes*** if the store did not start. | 20 at the same moment | 1 |
| **FR-908** | Before an owner pays, they MUST read whether there is room, and how many months are needed. The answer is checked again after paying. | Room and no room | 2 |
| **FR-909** | Without room, a payment MUST be offered only if it covers the missing money, for ***3, 4, 5, or 6*** months. If 6 do not cover it, or the owner of Store Builder offers no plan of a fitting length, no payment is asked for. | Sums at each border | 2 |
| **FR-910** | The cost of a server MUST be counted with the price of later periods, with taxes, for ***3 months***. | A first period that is cheaper | 2 |
| **FR-911** | The whole cost MUST be reserved before an order, in the same change that checks it. | 20 at the same moment | 2 |
| **FR-912** | An order MUST be written down before it is sent. If its answer is missing, it MUST be looked up, and never sent again by itself. | Each lost answer | 3 |
| **FR-913** | Finding out that a server is needed MUST be apart from the right to spend. Before **every** order, all six MUST be true: the payments are verified, enough money is free, it is reserved for exactly this order, the price is within the owner's limits, the size and place are on the owner's list, and the order is the only one for this need. | Each of the six broken alone | 2, 4 |
| **FR-928** | The owner MUST set: the highest price of one server, the highest sum for one calendar month (UTC, purchases and renewals together, with taxes), and the list of allowed sizes and places. **Until all are set, nothing can be bought.** | Each one missing | 4 |
| **FR-929** | If the money is there and only a limit is in the way, the order MUST wait for the owner's yes, for exactly this price and size. If the money is not there, nobody can approve it. | A yes with and without money | 4 |
| **FR-930** | The owner MUST be able to switch all buying off at any moment, also for orders that wait. | A switch in the middle | 4 |
| **FR-914** | A new server MUST be set up without anybody typing on it: programs, firewall, stronger isolation, and a test with a real store page. | A pretended server | 2 |
| **FR-915** | Setting up MUST be repeated on the same server, at most ***3*** times. | A setup that fails twice | 3 |
| **FR-916** | A server MUST take stores only after its test has passed. | A failed test | 2 |
| **FR-917** | A store MUST be shown as online only after it has answered through its public address. | A store that starts and does not answer | 1, 3 |
| **FR-918** | Every store MUST keep today's limits and isolation on every server. | Compared on both | 1 |
| **FR-931** | During the time after the end, unpaid days of use MUST be counted and shown to the owner of Store Builder. | A sum by hand | 5 |
| **FR-919** | After the paid time, and a further time that the owner of Store Builder can set, stores MUST go offline, and their places become free. The time is **14 days** (decision BD-EXP-001), and the owner can change it. | A plan that ends | 5 |
| **FR-920** | Going offline MUST delete nothing. Data is deleted only as in 004: by the owner, 14 days after they asked. | Compared before and after | 5 |
| **FR-921** | A server MUST be renewed only with reserved money, and the provider's own automatic renewal MUST be off. | A renewal without money | 5 |
| **FR-922** | A server that is gone MUST be noticed within ***5 minutes***, and its stores moved after ***15***. | A server that stops | 6 |
| **FR-923** | Moving MUST never show two versions of one store, and MUST use only free places. | A server that comes back | 6 |
| **FR-924** | You MUST see servers, places, waiting owners, money, and costs, and what failed. | The page | 4 |
| **FR-925** | Each purchase, renewal, refund, and decision MUST be recorded with time, amount, and who or what caused it. | The record | 4 |
| **FR-932** | A purchase that is stuck MUST NOT stop the renewal of a server that runs. | An unclear purchase and a renewal that is due | 3, 5 |
| **FR-933** | The secret between the servers MUST be changeable without losing a store. | A change with stores online | 4 |
| **FR-926** | You MUST be able to add a server that you bought by hand, and to stop a server from getting new stores. | Both | 4 |
| **FR-927** | A payment that is given back MUST lower the book. You send the money yourself, as today. | A refund after a purchase | 2 |

### Non-Functional Requirements

| ID | Requirement | How it is proven |
|----|-------------|------------------|
| **NFR-901** | The provider's key MUST be reachable only by the background program. | A search in all other programs, logs, and the database |
| **NFR-902** | Servers that run stores MUST hold no key of the provider, no password of the database, and no data of owners or shoppers. | A search on such a server |
| **NFR-903** | Between the servers, everything MUST be encrypted, and each side MUST prove who it is. | A stranger who tries |
| **NFR-904** | No test may reach the real provider. | Tests without a network |
| **NFR-905** | With everything switched off, today's publishing MUST work exactly as before. | All tests of today |

### Key Entities *(include if feature involves data)*

- **Server**: where it is, its size, its places, its state, how it was bought, and until when it is paid.
- **Place**: one store on one server, kept or in use.
- **Look**: what a server used at one time.
- **Entry in the book**: money that came in, was reserved, was freed, was used, or was given back.
- **Purchase**: one wish for a server, with every step that was done, and what is known about the order.
- **Waiting owner**: somebody for whom there was no room.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-901**: In 1,000 random orders of payments, lost answers, and stops, no server is bought twice, and the book is never spent twice.
- **SC-902**: With room, a paid store is online within ***5 minutes***. Without room, within ***30 minutes*** after the purchase was allowed.
- **SC-903**: No owner ever reads "online" while shoppers cannot open the store at that moment.
- **SC-904**: After a server is lost, stores with room elsewhere are open again within ***25 minutes***.
- **SC-905**: The book, your payments, and the provider's bills agree to the cent for one real month. *(needs real use)*

## Assumptions

- The hosting plan **is** the plan from 006, with its credits from 008. There is no second kind of subscription.
- Only US dollars count for servers, because Hostinger's prices for you are compared in dollars. Other money can be added to the book by you.
- "Automatic renewal" means reminders and a new payment by the owner. Neither ChainPayments nor payment by hand can charge somebody by itself.
- A refund is sent by you. Store Builder only records it.
- Stores move by starting again from the central database. They hold nothing of their own that could be lost.
- The main server is not bought, moved, or renewed by this feature.
- Real purchases are not tried during development. The first real one happens with you.

## Out of Scope

Kubernetes, Docker Swarm, a second main server, stores that sleep (stopped earlier), a second hosting provider, and sending money.
