# Feature Specification: Paying for a Plan with ChainPayments

**Feature Branch**: `007-chainpayments` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-28

**Status**: Approved by the project owner on 2026-12-28, with the change of the constitution to 1.6.0

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: User description: "Integrate ChainPayments into Store Builder", with a paid plan that is activated exactly once and only after a proven payment. Written from the [official documentation](https://chainpayments.io/docs), read on 2026-12-28.

## In Short

Today an owner pays you by hand, types a payment number, and waits for your "yes" ([Release 5](../006-complete-product/release-5.md)). With this feature, an owner can also pay with a **stablecoin** (USDC or USDT, worth about one US dollar each). ChainPayments watches the payment and tells Store Builder, and the plan begins **without you**.

**The money goes from the owner straight into your own wallet.** ChainPayments says that it never holds it, and Store Builder never touches it.

### What is in, and what is not

| Topic | Decision | Why |
|-------|----------|-----|
| Owners pay you for their plan | **In** | This is what you asked for |
| The present way, by hand | **Stays**, beside the new one | Not everybody has cryptocurrency, and it works when ChainPayments does not |
| Shoppers pay in stores this way | Out | It needs a wallet and an account for each store owner, and a lawyer |
| Paying again by itself each month | Out | ChainPayments documents no such thing. Each month is a payment of its own. |
| Money back by itself | Out | Not documented. You send it from your own wallet. |
| Bitcoin and other coins with a changing price | Out | The price could change between choosing and paying, and the amount could not be checked exactly |

### Three things to know before you decide

1. **It costs money.** ChainPayments takes 0.15% to 0.45% of what you are paid. It sends you a bill, to be paid in USDT or USDC. If a bill is late by more than 7 days, new payments stop.
2. **You need a wallet of your own.** Whoever loses its secret words loses the money, and nobody can bring it back. Never give these words to me or to any website.
3. **I cannot check the company itself.** Its terms, dated October 15, 2026, name no company address or country. Whether you may take cryptocurrency, and how it is taxed, is a question for your lawyer and accountant.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An owner pays, and the plan begins (Priority: P1)

An owner chooses a plan and a coin, pays on the page of ChainPayments, and comes back. The plan runs within minutes, without waiting for a person.

**Why this priority**: It is the whole purpose.

**Independent Test**: With a test key, choose a plan, press "Simulate Payment" on their page, and see the plan run.

**Acceptance Scenarios**:

1. **Given** a plan in US dollars, **When** an owner chooses to pay with a stablecoin, **Then** they see the price, the coin, and the network before they leave, and that a small amount may be added so that their payment can be recognized.
2. **Given** a payment that ChainPayments has confirmed, **When** Store Builder hears of it, **Then** it asks ChainPayments itself, compares everything, and only then begins the plan.
3. **Given** an owner who comes back before the payment is confirmed, **When** they open "Your plan", **Then** it says that the payment is being checked, and never that it is paid.
4. **Given** stores that went offline because nobody had paid, **When** the plan begins, **Then** they come back by themselves, as after a payment by hand.

---

### User Story 2 - Nobody gets a plan without paying (Priority: P1)

Somebody sends a false message, repeats a real one, pays too little, or opens the "success" page by hand. Nothing is given.

**Why this priority**: The first false message that works makes every plan free.

**Independent Test**: Send each kind of false message, and see that nothing changes.

**Acceptance Scenarios**:

1. **Given** a message without a right signature, **When** it arrives, **Then** it is refused, and nothing changes.
2. **Given** a real message that arrives five times, also at the same moment, **When** it is handled, **Then** the plan begins once, for one payment.
3. **Given** a payment with another amount, coin, network, or reference than agreed, **When** it is confirmed, **Then** the plan does not begin, and you are asked to look at it.
4. **Given** the address of the "success" page, **When** somebody opens it without paying, **Then** nothing changes.
5. **Given** a payment made with a test key, **When** it reaches the real website, **Then** it is never accepted.

---

### User Story 3 - When something goes wrong (Priority: P2)

An owner pays too little or too late, closes the page, or ChainPayments does not answer.

**Why this priority**: Money that has left somebody's wallet must never be forgotten.

**Independent Test**: Go through each unhappy end with pretended answers.

**Acceptance Scenarios**:

1. **Given** a page that nobody paid on, **When** an hour is over, **Then** it ends, and the owner can begin again at once.
2. **Given** a payment that was too small, **When** the rest arrives within the time that ChainPayments gives, **Then** the plan begins. Until then the owner reads how much is missing.
3. **Given** money that arrives too late, **When** ChainPayments reports it, **Then** the owner reads that you are looking at it, and you see it on your list.
4. **Given** ChainPayments does not answer, **When** an owner wants to pay, **Then** they read so in plain words, nothing is lost, and the way by hand is still there.
5. **Given** a message that never arrived, **When** the payment is confirmed all the same, **Then** Store Builder finds out by asking, within ***5 minutes***.

---

### User Story 4 - You see and control it (Priority: P2)

You switch it on, see every payment, and decide about the unclear ones.

**Independent Test**: As the operator, look at a paid, an unclear, and a failed payment, and decide the unclear one.

**Acceptance Scenarios**:

1. **Given** no settings for ChainPayments, **When** an owner opens "Your plan", **Then** nothing of it is shown, and everything is as today.
2. **Given** an unclear payment, **When** you open "Plans", **Then** you read what was agreed, what arrived, and why it is unclear, and you say yes or no with a reason.
3. **Given** a wrong or ended key, or a late bill, **When** owners cannot pay because of it, **Then** you see it in your overview.

### Edge Cases

- An owner presses "Pay" twice, or in two windows. → The same page opens. There is never a second one for the same choice.
- You change or end the plan while somebody pays. → What was agreed counts.
- An owner pays more than asked. → The plan begins. The difference is written down for you, and nothing is sent back by itself.
- An owner deletes the account while paying. → The payment is written down for you, and nothing is activated.
- A payment by hand waits already. → Both can go on. Each counts for its own time, and you see both.
- The program stops between "paid" and "stores are back". → It goes on by itself after the start, and nothing happens twice.
- An owner opens page after page without paying, to stay online. → A page that is only open protects nobody from going offline. A payment that was seen does.
- The confirmed payment is taken back later on the network. → Not documented. You can end a plan by hand.

## Requirements *(mandatory)*

### Functional Requirements

| ID | Requirement | How it is proven | Story |
|----|-------------|------------------|-------|
| **FR-601** | Owners MUST be able to pay for a plan in US dollars with one of the stablecoins that the operator offers. Each month or period MUST be a payment of its own. | A payment from choosing to a running plan | 1 |
| **FR-602** | Store Builder MUST write down what was agreed (plan, price, limits, coin, network) before it asks for a payment page. | It is there also if the page fails | 1 |
| **FR-603** | Before leaving, owners MUST read the price, the coin, the network, that money sent on another network can be lost, and that a small amount may be added. | On the page, in English and Somali | 1 |
| **FR-604** | A message MUST be refused, and change nothing, unless its signature is right. | Wrong, missing, and changed ones | 2 |
| **FR-605** | After each message, Store Builder MUST ask ChainPayments itself, and act only on that answer. | A right message with a false content | 2 |
| **FR-606** | A plan MUST begin only if the payment is marked as paid, and the payment's number, reference, coin, network, amount, and kind (test or real) are exactly those that were agreed. | One test for each difference | 2 |
| **FR-607** | A plan MUST begin exactly once for each payment, also with repeated, late, mixed-up, and simultaneous messages. | 20 at the same moment | 2 |
| **FR-608** | Stores MUST come back only after the plan has begun, and MUST do so also if the program stopped in between. | A stop after each step | 1 |
| **FR-609** | Coming back from the payment page MUST NOT change anything by itself. | The address is opened by hand | 2 |
| **FR-610** | Without a message, Store Builder MUST ask by itself while a payment can still arrive, and MUST stop afterwards. | Messages switched off | 3 |
| **FR-611** | Too little, too late, and unclear payments MUST be shown to the owner and to the operator. Only the operator decides about them, with a reason. | Each kind once | 3, 4 |
| **FR-612** | If ChainPayments fails, owners MUST read so in plain words, and MUST still be able to pay by hand. | Each kind of failure | 3 |
| **FR-613** | Without its settings, nothing of this feature MUST be visible, and the present way MUST NOT change. | All present tests stay green | 4 |
| **FR-614** | Test and real MUST be apart. A test key MUST be refused on the real website, and a real key everywhere else. | The program does not start | 2 |
| **FR-615** | The operator MUST see all payments, the unclear ones first, and trouble with the service. | The overview | 4 |
| **FR-616** | The new data MUST be in the download of an account, and MUST be deleted with it. | As for the present payments | 1 |

### Requirements for Quality

| ID | Requirement | How it is proven |
|----|-------------|------------------|
| **NFR-601** | Keys and secrets MUST NOT appear in the browser, in logs, in errors, or in the project | They are searched for |
| **NFR-602** | ChainPayments MUST NOT get an owner's name, email address, or store. Only a random reference. | What is sent is compared |
| **NFR-603** | A message MUST be answered within ***2 seconds***, because ChainPayments waits only 10 | Measured |
| **NFR-604** | No new package, and no real payment during building | The list of packages |
| **NFR-605** | It MUST NOT be called ready for real owners before one small real payment went the whole way on the real server | Written down in the tracker |

### Key Entities *(include if feature involves data)*

- **Checkout**: one try to pay for one plan: who, what was agreed, the number at ChainPayments, how far it is, and what arrived.
- **Message**: a report from ChainPayments that was accepted. Kept so that it counts once.
- **Payment and plan**: as today. A checkout that is paid becomes a confirmed payment.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-601**: From the confirmation at ChainPayments to a running plan takes at most ***1 minute*** with messages, and ***5 minutes*** without.
- **SC-602**: Of 100 false, repeated, or changed messages, none begins a plan.
- **SC-603**: 20 equal messages at the same moment lead to one payment and one period.
- **SC-604**: An owner with a ready wallet needs at most ***3 minutes*** from "Your plan" to the end of paying.
- **SC-605**: With ChainPayments switched off or broken, every present way to pay still works.

## Assumptions

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

1. **"Subscription" is our plan, and "infrastructure provisioning" is putting stores back online with the new limits.** Store Builder makes no servers for single owners.
2. **Only stablecoins**: USDC and USDT, on the networks that you choose.
3. Plans in other currencies can only be paid by hand.
4. It is built on Release 5, which is **not tested yet**. Its tests must be green first, because this feature begins plans with the same code.

## What Only You Can Do

| What | When |
|------|------|
| Decide whether you want a company that costs money, and that I cannot check | With this approval |
| Ask your lawyer and accountant about cryptocurrency, tax, and refunds | Before the first real payment |
| Make a wallet and an account at ChainPayments, and accept their terms | Before trying with a test key |
| Type both secrets into the settings yourself. **Never send them to me.** | Before trying |
| Make one small real payment on the real server | Before owners use it |

## A Change of the Project's Rules

The [constitution](../../.specify/memory/constitution.md) (1.5.0) forbids payments through Store Builder until a specification allows it. With your approval it gets this sentence, and becomes 1.6.0:

> Owners may pay the operator for their plan through a payment service that never holds the money, on the service's own page, as approved in `specs/007-chainpayments/spec.md`. Only a proven answer of the service, or the operator, may mark a plan as paid.

The rest stays: Store Builder MUST NOT receive, hold, or send money. This also replaces **FR-534** of 006 for this one way: a plan can now be paid without your "yes".
