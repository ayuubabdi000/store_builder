# Feature Specification: Plans With Hosting, and Buying a Web Address

**Feature Branch**: `014-hosting-and-domains` (no branch was made; the work goes on in `main`)

**Created**: 2027-01-01

**Status**: Waits for the owner's yes. Nothing is built. Numbers in ***bold italics*** are suggestions.

**Input**: "improve the plans with hosting and domain it will be on apis with crypto", and the answers of 2027-01-01: customers buy the address inside Store Builder and pay extra for it (B), only crypto, no KYC, and "Plan with Porkbun".

## In Short

Every plan contains hosting already, but no page says so. This feature says it. It also lets an owner of a store **buy a web address, like `aminashop.com`, inside Store Builder**, and pay for it with crypto. Store Builder then buys it at Porkbun, connects it, and renews it when the next year is paid.

**The one rule**: nothing is bought before its money has arrived, and nothing depends on the seller. If Porkbun is switched off, refuses the account, or asks for an ID, only the buying of new addresses stops.

### What Exists, and What Is New

| Part | Today | Story |
|------|-------|-------|
| Hosting in every plan | ✅ Works, but the cards do not say it | 1 |
| A free address with a secure connection | ✅ Works, but the cards do not say it | 1 |
| Connecting an address bought elsewhere | ✅ Built, switched off until it is tried | 1 |
| Paying with crypto, confirmed by the operator or by a payment service | ✅ Built, for plans only | 2 |
| Finding, buying, and connecting a new address | ❌ | 2 |
| Renewing it | ❌ | 3 |
| Taking it away | ❌ | 4 |
| The operator's switch, limits, and balance | ❌ | 5 |
| Adding a server that was bought by hand | ✅ Built, not tried with a real one | 5 |

### What You Must Know First

1. **"No KYC" cannot be promised.** Porkbun asks some new accounts for a photo of an ID ([source](https://kb.porkbun.com/article/225-why-porkbun-id-verification)). An email address and a phone number must always be confirmed. Whether it takes an account from your country is not known.
2. **Customers must give true details**: name, street, email, and phone number. If they do not confirm their email, the address can be switched off after 15 days ([source](https://support.dnsimple.com/articles/icann-domain-validation)).
3. **You fill the balance at Porkbun by hand**, with USDC ([source](https://kb.porkbun.com/article/143-how-to-use-crypto-currency-at-porkbun)). Customers' crypto goes into your wallet. Store Builder never has the key to your wallet, so it cannot move money between the two.
4. **Cheap first years are a trap.** On 2027-01-01, a `.store` cost $2.57 in the first year and $43.77 in each later one. A `.com` cost $11.81 in both.
5. **All addresses lie in your one account.** If Porkbun locks it, they go on working until they end, but nobody can renew or move them until it is open again.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See what a plan contains (Priority: P1)

Somebody compares the plans, and sees that hosting, a free address, and a secure connection are in each.

**Why this priority**: It is small, needs no seller, and helps to sell from the first day.

**Independent Test**: Open the page with prices and the page "Your plan", and read what each card says about hosting and the address.

**Acceptance Scenarios**:

1. **Given** the page with prices, **Then** each card says for how many stores hosting is included, and that each store gets a free address with a secure connection.
2. **Given** that connecting own addresses is switched on, **Then** each card says so. **Given** that it is off, **Then** no card promises it.
3. **Given** that buying addresses is switched on, **Then** the page says that a new address costs extra, and from which price for each year.
4. **Given** an owner without an address of their own, **When** they want to connect one, **Then** they read in plain steps where to buy one, what to copy, and when it works.

---

### User Story 2 - Buy an address inside Store Builder (Priority: P1)

Amina types `aminashop`, sees what is free and what it costs, pays with crypto, and the store is there.

**Why this priority**: It is the heart of the request. Today, Amina has to buy it elsewhere and copy settings by hand.

**Independent Test**: With the seller's test mode, find a name, pay with a test payment, and see the address bought once, in the customer's name, and connected.

**Acceptance Scenarios**:

1. **Given** a store with a running plan, **When** the owner types a name, **Then** they see which allowed endings are free, with the price of the first year **and** of each later year.
2. **Given** a free name, **When** the owner orders it, **Then** they enter their details, and read before paying: the price, that the money is not paid back, that they must confirm their email, and who gets their details.
3. **Given** an order, **When** the payment is not proven yet, **Then** nothing is bought.
4. **Given** a proven payment, **Then** the address is bought once, registered to the customer, and connected to the store without the customer changing any setting.
5. **Given** that the name was taken, or its cost rose above what was paid, **Then** nothing is bought, and the customer picks another name of at most the same price without paying again.
6. **Given** that the connection to the seller breaks in the middle, **Then** Store Builder looks up whether the address was bought, and never orders it again without knowing.
7. **Given** a bought address, **Then** "Your address works" appears only after the store really answers there. Until then, the free address works.
8. **Given** a special name with a higher price, **Then** it is shown as not available.

---

### User Story 3 - Renew it in time (Priority: P1)

Amina gets a message before the year ends, pays, and nothing changes for her shoppers.

**Why this priority**: An address that ends takes the store's known name away. And a renewal without money would be the operator's loss.

**Independent Test**: Let a test address come near its end, once with and once without a payment.

**Acceptance Scenarios**:

1. **Given** an address that ends soon, **Then** its owner is told ***60, 30, 7, and 1*** days before, by email and in Store Builder, with the price.
2. **Given** a proven payment for the next year, **Then** it is renewed once, and the new end is shown after the seller has confirmed it.
3. **Given** no payment, **Then** it is not renewed, and the operator pays nothing.
4. **Given** an address that has ended, **Then** the store works at its free address, and the owner reads whether it can still be saved.
5. **Given** that the price rose, **Then** the new price is shown before paying. Who has paid already pays nothing more.

---

### User Story 4 - Take the address away (Priority: P2)

Amina stops using Store Builder, and keeps `aminashop.com`.

**Why this priority**: The address is hers. Without a way out, people are right not to buy one here.

**Independent Test**: Ask for it, and follow the address until it can be used at another seller.

**Acceptance Scenarios**:

1. **Given** a bought address, **When** its owner asks to take it along, **Then** the operator gets the task, and the owner gets what they need within ***5 days***.
2. **Given** an address that is younger than 60 days, **Then** the page says from which day it can be moved.
3. **Given** that the plan ended, or the store or the account is deleted, **Then** the address stays the customer's until its paid end, and can still be taken along.

---

### User Story 5 - The operator stays in control (Priority: P1)

The operator switches selling on, sets the prices and limits, and sees when money or space runs low.

**Why this priority**: Real money is spent without anybody watching each time.

**Independent Test**: Try to buy with the switch off, without a price, above each limit, and with too small a balance.

**Acceptance Scenarios**:

1. **Given** that the switch is off, or the operator's price or a limit is missing, **Then** nothing can be ordered, and everything else works as today.
2. **Given** an address above the highest price, or a day above its limit, **Then** nothing is bought until the operator says yes.
3. **Given** a balance that does not cover an address, **Then** no new one can be ordered, and the operator is told.
4. **Given** a balance that covers fewer than ***5*** addresses, or fewer than ***3*** free places for stores, **Then** the operator gets one message.
5. **Given** something unclear, such as no answer whether an address was bought, **Then** it is on the operator's list, with what to do.

---

### Edge Cases

- **Two customers want the same name**: the first one whose payment is proven gets it. The other one picks another.
- **The customer pays too little or too late**: as with plans today. Nothing is bought, and the operator decides.
- **The plan ends while an address is waiting to be bought**: it is still bought, because it is paid.
- **The details are refused by the seller**: the customer corrects them. The address is not bought in somebody else's name instead.
- **The change to the customer's name fails after buying**: it is tried again, and the operator sees it. The customer is not told that it is finished.
- **The customer does not confirm their email**: reminders after ***1, 7, and 12*** days.
- **The customer loses interest after paying**: no money back. The amount stays usable for another address.
- **A store is blocked by the operator**: the address leads to the same notice as the free one. It stays the customer's.
- **The store already has an own address**: one for each store, as today. The old one must be disconnected first.
- **The seller locks the account or ends its service**: addresses go on working until their end. The operator sees which ones end next, and customers can connect an address from elsewhere.
- **The seller renews by itself**: this is switched off for each address, so that nothing is paid that no customer has paid.
- **A name with letters such as é or ش**: not sold at the beginning.

## Requirements *(mandatory)*

### Functional Requirements

**Plans**

- **FR-1301**: The cards of plans MUST say that hosting, a free address, and a secure connection are included, and for how many stores. They MUST NOT promise what is switched off.
- **FR-1302**: Every plan MUST work completely without a seller of addresses.
- **FR-1303**: Owners who have no address MUST get plain steps for buying one elsewhere and connecting it.

**Buying**

- **FR-1304**: Owners MUST be able to look for a name, and see only endings that the operator has allowed: ***`.com`, `.net`, and `.org`*** at the beginning.
- **FR-1305**: The price of the first year and of later years MUST be shown beside each other before ordering. Later years MUST be said to be able to change.
- **FR-1306**: Only the owner of a store, not a helper, MUST be able to order, renew, or move an address, and ordering MUST need a running plan.
- **FR-1307**: An address MUST be bought only after its payment is proven, and only if the payment covers its cost at that moment.
- **FR-1308**: One payment MUST buy at most one year of one address, also after broken connections, restarts, and repeated messages. If it is unclear whether it was bought, it MUST be looked up, and a person decides if that gives no answer.
- **FR-1309**: If a paid address cannot be bought, the customer MUST be able to use the same amount for another one. Money is not paid back, and this MUST be said before paying.
- **FR-1310**: The customer MUST be the registered owner. Until this is confirmed by the seller, the address MUST NOT be shown as finished.
- **FR-1311**: The address MUST be connected without the customer changing settings, and be shown as working only after the store answers there.
- **FR-1312**: Names with a special price MUST NOT be sold.

**Renewing and leaving**

- **FR-1313**: Customers MUST be told ***60, 30, 7, and 1*** days before the end, and be able to pay from ***60*** days before.
- **FR-1314**: An address MUST be renewed only after a proven payment for that year. Renewing by the seller itself MUST be off.
- **FR-1315**: After the end, the store MUST work at its free address.
- **FR-1316**: Customers MUST be able to take their address along, also after their plan, store, or account has ended. The operator MUST see each request and its last day.

**The operator**

- **FR-1317**: Selling addresses MUST have a switch of its own, off at the beginning. Switching it off MUST NOT stop renewals that are paid already.
- **FR-1318**: The operator MUST enter what is added to the cost of an address, the highest cost of one, and the highest cost for one day. There is no suggestion built in, and without all three nothing can be sold.
- **FR-1319**: The operator MUST see the balance, what is bought, what ends next, and what is unclear, and MUST be warned at a low balance or few free places for stores.
- **FR-1320**: No order MUST be taken that the balance, after all paid orders that still wait, does not cover.

**Safety and personal details**

- **FR-1321**: Store Builder MUST NOT hold a key to a wallet, and MUST NOT fill the balance by itself.
- **FR-1322**: The seller's key MUST be known only to the program that buys, and MUST NOT appear in a page, a log, an answer, or the database.
- **FR-1323**: Before giving their details, customers MUST read who gets them, why, and for how long. The details MUST be sent only to the seller, and MUST be hidden from the public where the ending allows it.
- **FR-1324**: Customers MUST be reminded to confirm their email with the seller.
- **FR-1325**: Automatic tests MUST NOT reach the seller. Trying it out MUST use its test mode. A test key MUST be refused on the real server.
- **FR-1326**: It MUST be possible to put another seller in Porkbun's place without changing what customers see.
- **FR-1327**: All new texts MUST exist in English and Somali, as today's rule says.

### Key Entities

- **Address for sale**: name, ending, cost, price, and when this was asked.
- **Order of an address**: the store, the name, what was agreed and paid, what it cost, and its state.
- **Details of the registered owner**: name, street, email, and phone number, as given by the customer.
- **Bought address**: whose it is, its store, its end, and whether the next year is paid.
- **Amount that is still usable**: what was paid for an address that could not be bought.
- **Request to take it along**: the address, the day, and until when it must be answered.
- **Limits of the operator**: the switch, the allowed endings, what is added, and the highest costs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1301**: ***5 of 5*** people can say after one look at the plans whether hosting is included, and what an own address costs. *(needs five people)*
- **SC-1302**: From the proven payment to the working address takes at most ***30 minutes*** in 9 of 10 cases. *(needs real purchases)*
- **SC-1303**: In 1,000 pretended orders with broken connections, restarts, and repeated messages, no address is bought twice, and none without its payment.
- **SC-1304**: The cost of bought addresses is never higher than what customers paid for them.
- **SC-1305**: With the seller switched off, every plan, payment, store, and connected address works as before.
- **SC-1306**: Buying is impossible if any one is missing: the switch, the operator's price, a limit, the proven payment, or enough balance.
- **SC-1307**: The seller's key and the customers' details are found in no log, page for others, or error message.

## Assumptions

- The operator opens the account at Porkbun with true details, confirms the email and phone number, and enters the key on the server. The key never goes into a chat or the project.
- Facts about Porkbun are from its [description](https://porkbun.com/llms/domain), read on 2027-01-01. **Nothing was tried.** Its rules allow managing addresses "on behalf of clients".
- It seems that an address is bought with the operator's details first and changed to the customer's afterwards. This is tried in the test mode before building on it.
- No way was found to hand out the code for moving an address automatically. So the operator does it by hand on Porkbun's page.
- Payments use the two ways that exist for plans: confirmed by the operator, or proven by ChainPayments. Whether ChainPayments asks for an ID is not known.
- Porkbun limits spending to $100 a month until the operator changes it.
- This replaces assumption 6 of `specs/006-complete-product/spec.md`, "Store Builder does not sell any".
- The project's rules name Hostinger as the only provider that may be ordered from. Porkbun needs an addition to them, with the operator's yes.

## Out of Scope

- Buying servers automatically with crypto. Servers are bought by hand, and added with the page that exists.
- Watching the operator's wallet to confirm payments by itself. It needs a specification of its own.
- Moving an address that somebody already has to Store Builder's seller. Connecting it is enough.
- Mailboxes for the new address, such as `hello@aminashop.com`.
- More than one address for a store, and paying several years at once.

## What Waits for You

| What | When it is needed |
|------|-------------------|
| Your yes to this specification | Before the plan |
| Your yes to the addition to the project's rules | Together with the plan |
| A free account at Porkbun, to see whether it takes you without an ID | **Best before building Stories 2 to 5** |
| A test key of Porkbun | For trying it out |
| What you add to the cost, and the two highest costs | Before selling |
| The accountant: selling addresses | Before selling |
| One real, cheap address, bought together | At the very end |
