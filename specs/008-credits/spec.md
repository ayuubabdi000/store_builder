# Feature Specification: Credits for AI Work

**Feature Branch**: `008-credits` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-28

**Status**: Approved by the project owner on 2026-12-28

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: User description: "plan credit system like real ai company base ai economics", and then "no free plan"

## In Short

An owner buys a plan, and gets **credits** with it each month. Each piece of AI work costs a fixed number of credits, shown before the button is pressed. **There is no free plan:** without a paid plan, the AI does nothing and no store is online.

You earn on the difference between what a credit brings in and what the AI costs you, and you see that difference on a page of your own.

### What is in, and what is not

| Topic | Decision | Why |
|-------|----------|-----|
| One number of credits instead of three limits (AI work, searches, pictures) | **In** | Easier to understand, and each kind of work pays for what it costs |
| A free plan, or free credits | **Out** | Your decision on 2026-12-28 |
| Buying more credits | **In**, only with a running plan | Somebody who needs more should not have to wait for next month |
| Prices that follow the exact use of each single job | Out | Owners must know the price before they press |
| Paying credits out, or giving them to somebody else | Out | Credits are not money |
| Taking money automatically each month | Out | As in 006 and 007: each payment is made by the owner |

### What it costs, and what it brings in

**1 credit is sold for about $0.01, and may cost at most $0.003.** Everything here is a proposal.

| Work | Price | What it uses | Its cost |
|------|-------|--------------|----------|
| One picture, new or changed | ***1 credit*** | About 104 units at Cloudflare | About $0.001 |
| Product search | ***10 credits*** | Up to 30 searches | Up to $0.030 |
| Design change, or building the store | ***12 credits*** | About 36,000 tokens | About $0.036 |
| New store: plan, brand, and products | ***15 credits*** | About 15,600 tokens, up to 30 searches | Up to $0.046 |
| Changes by hand, orders, receipts, downloads | **Always free** | No AI | |

| Plan for one month | Small | Pro |
|--------------------|-------|-----|
| Price | ***$9.99*** | ***$24.99*** |
| Credits | ***300*** | ***1,000*** |
| Stores online | ***1*** | ***2*** |
| Cost, if every credit is used | $4.28 | $9.78 |
| **Left for you** | **$5.71 (57%)** | **$15.21 (61%)** |

Extra credits: ***500 for $5***. They cost at most $1.50.

**Three of these numbers are not known, and only assumed:**

1. **$1 for a million tokens.** Your AI provider's real price is needed. With $3, the design change alone would cost $0.11 and bring in $0.12.
2. **$20 a month for the server**, shared by its 6 places for online stores.
3. **The price of pictures at Cloudflare**, which I wrote from memory.

What the work uses was measured in this project, with few examples: the design change over 17 of them, a new store once, and with example products. So story 5 measures first, and the prices are only set after that.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Knowing the price, and paying with credits (Priority: P1)

An owner sees how many credits are left, reads the price on each AI button, and presses.

**Why this priority**: It is the whole idea.

**Independent Test**: With 300 credits, let the AI change a design. The price is on the button, and 288 are left.

**Acceptance Scenarios**:

1. **Given** a running plan, **When** an owner looks at any page with AI work, **Then** the credits that are left and the price of the work are there before pressing.
2. **Given** enough credits, **When** the work begins, **Then** its price is held at once, and it is charged when the work has succeeded.
3. **Given** too few credits, **When** an owner wants to press, **Then** nothing begins. They read how many are missing, how to get more, and when new ones come.
4. **Given** all work of the past months, **When** an owner opens "Credits", **Then** they see each change with its day, store, kind, and what was left afterwards.

---

### User Story 2 - Nothing without a plan (Priority: P1)

Somebody who has not paid can look around and prepare, but costs you nothing.

**Why this priority**: Without it, there is still a free plan, only without a name.

**Independent Test**: Make a new account, and try every kind of AI work and publishing.

**Acceptance Scenarios**:

1. **Given** a new account without a plan, **When** the person looks around, **Then** they can make a store, write the business idea, and fill in products by hand.
2. **Given** no plan, **When** they press an AI button or "Publish", **Then** they read what it costs, and are led to the plans. No AI is asked.
3. **Given** a payment that is confirmed, **When** the plan begins, **Then** the credits are there, and everything opens at once.
4. **Given** a plan that has ended, **When** the owner comes back, **Then** AI work waits for a new plan, the store stays online for 14 more days, and orders, changes by hand, downloading, and leaving go on.
5. **Given** the operator, **When** they use their own account, **Then** nothing is limited.

---

### User Story 3 - Charged fairly (Priority: P1)

An owner never pays for work that did not succeed because of us, and nobody can spend the same credits twice.

**Why this priority**: One wrong charge costs more trust than it brings in.

**Independent Test**: Let work succeed, fail, and be cancelled, and start 20 at the same moment with credits for 7.

**Acceptance Scenarios**:

1. **Given** work that fails, **When** it ends, **Then** all held credits come back, and the owner reads so.
2. **Given** work that the owner cancels, **When** something was made already, **Then** it costs its price. **When** nothing was, **Then** it costs nothing.
3. **Given** credits for 7 pieces of work, **When** 20 begin at the same moment, **Then** exactly 7 do.
4. **Given** a program that stops in the middle, **When** it starts again, **Then** each piece of work is charged once or not at all.
5. **Given** a price that you change, **When** work is running, **Then** the price counts that the owner has seen.

---

### User Story 4 - Buying more (Priority: P2)

An owner whose credits are used up buys 500 more, in the same ways as a plan.

**Independent Test**: Use up a month, buy 500, and go on.

**Acceptance Scenarios**:

1. **Given** a running plan, **When** the owner buys credits, by hand or with ChainPayments, **Then** they arrive once, after the payment is confirmed.
2. **Given** monthly and bought credits, **When** work is charged, **Then** the monthly ones are used first, and then the bought ones that end the soonest.
3. **Given** a month that ends, **When** the next one begins, **Then** unused monthly credits are gone, and bought ones stay for ***12 months*** after buying.
4. **Given** a plan that has ended, **When** bought credits are left, **Then** they wait, and can be used again with a new plan until their 12 months are over. This is said before buying.

---

### User Story 5 - You see what you earn (Priority: P2)

You know what each kind of work really costs, and set the prices after that.

**Why this priority**: With a wrong price, every busy owner costs you money, and you would only find out on the bill.

**Independent Test**: Let 20 pieces of work run, and compare your page with a calculation by hand.

**Acceptance Scenarios**:

1. **Given** what your providers charge, **When** you type it in, **Then** your page shows for each kind of work how often it ran, what it cost on average and at most, and what its credits bring in.
2. **Given** a month, **When** you look at it, **Then** you see money from plans and credits, AI costs, and what is left before the server and taxes.
3. **Given** AI costs of more than ***30 percent*** of what the credits bring in, **When** you open the overview, **Then** it warns you, and names the kind of work.
4. **Given** new prices, **When** you save them, **Then** they count for the next work. Owners read them ***7 days*** before, if something becomes dearer.
5. **Given** an owner with a problem, **When** you give credits as an apology, **Then** the reason is written down, and both of you see it.

---

### User Story 6 - Owners from before (Priority: P2)

Whoever is here already is told in time, and loses nothing.

**Independent Test**: Switch it on with three owners from before, one of them with a store online.

**Acceptance Scenarios**:

1. **Given** you switch credits on, **When** you choose the day, **Then** it is at least ***30 days*** away.
2. **Given** that day is set, **When** an owner opens the workspace, **Then** they read what changes, when, and what it costs. They also get an email ***30, 7, and 1 day*** before, if you have an email service.
3. **Given** the day has come, **When** an owner has no plan, **Then** they are treated like somebody whose plan has just ended: 14 more days online, and nothing is deleted.

---

### User Story 7 - Seeing it before paying (Priority: P3)

Somebody who thinks about buying opens an example store, without an account.

**Why this priority**: Without a free plan, people must pay before they see what the AI makes. This shows it, and costs you nothing.

**Independent Test**: Open the example on a phone, without signing in.

**Acceptance Scenarios**:

1. **Given** the page with the prices, **When** somebody opens the example, **Then** they see a finished store, and before it the business idea that it was made from.
2. **Given** the example, **When** somebody tries to order, **Then** they read that it is an example. Nothing is asked and nothing is saved.
3. **Given** the prices, **When** somebody has no account, **Then** they can read all of them: plans, credits, and the price of each work.

### Edge Cases

- A plan for several months → its credits come each month, and not all at once.
- An owner pays early for the next month → the time is added, and the new credits come when that month begins.
- An owner changes to a bigger plan in the middle of a month → the bigger one begins at once with its own credits, and unused monthly ones of the old one stay until their month is over.
- Work begins on the last minute of a plan → it is finished, and charged.
- One piece of work needs far more than usual → it stops at a fixed most, and the owner gets the credits back.
- A payment is taken back, or a refund is given → you end the plan or remove the credits by hand, with a reason. It cannot go below zero.
- A helper starts AI work → it uses the owner's credits. The list names who did it.
- An owner deletes a store → credits belong to the account, and stay.
- ChainPayments or your confirmation comes twice → the credits arrive once.
- You raise a price to a mistake such as 1,000 → the page shows what it would bring in, and asks once more.

## Requirements *(mandatory)*

### Functional Requirements

| ID | Requirement | How it is proven | Story |
|----|-------------|------------------|-------|
| **FR-701** | Each kind of AI work MUST have a fixed price in credits, shown together with what is left before it begins. | Every AI button | 1 |
| **FR-702** | Credits MUST be held when work begins, and charged when it has succeeded. | Success, failure, cancelling | 1, 3 |
| **FR-703** | Nobody MUST be able to spend more than they have, also with many requests at the same moment. | 20 at once | 3 |
| **FR-704** | Failed work MUST give all credits back. Failures that come from the request itself MUST count after the first ***10*** in a month, as today (FR-330). | Each kind of failure | 3 |
| **FR-705** | Each change of credits MUST be written down with its reason, and MUST NOT be changed or removed afterwards. The sum of all MUST always be what is left. | Compared after 1,000 changes | 1, 3 |
| **FR-706** | Without a running plan, no AI MUST be asked, and nothing MUST go online. Everything by hand, open orders, downloading, and leaving MUST go on. | Every address of the program | 2 |
| **FR-707** | There MUST be no free plan and no free credits, except those that the operator gives with a reason. | A new account has 0 | 2 |
| **FR-708** | A plan MUST bring its credits each month, and unused ones MUST end with that month. | Three months one after the other | 1, 4 |
| **FR-709** | Owners with a running plan MUST be able to buy more. These MUST last ***12 months***, and MUST be used after the monthly ones. | Mixed credits | 4 |
| **FR-710** | Bought credits MUST arrive exactly once, and only after a confirmed or proven payment. | Repeated messages, both ways to pay | 4 |
| **FR-711** | The operator MUST be able to set prices of work, plans, and extra credits. The price that an owner has seen MUST count. | A change in between | 5 |
| **FR-712** | Dearer prices MUST be announced to owners ***7 days*** before. | A raised price | 5 |
| **FR-713** | The real use of each job MUST be kept, and shown to the operator as cost for each kind and month, with a warning above ***30 percent***. | Compared by hand | 5 |
| **FR-714** | Each piece of work MUST stop at a fixed most of what it may use, proposed as ***3 times*** its usual use after measuring. | Work that never ends | 5 |
| **FR-715** | Nothing MUST change for present owners before a day that is at least ***30 days*** after switching on. | Three owners from before | 6 |
| **FR-716** | Prices and an example store MUST be open to everybody without an account. | Signed out, on a phone | 7 |
| **FR-717** | All words for owners MUST exist in English and Somali. Somali is shown after a Somali speaker has approved it. | As for all others | all |
| **FR-718** | The list of credits MUST be in the download of an account, and MUST be deleted with it. | As for payments | 1 |

### Requirements for Quality

| ID | Requirement | How it is proven |
|----|-------------|------------------|
| **NFR-701** | Calculations MUST be exact. Credits are whole numbers, and money is in the smallest unit. | 100 examples by hand |
| **NFR-702** | Owners MUST NOT see what the AI costs you, and nobody else MUST see their credits, apart from helpers for the price of their own work and you | Two owners, a helper, the operator |
| **NFR-703** | Checking credits MUST NOT make starting work slower than ***0.2 seconds*** (proposed target) | Measured |
| **NFR-704** | Stores that are online and their shoppers MUST NOT notice any of this while a plan runs | The present tests |

### Key Entities *(include if feature involves data)*

- **Credits**: how many are left of the month, and of each purchase, and until when.
- **Change of credits**: how many, why (month, purchase, held, charged, given back, ended, given by you), when, for which work and store, and by whom.
- **Price list**: credits for each kind of work, from which day on.
- **Use of a job**: what it really used, for your page.
- **Plan**: as today, with a number of credits instead of three limits.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-701**: Of 10 people, at least 9 can say before pressing what a design change costs and how much they have left.
- **SC-702**: After 1,000 mixed changes, with 20 at the same moment, the sum is right to the last credit.
- **SC-703**: Of 50 failed pieces of work, none is charged because of a mistake of ours.
- **SC-704**: Over one month with real use, AI costs are at most 30 percent of what the used credits bring in.
- **SC-705**: A new account costs you 0 AI requests before it pays.
- **SC-706**: Your page and the bill of your AI provider differ by at most ***5 percent*** in a month.

## Assumptions

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

1. It is built on Release 5 of [006](../006-complete-product/spec.md) and on [007](../007-chainpayments/spec.md): plans, payments, and going offline exist already.
2. **It replaces parts of 006**: the free plan of FR-533, the sentence "without a plan, everything stays as it is", and the three separate limits of FR-328 for AI work, searches, and pictures. The limits for stores and stores online stay part of each plan.
3. AI work already stops on the last day of a plan. Until now, everything went on for 14 more days. For stores that are online, this stays.
4. The free plan is removed from your page "Plans". If somebody had one, it runs to its end.
5. No money back is given, as far as the law allows that. Decided by the owner on 2026-12-31, in place of 7 days and 30 credits.
6. The present limits stay as they are until you switch credits on.

## What Only You Can Do

| What | When |
|------|------|
| Say yes to this specification, and to the numbers in it | Now |
| Tell me your AI provider's price for a million tokens, and what you pay for the server | Before the prices are set |
| Ask your lawyer about money back, credits that end, and prices for owners from before | Before switching on |
| Choose the day on which it begins | At the end |

## The Biggest Risk

**Your limit is the server, and not the AI.** With 6 places, six "Small" owners fill it, and about $34 a month is left for you. More owners need "More stores online", which you stopped in Release 5, or a bigger server. Credits do not change that.
