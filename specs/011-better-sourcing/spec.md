# Feature Specification: Better Sourcing

**Feature Branch**: `011-better-sourcing` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-29

**Status**: Approved by the owner on 2026-12-29, with all numbers in ***bold italics***. Nothing is built.

**Input**: "Trustworthy products from suppliers": choose better suppliers with facts that the search service already offers, show the owner the real cost and a price that cannot lose money unnoticed, and keep supplier prices and exchange rates fresh.

## In Short

Today, Store Builder finds products on Alibaba (and until 2026-12-30 on 1688) and suggests three times the supplier's price. It looks only at the price and the smallest order. An owner cannot see whether the supplier is any good, what the product costs once it has arrived, or whether the supplier's price has changed since.

With this feature, an owner sees **who** sells it, **what it really costs them**, and **when that changes**.

**The one rule**: Store Builder never invents a number. What nobody knows is shown as "not known", and never as zero.

### What Exists, and What Is New

| Part | Today | New |
|------|-------|-----|
| Searching by text or photo (FR-044, FR-045) | ✅ | Nothing. It is reused. |
| Trying again when the service does not answer | ✅ Three times | Nothing |
| Duplicates, the owner's highest price and smallest order | ✅ | Nothing |
| Facts about the supplier | Only the name | **New** |
| Choosing by the supplier's quality | ❌ | **New** |
| Shipping, customs, and other costs | ❌ | **New** |
| Suggested price | 3 times the supplier's price | From the real cost |
| Exchange rates | Fixed numbers from 2026-12-23 | **Fresh** |
| The supplier's price after the product was added | Never looked at again | **Looked at regularly** |

### What You Must Know First

1. **The search service gives no shipping price.** It gives supplier facts, packaging, and delivery estimates for some products. What a parcel to your country costs is known only to you or your forwarder.
2. **Not every fact is there for every product.** 1688 says less about its suppliers than Alibaba, and many listings leave facts out.
3. **"Verified" is Alibaba's word, not ours.** It is no promise that a supplier is honest.
4. **Each look at a supplier's price is one paid call** to the search service: $2 for 1,000 calls, or $1 with a plan of $50 a month (read on 2026-12-29), after 1,000 free ones a month that searches use too. That is the operator's cost.

## Clarifications

### Session 2026-12-29

- Q: Where do the numbers for shipping and customs come from? → A: The owner of a store enters them once for the whole store (a price for each kilo, and a percentage for customs), and can change them for each product. If a weight is missing, they are asked for it.
- Q: Does looking at old supplier prices cost the owner credits? → A: No. It is included in every plan. The operator pays for it, and can set a limit for each month.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Better suppliers first (Priority: P1)

An owner searches for products, or lets the AI find them. Good suppliers come first, and each result says in plain words who the supplier is.

**Why this priority**: A bad supplier ruins a store, however good its page is. The facts are there already and cost nothing extra.

**Independent Test**: Search with recorded answers that contain a strong and a weak supplier at the same price. The strong one is first, and both show their facts.

**Acceptance Scenarios**:

1. **Given** two similar products, **When** one supplier is verified, has many years and good reviews, and the other has none, **Then** the first one is higher, also if it costs a little more.
2. **Given** a result, **Then** the owner reads the years, whether it is verified, its reviews with their number, how often it answers, and whether the product is ready to ship. What is missing says "not known".
3. **Given** a search, **When** the owner chooses "only verified suppliers", **Then** only those are shown, and nobody about whom it is not known.
4. **Given** that the AI chooses products, **Then** it uses the same order, and the owner can read why each product was chosen.
5. **Given** a rating of 5.0 from one review, **Then** it does not beat 4.7 from 300 reviews.

---

### User Story 2 - The real cost, and a price that earns something (Priority: P1)

For each found product, the owner sees what one piece costs them when it has arrived, and what they earn at their price.

**Why this priority**: Without it, an owner can sell with a loss and notice it only after the first order.

**Independent Test**: A product with a known supplier price, shipping, and customs shows the sum that somebody works out by hand, to the cent.

**Acceptance Scenarios**:

1. **Given** a supplier's price, shipping, and customs, **Then** the owner sees each part, the sum for one piece, and what is left at their selling price.
2. **Given** that a store has no shipping price yet, or a product has no weight, **Then** the page says so plainly, shows no total as if it were complete, and asks for exactly this number.
3. **Given** a selling price below the real cost, **When** the owner saves or approves the product, **Then** they are warned with the amount that they lose on each piece. They may still do it.
4. **Given** a product that was found, **Then** the suggested price covers all known costs and leaves the owner's margin.
5. **Given** a smallest order of 100 pieces, **Then** the owner reads how much money they need for the first order.
6. **Given** a discount or a lowered price that falls below the real cost, **Then** the same warning appears.
7. **Given** one price for each kilo and one percentage for customs, **When** the owner changes them for the store, **Then** all products follow, except those with numbers of their own.
8. **Given** shoppers, helpers without this right, or another owner, **Then** nobody but the owner sees any of these numbers.

---

### User Story 3 - Know when something changes (Priority: P2)

A supplier makes a product more expensive, or stops selling it. The owner hears about it before it costs them money.

**Why this priority**: It protects stores that already sell. It needs the first two stories.

**Independent Test**: With recorded answers, raise one price and remove one product. The owner gets one note that names both, and nothing in the store has changed by itself.

**Acceptance Scenarios**:

1. **Given** a product in a store that is online, **When** its supplier's price rises by ***5%*** or more, **Then** the owner sees the old and new cost, and what they earn now.
2. **Given** a supplier that no longer offers the product, **Then** the owner reads it, and the product stays as it is until they decide.
3. **Given** several changes on one day, **Then** there is one message and not many.
4. **Given** that the search service does not answer, **Then** nothing is called "gone". Only a clear answer counts, twice, on different days.
5. **Given** any change, **Then** Store Builder never changes a selling price, hides a product, or closes a store by itself.
6. **Given** a product, **Then** the owner sees when its supplier's price was last looked at, and can have it looked at again.

### Edge Cases

- The supplier's price is for a box and not for one piece → today's warning about unusual prices stays, and the real cost says for which quantity it is.
- Two currencies: the supplier's in yuan, the store's in shillings → both are shown, with the day of the exchange rate.
- No exchange rate from the last ***7 days*** → the old one is used, its date is shown, and no warning about prices is sent because of it.
- A currency moves strongly while the supplier's price stays → the owner is told that the money changed, and not the supplier.
- A product was typed by the owner and has no supplier → they can enter their own cost, and nothing is looked up.
- The marketplace names a weight that the owner knows to be wrong → the owner's number counts, and is never replaced by a later look.
- Goods that are large and light cost more than their weight says → the owner enters the shipping for one piece of this product.
- The product has several versions with different prices → the dearest known one counts for warnings.
- The link of a supplier leads to another product by now → a different title is treated as "changed", and the owner looks at it.
- A store without a paid plan, or one that is offline → its prices are not looked at.
- The operator's amount at the search service is used up → searches of owners come first, and looking at old prices waits.

## Requirements *(mandatory)*

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

### Functional Requirements

**Suppliers**

- **FR-1001**: For each found product, the system MUST keep and show what the service says about its supplier: verified or not, years, rating with the number of reviews, how often it answers, and ready to ship. Each missing fact MUST read "not known".
- **FR-1002**: Results MUST be ordered by how well they fit the search and by the supplier's facts together, with fixed rules and without AI. The same results MUST always come in the same order.
- **FR-1003**: Few reviews MUST count less than many. A supplier without any review MUST NOT be treated as a bad one, only as an unknown one.
- **FR-1004**: Owners MUST be able to show only verified suppliers, and only products that are ready to ship.
- **FR-1005**: The AI MUST choose from this order, and MUST NOT invent or change a fact about a supplier. For each chosen product, the owner MUST be able to read the reason in one sentence, made from these facts.
- **FR-1006**: The system MUST say that these facts come from the marketplace, and that Store Builder has not checked them.

**Real cost and price**

- **FR-1007**: For each product with a cost, the owner MUST see: the supplier's price in its own and in the store's currency, shipping, customs and other costs, the sum for one piece, the selling price, and what is left. Taxes that are part of the selling price MUST be taken off first.
- **FR-1008**: Each owner MUST be able to enter once for a store: the shipping price for one kilo with its currency, and customs in percent. For each product, they MUST be able to enter another amount for shipping, another percentage, and other costs. An unknown part MUST NOT count as zero, but the owner MUST be able to say that a part is zero.
- **FR-1025**: The weight of one piece MUST come from the marketplace if it is given there, and otherwise from the owner. It MUST be visible which of the two it is, and the owner's number MUST win.
- **FR-1026**: Customs MUST be calculated from the supplier's price and the shipping together, and the page MUST say so, and that these are the owner's own numbers and not advice about customs.
- **FR-1009**: The suggested price MUST cover all known costs and leave the owner's margin. The margin is the owner's own number. Until they choose one, today's rule of 3 times the supplier's price holds, but never below the real cost.
- **FR-1010**: Before a price below the real cost is saved, approved, lowered, or reached through a discount code, the owner MUST be warned with the loss for each piece. They MUST be able to go on.
- **FR-1011**: The owner MUST see how much the smallest order costs in total, and the supplier's delivery time if it is known.
- **FR-1012**: All sums MUST be calculated by fixed rules, in whole cents, and never by AI.

**Fresh numbers**

- **FR-1013**: Exchange rates MUST be renewed at least every ***24 hours***, and each sum MUST show the day of its rate. A failed renewal MUST keep the old rate with its date.
- **FR-1014**: The supplier's price of each approved product in a store that is online MUST be looked at again every ***7 days***. These looks, and those of FR-1018, MUST be free for the owner in every plan.
- **FR-1015**: The owner MUST be told when a supplier's price has risen by ***5%*** or more, when their price no longer covers the cost, and when a product is no longer offered. Several changes on one day MUST be one message.
- **FR-1016**: "No longer offered" MUST need two clear answers on two different days. No answer MUST never count as one.
- **FR-1017**: The system MUST NOT change a selling price, a product, or a store because of a supplier. Only the owner decides.
- **FR-1018**: Owners MUST be able to have one product looked at again at once, at most ***once a day*** for each product.
- **FR-1019**: The operator MUST be able to set how many looks a month are allowed in all, and see how many were used. When the number is reached, new searches of owners MUST still work.
- **FR-1020**: The same search within ***24 hours***, for the same words and limits, MUST NOT be paid for twice. It MUST NOT show one owner what another one has searched for.

**Kept as it is**

- **FR-1021**: Suppliers, their prices, and all costs MUST stay visible to the store's owner only (as FR-047). They MUST appear in the owner's download of their data, and be deleted with the store.
- **FR-1022**: A supplier's photo MUST still need the owner's word that they may use it.
- **FR-1023**: Nothing is ordered from a supplier, and no message is sent to one.
- **FR-1024**: Stores and products from before MUST go on without any change until their owner looks at the new numbers.

### Key Entities

- **Supplier facts**: what the marketplace said about a supplier, and on which day.
- **Costs of a product**: the supplier's price, shipping, customs, and other costs, each with its source: the marketplace, the owner, or "not known".
- **The owner's sourcing settings**: their margin, the shipping price for one kilo, and customs in percent.
- **Exchange rate**: two currencies, the rate, and its day.
- **Price history**: what a supplier's price was, and when it was looked at.
- **Note about a change**: which product, what changed, and whether the owner has seen it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1001**: In a set of 20 recorded searches, a person who does not know the order prefers the first three results over today's first three in at least 14.
- **SC-1002**: For 20 products worked out by hand, every sum is right to the cent.
- **SC-1003**: No owner can save a price below the known real cost without having read the loss.
- **SC-1004**: A price that rose is reported within 8 days, and a rise that did not happen is never reported.
- **SC-1005**: An owner with 20 products causes at most 90 looks a month.
- **SC-1006**: No supplier, cost, or margin of one store can be found in any page for shoppers, helpers without the right, or another owner.
- **SC-1007**: An owner who has never sold before can say, after one minute on the page, what they earn on one piece. *(needs five people)*

## Assumptions

- API.SH stays the search service. A second or an official source is a later specification. The fields that it promises are checked with real answers before anything is built, because each missing one becomes "not known".
- Asking API.SH in writing whether its data may be used commercially, and what it does with photos, is a task of the owner. It does not stop this work, but it does stop the first real customers.
- Exchange rates come from a free public source without a contract, which also has the currencies of East Africa. Which one is decided in the plan.
- "Ready to ship" and "verified" do not remove other products by themselves, because many listings do not say them.
- Messages to owners use the email service, as today. Without one, the note is only on their page.
- The notes about a store's health, credits (008), and plans (006) are reused.

### Not Part of This

Ordering from suppliers, paying them, writing to them, following parcels, changing selling prices by itself, other marketplaces, and judging whether a product is genuine or allowed. The rules about forbidden goods stay as they are.
