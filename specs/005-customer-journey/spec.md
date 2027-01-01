# Feature Specification: The Complete Customer Journey, with Manual Payment

**Feature Branch**: `005-customer-journey`

**Created**: 2026-12-27

**Status**: Approved by the project owner on 2026-12-27, with the suggestions under "Assumptions". It was widened on the same day from paying to the whole journey.

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: User description: "spec for complete costmer jorney inte store manulpayment", understood as: the complete journey of a customer in
the store, with manual payment

## In Short

This is the whole way of a customer in a store: **arrive, find, decide, collect, order, pay, receive, get help, and come back**. Today only the middle works, and only as
a test: looking around, a cart, and a test order.

Shoppers **pay the owner directly**, with mobile money, by bank, or in cash. **Store Builder never touches the money.** It shows how to pay, and remembers what the shopper and the
owner say about it.

### The journey

| Step | What the shopper wants | Today | With this feature | Story |
|------|------------------------|-------|-------------------|-------|
| 1. Arrive | "What is this? Is it for me?" | A link without a picture. English buttons, also in a Somali store. | A preview with picture and price in WhatsApp. One language on every page. | 1 |
| 2. Find | "Do they have it?" | Collections, filters, sorting | Also a search | 1 |
| 3. Decide | "Is it good? What does it cost me in the end? Can I trust them?" | One picture, text, sizes | Several pictures, delivery, ways to pay, returns, and a question to the owner | 2 |
| 4. Collect | "What is it all together?" | A cart that keeps 7 days | Helps when too few pieces are left. Names the delivery price. | 3 |
| 5. Order | "Where does it go?" | Name and email, only a test | Phone, area, address, or collecting, with the full sum | 4 |
| 6. Pay | "Whom do I pay, and how?" | Nothing | Mobile money, bank, or cash, with a payment number | 4 |
| 7. Wait | "Did my money arrive? Where is it?" | Nothing | A private page with every step | 8 |
| 8. Receive | "It is here." | Nothing | Delivered, and "How was it?" | 6, 10 |
| 9. Get help | "Something is wrong." | The owner's contact | Report, return, or replace, with an answer | 9 |
| 10. Come back | "The same again, please." | Nothing | My orders, and order again, without an account | 10 |

Behind it, the owner prepares the store (5), confirms money and delivers (6), and unpaid orders end by themselves (7).

### What is in, and what is not

| Topic | Decision | Why |
|-------|----------|-----|
| Mobile money, bank transfer, cash on delivery | **Yes** | The first owners are in Somalia, where most people pay by phone. No payment company is needed. |
| Delivery prices by area, and collecting | **Yes** | Without it, nobody knows the full sum |
| Following an order without an account | **Yes**, with a private link | An account keeps shoppers away |
| Returning money | **Yes**, as a note. The owner sends it back by hand. | Store Builder has no money to return |
| Cards and automatic payment | No | Needs a payment company for each owner. A specification of its own. |
| Checking automatically that money arrived | No | Needs access to the owner's account, which nobody should give away |
| Photos of a payment as proof | No | Easy to fake, and full of private details. The payment number can be compared with the owner's account. |
| Search, several pictures, delivery and returns on each product's page | **Yes** | They answer the questions before buying |
| Help and returns on the order's page | **Yes** | A sale ends only when the customer is content |
| Accounts for shoppers | No | "My orders" on the device does the same without a password |
| Public reviews and stars | Not now | They need somebody who removes insults and false praise. "How was it?" goes only to the owner. |
| Saved favorites, discounts, chat in the store, parcel services, taxes on an invoice | No | Each deserves its own decision |
| Following visitors, advertising messages | No | Store Builder does not follow people |
| Paying for Store Builder itself | No | Another topic |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Arrive and find something (Priority: P1)

A shopper opens a link that somebody sent them, or comes to the store by itself. They understand at once what is sold here, and find what they want by
looking around, by collections, by filters, or by searching for a word.

**Why this priority**: Whoever finds nothing buys nothing. It is also useful before a store takes real orders.

**Independent Test**: Send a product's link in WhatsApp and look at the preview. Open it on a phone, go to the store, and find another product by its name, by a word
of its description, and with filters.

**Acceptance Scenarios**:

1. **Given** a product's link, **When** somebody sends it in a messenger, **Then** its picture, name, price, and the store's name are shown before it is opened.
2. **Given** any page of the store, **When** the shopper chooses "Search" and types a word, **Then** all products with it in name, category, description, or details are shown,
   the best fitting first.
3. **Given** a search, **When** the shopper adds filters or sorts, **Then** both work together.
4. **Given** a word that fits nothing, **When** they search, **Then** the page says so, and offers the collections and all products.
5. **Given** a store in Somali, **When** a shopper opens any page, **Then** buttons, messages, and product texts are all in Somali.
6. **Given** a real store, **When** its owner allows it, **Then** search engines may list it. A test store is never listed.

---

### User Story 2 - Decide about a product (Priority: P1)

A shopper looks at a product from several sides, reads what it is, and sees before anything else what delivery costs, how long it takes, how to pay, and what happens if they do
not like it. If something is unclear, they ask the owner.

**Why this priority**: These are the questions that stop people from buying from a stranger. Today none of them is answered on a product's page.

**Independent Test**: Give a product three pictures, open it on a phone, and answer: what does it cost with delivery to my area, when does it come, how do I pay, can I
return it?

**Acceptance Scenarios**:

1. **Given** a product with several pictures, **When** the shopper opens it, **Then** they can look at each one, and enlarge it, by touch and with the keyboard.
2. **Given** a real store, **When** a product is open, **Then** delivery areas with price and time, ways to pay, and returns can be read there, before the cart.
3. **Given** a product with sizes, **When** one is sold out, **Then** it is marked, and cannot be chosen.
4. **Given** a question, **When** the shopper presses "Ask about this product", **Then** they reach the owner's WhatsApp with the product's name already written, or the contact
   page if there is no such number.
5. **Given** a product, **When** the shopper reaches the end of its page, **Then** up to four other products of the same collection are shown, and none that is sold out.

---

### User Story 3 - A cart that helps (Priority: P2)

A shopper collects products, changes numbers, and knows roughly what everything will cost before giving any details.

**Why this priority**: The cart works already. This removes the places where people give up.

**Independent Test**: Put 3 pieces of a product in the cart of which only 2 are left, and go to checkout without removing it.

**Acceptance Scenarios**:

1. **Given** 3 pieces in the cart and 2 left, **When** the cart is opened, **Then** it says that only 2 are left, and one press changes the number to 2.
2. **Given** a real store, **When** the cart is open, **Then** it names the lowest delivery price, or that collecting is free.
3. **Given** a cart, **When** the shopper comes back within 7 days on the same device, **Then** it is still there.
4. **Given** a product that is not sold any more, **When** the cart is opened, **Then** it is named, and one press removes it.

---

### User Story 4 - Order and pay the owner directly (Priority: P1)

A shopper fills the cart, gives their details, chooses how to pay, and orders. The next page says exactly what to pay, to whom, and what to write as
the reason. After paying, the shopper enters the payment number.

**Why this priority**: This is the feature. Without it, no store can sell anything.

**Independent Test**: In a published store with real orders switched on, order two products on a phone with mobile money, enter a payment number, and
compare the sum, the number to pay to, and the order with what the owner sees.

**Acceptance Scenarios**:

1. **Given** a cart, **When** the shopper chooses a delivery area, **Then** they see products, delivery, and the full sum before ordering.
2. **Given** a placed order with mobile money, **When** the next page opens, **Then** it shows the exact sum, the owner's number and name, the order
   number to write as the reason, and until when the order is kept.
3. **Given** that page, **When** the shopper has paid and enters the payment number, **Then** the order says "Payment is being checked", and the owner
   sees it.
4. **Given** cash on delivery, **When** the shopper orders, **Then** no payment number is asked, and the page says how much to have ready.
5. **Given** a price or delivery price that changed while the shopper typed, **When** they order, **Then** nothing is ordered before they have seen and
   accepted the new sum.
6. **Given** a double press or a lost connection, **When** the shopper tries again, **Then** there is exactly one order.
7. **Given** the shopper closes the page before paying, **When** they open the private link again, **Then** they can still pay and enter the number.

---

### User Story 5 - Prepare a store for real orders (Priority: P1)

An owner enters how shoppers pay and where they deliver, and writes a short text about returns. Then they ask for real orders. After the
operator's yes, the store changes from test to real.

**Why this priority**: Story 4 needs these details. It also protects shoppers: nobody can take money by accident, or without a name.

**Independent Test**: Try to switch with one detail missing each time. It is refused with a reason. Then complete it, get the operator's yes, and see the
store without the test notice.

**Acceptance Scenarios**:

1. **Given** a store with test orders, **When** the owner does nothing, **Then** everything stays a test, as today.
2. **Given** a missing payment method, delivery, contact, or return text, **When** the owner asks for real orders, **Then** the page names what is
   missing.
3. **Given** a complete store, **When** the operator says yes, **Then** new orders are real, the test notice is replaced, and earlier test orders
   stay marked as tests and never count as sales.
4. **Given** a real store, **When** the owner changes a payment number, **Then** they type their password again, get a message about it, and orders that
   were placed before keep showing the earlier number, with a warning to ask the owner first.
5. **Given** a real store, **When** the owner stops real orders, **Then** nobody can order any more, and open orders can still be finished.

---

### User Story 6 - Confirm the money and deliver (Priority: P1)

An owner sees which orders wait for payment, which payments to check, and what to deliver. They compare a payment number with their own account, confirm it,
and lead the order to its end.

**Why this priority**: Without it, a paid order goes nowhere. It belongs to Story 4.

**Independent Test**: Place three orders: one paid, one with a wrong payment number, and one with cash on delivery. Lead each to its right end.

**Acceptance Scenarios**:

1. **Given** a reported payment, **When** the owner opens the order, **Then** they see the sum, the payment number, and when it was reported, next to
   "I received the money" and "I cannot find it".
2. **Given** the owner received it, **When** they confirm, **Then** the order moves to "To deliver", and the shopper's page says so.
3. **Given** the owner cannot find it, **When** they say so, **Then** the shopper's page asks to look at the number again, and the order stays open.
4. **Given** a paid order, **When** the owner marks it as on the way or ready to collect, and later as delivered, **Then** the shopper sees each step
   with its time.
5. **Given** cash on delivery, **When** the owner marks it as delivered, **Then** they are asked whether they received the money, and it counts as paid
   only after a yes.
6. **Given** a paid order that must be canceled, **When** the owner cancels it, **Then** it says that money must go back, and stays in "Money to return"
   until the owner has noted that it was sent.
7. **Given** the same order in two windows, **When** one was changed, **Then** the other cannot overwrite it unseen.

---

### User Story 7 - Unpaid orders end by themselves (Priority: P2)

An order that nobody pays ends after a time, and its pieces can be bought again.

**Why this priority**: Otherwise false orders make a store look sold out. An owner could cancel each by hand at first.

**Independent Test**: Order the last piece without paying, let the time pass, and buy it with another order.

**Acceptance Scenarios**:

1. **Given** an unpaid order, **When** ***48 hours*** have passed, **Then** it ends, says why, and its pieces are back.
2. **Given** a reported payment, **When** the time passes, **Then** the order does **not** end by itself. The owner is reminded instead.
3. **Given** an ended order whose money arrives late, **When** the owner opens it, **Then** they can take it up again if there are enough pieces, or
   note the money as returned.

---

### User Story 8 - Follow an order (Priority: P2)

A shopper opens their private link and sees where the order is, what to do next, and how to reach the owner.

**Why this priority**: It answers "where is my order?" without a phone call. Orders can be finished without it.

**Independent Test**: Open the link on another phone, follow all steps of an order, and try the page of another order with a changed link.

**Acceptance Scenarios**:

1. **Given** a placed order, **When** the page opens, **Then** the shopper can copy the link, or send it to themselves with WhatsApp.
2. **Given** the link, **When** it is opened later on any device, **Then** it shows the present step, what is next, and the owner's contact.
3. **Given** a guessed or changed link, **When** it is opened, **Then** it shows nothing, and does not say whether such an order exists.
4. **Given** an order that is not paid yet, **When** the shopper cancels it, **Then** it is canceled at once, and the pieces are free again.
5. **Given** a connected email service and a given email address, **When** a step changes, **Then** the shopper gets a message with the link.

---

### User Story 9 - Get help, or give something back (Priority: P2)

A product did not arrive, is damaged, is the wrong one, or is not liked. The shopper says so on the page of their order. The owner answers there, and both see how it
goes on.

**Why this priority**: Without it, every problem ends in lost messages and lost trust. It needs finished orders first.

**Independent Test**: Report a damaged product, accept it as the owner, note that the money went back, and compare both pages at each step.

**Acceptance Scenarios**:

1. **Given** a delivered order, **When** the shopper chooses "Something is wrong", **Then** they pick a reason and the products, and can write a few sentences.
2. **Given** the owner's time for returns is 14 days, **When** the shopper simply changed their mind after 15 days, **Then** this reason is not offered any more. Damaged, wrong, or
   missing products can still be reported.
3. **Given** a request, **When** the owner accepts it, **Then** they choose between money back and a new product, and the shopper reads what to do next.
4. **Given** a request, **When** the owner refuses it, **Then** they must write a reason, and the shopper can still report the store.
5. **Given** a paid order that is on the way for longer than the promised time, **When** the shopper opens its page, **Then** "It did not arrive" is offered.
6. **Given** money that has to go back, **When** the owner has sent it, **Then** they note it, and the shopper sees when.
7. **Given** a request without an answer for ***3 days***, **When** the owner opens the Dashboard, **Then** it stands at the top.

---

### User Story 10 - Come back (Priority: P3)

A shopper who was happy opens the store again, finds their earlier orders without an account, and orders the same with one press.

**Why this priority**: It is a comfort. Everything else works without it.

**Independent Test**: Order twice on one phone, open "My orders", order the first one again, and then clear the list.

**Acceptance Scenarios**:

1. **Given** earlier orders on this device, **When** the shopper opens "My orders", **Then** they see them with date, sum, and step, and can open each.
2. **Given** an earlier order, **When** they press "Order again", **Then** everything that is still sold is in the cart at today's price, and what is missing is named.
3. **Given** a phone that others use too, **When** the shopper presses "Forget my orders here", **Then** the list is empty. The orders stay.
4. **Given** a delivered order, **When** the shopper answers "How was it?", **Then** only the owner sees the answer.

---

### Edge Cases

- **Too little or too much money**: the owner writes the sum that arrived. Too little: the shopper sees how much is missing. Too much: the difference is
  shown under "Money to return".
- **The same payment number twice**: the owner is warned, with a link to the other order.
- **An invented payment number**: the order stays "being checked". Nothing is delivered before the owner confirms.
- **The last piece is ordered by two people**: one gets it, and the other is told before paying.
- **The store is taken offline or blocked while orders are open**: nobody can order. Private links go on working, and tell shoppers to ask the owner before
  they pay. A store that the operator blocked shows no payment details at all.
- **The owner deletes the store**: open paid orders are named first. The days to change one's mind stay.
- **The owner does not deliver after being paid**: the shopper can report the order with one press. The operator sees the steps of the order, and can stop
  real orders of this store at once.
- **A product costs more than the owner wants to carry in cash**: cash on delivery can have a highest sum.
- **An area is not in the list**: the shopper cannot order there, and is shown the owner's contact.
- **A price of a product that is in another currency than the payment method**: not possible. A store has one currency for everything.
- **A slow or lost connection**: the page keeps what was typed, and the order is not made twice.
- **An old store that was published before this feature**: it goes on with test orders, unchanged, until its owner publishes a new version.

- **A design by AI that has its own header or product page**: the store goes on working. Search and the information pages have addresses of their own and are linked from the line on every
  page, so nobody loses them.
- **A product without a second picture, or a store without delivery areas**: nothing empty is shown.
- **A return of a product that is counted**: the owner decides whether it goes back to the stock, because it may be damaged.
- **A request after the shopper's details were deleted**: not possible. The page says how to reach the owner.
- **"Order again" with a changed size or price**: nothing is chosen silently. The shopper is told.

## Requirements *(mandatory)*

### Functional Requirements

The last column names the story.

**Arriving and finding**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-432** | A shared link of a store, collection, or product MUST have a preview with name and picture, and for a product its price. | It is shown in WhatsApp, with the store's name. | 1 |
| **FR-433** | Every store MUST have a search over the names, categories, descriptions, and details of its products, reachable from every page. Capital letters, accents, and the end of a word MUST NOT matter. | "honey" finds "Raw HONEYCOMB". Hidden products are never found. | 1 |
| **FR-434** | Search, filters, and sorting MUST work together, and MUST work before any script has loaded. | Each combination shows the same as a check by hand. | 1 |
| **FR-435** | A search or filter without a result MUST offer a way on. | The collections and all products are one press away. | 1 |
| **FR-436** | Each store MUST have one language, English or Somali, for all fixed words, and its pages MUST say which it is. | No English button is left in a Somali store. A Somali speaker has approved the words. | 1 |
| **FR-437** | The owner of a real store MUST be able to allow search engines. Test stores MUST always keep them away. | The setting changes it with the next version. | 1 |

**Deciding**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-438** | A product MUST be able to have up to ***5*** pictures in the owner's order. Shoppers MUST be able to see and enlarge each. | It works by touch, mouse, and keyboard. | 2 |
| **FR-439** | In a real store, each product's page MUST lead to delivery areas with prices and times, ways to pay, and returns, before the cart. | All three can be read with one press. | 2 |
| **FR-440** | The shopper MUST be able to ask the owner about a product. | WhatsApp opens with the product's name, or the contact page is shown. | 2 |
| **FR-441** | A product's page MUST show up to 4 other available products of the same collection or category, chosen by fixed rules. | None is sold out, and the product itself is not among them. | 2 |

**Collecting**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-442** | If fewer pieces are left than are in the cart, it MUST say how many, and offer this number with one press. | 3 become 2, and checkout is open. | 3 |
| **FR-443** | In a real store the cart MUST name the lowest delivery price, or that collecting is free. | It changes with the owner's areas. | 3 |

**Getting ready to sell**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-401** | Every store MUST begin with test orders. Real orders MUST need the owner's request and the operator's yes. | A new store takes only tests. Without a yes, the server refuses too. | 5 |
| **FR-402** | Real orders MUST need a confirmed email address, a contact with a **phone number**, at least one payment method, at least one way to get the products, and a text about returns. | Each missing one is named, one at a time and all together. | 5 |
| **FR-403** | Owners MUST be able to add mobile money (service, number, name), bank transfer (bank, number, name), and cash on delivery (with a highest sum), and switch each on or off. | Shoppers see only those that are on. | 5 |
| **FR-404** | A change of payment details MUST need the password, MUST be reported to the owner's email address, and MUST be recorded. | A change without the password is refused. | 5 |
| **FR-405** | Owners MUST be able to list up to ***20*** delivery areas, each with a price and a usual time, and offer collecting. A price of zero is allowed. | Each can be added, changed, and removed. | 5 |
| **FR-406** | The operator MUST see the requests, and MUST be able to say yes, say no with a reason, and stop real orders of a store at once. | A stop works within a minute, and the owner sees the reason. | 5 |

**Ordering**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-407** | The order form MUST ask for name, phone number, area, and address. For collecting, no address. The email address MUST be a free choice. Nothing else may be asked. | The form has only these fields, and says why each is needed. | 4 |
| **FR-408** | The full sum MUST be shown before ordering, and MUST be calculated from the stored prices and the stored delivery price. | A sum that was changed in the browser does not change the order. | 4 |
| **FR-409** | An order MUST keep the products, prices, delivery price, and payment details as they were when it was placed. | A later change of the store changes no order. | 4 |
| **FR-410** | After ordering, the shopper MUST see the exact sum, whom to pay and how, the order number as the reason, the time limit, and that the money goes **directly to the owner and not to Store Builder**. | All of it is on one page, without scrolling sideways, at 360 pixels. | 4 |
| **FR-411** | The shopper MUST be able to enter the payment number, and correct it until the owner has confirmed. | The owner sees the newest one, and that it was changed. | 4 |
| **FR-412** | Store Builder MUST NOT ask for a card number, a PIN, a password, or a code of a payment service, and MUST warn never to send one to anybody. | No field exists for it. The warning is on the payment page. | 4 |
| **FR-413** | The forms for details, payment, and following an order MUST NOT be changeable by a store's design, and the store's own code MUST NOT see what is typed or shown there. | An AI change that tries it is refused, and a test finds no private detail in the store's own program. | 4 |

**Leading an order to its end**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-414** | A real order MUST have one step at a time: waiting for payment, payment to check, to deliver, on the way or ready to collect, delivered, canceled. Cash on delivery MUST begin at "to deliver". | Only the changes in the table below work. | 6 |
| **FR-415** | Only the owner MUST be able to confirm money. Store Builder MUST never say that money arrived without it. | No other way leads to "paid". | 6 |
| **FR-416** | The owner MUST be able to write the sum that arrived, if it is another one. | Missing and extra money is shown to both. | 6 |
| **FR-417** | Canceling a paid order MUST put its sum under "Money to return" until the owner notes when and how it was sent. | It cannot disappear without this note. | 6 |
| **FR-418** | Every step MUST be kept with its time and who did it. Nobody may change this list. | The order shows it completely. | 6 |
| **FR-419** | An unpaid order MUST end after ***48 hours***, and its pieces MUST return. The owner MUST be able to choose between ***6 hours and 7 days***. A reported payment stops the clock. | Scenarios 1 to 3 of Story 7 | 7 |
| **FR-420** | Orders MUST name what waits for the owner: payments to check, to deliver, and money to return, on the Dashboard too. | Each appears and disappears with its cause. | 6 |
| **FR-421** | Only paid and not canceled real orders MUST count as sales. Tests MUST never be mixed with them. | The numbers match a calculation by hand. | 6 |

**Following**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-422** | Every real order MUST have a private link that cannot be guessed. It MUST show the present step, what is next, and the owner's contact. | A changed link shows nothing. | 4, 8 |
| **FR-423** | The page behind the link MUST show the name and address only in a shortened form. | Whoever finds the link learns no full address or phone number. | 8 |
| **FR-424** | A shopper MUST be able to cancel an order that is not paid. | It works until a payment is reported. | 8 |
| **FR-425** | With an email service and a given address, each step MUST send one message. Without them, everything else MUST work. | The service is switched off in a test. | 8 |
| **FR-426** | A shopper MUST be able to report an order from its page. | The operator sees the store, the steps, and the reason, but no address. | 8 |

**Help and returns**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-444** | From the page of a real order, the shopper MUST be able to say that it did not arrive, is damaged, is wrong, or is not wanted, for all or some products, with up to 500 letters. No photos. | Each reason reaches the owner. | 9 |
| **FR-445** | The owner MUST set the days for returning without a reason, ***0 to 60***. Damaged, wrong, or missing products MUST be reportable for ***30 days*** after delivery, whatever the owner set. | Each reason is offered only in its time. | 9 |
| **FR-446** | The owner MUST answer with yes, and money back or a replacement, or with no and a reason. | The shopper sees the answer and what to do next. | 9 |
| **FR-447** | Money for a return MUST go to "Money to return", and the owner MUST decide whether the pieces go back to the stock. | Both happen together with the answer or its end, or not at all. | 9 |
| **FR-448** | An open request MUST be named on the Dashboard, and first of all after ***3 days*** without an answer. | It disappears with the answer. | 9 |

**Coming back**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-449** | A shopper MUST find their orders of this store again on the same device, without an account, and MUST be able to remove this list. | Another device or store shows nothing. | 10 |
| **FR-450** | "Order again" MUST put into the cart what is still sold, at today's price, and name what is missing. | Nothing is ordered by this press alone. | 10 |
| **FR-451** | After delivery the shopper MUST be able to say how it was, with "good" or "not good" and up to 500 letters. Only the owner sees it. | It is on the owner's page of the order, and in no public place. | 10 |
| **FR-452** | A shopper MUST get no advertising, and MUST NOT be followed. | No message exists except those for the steps of an order. | 10 |

**Data and honesty**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-427** | Name, phone number, address, email address, and payment number of a shopper MUST be deleted ***30 days after the order has ended***. The owner MUST be able to do it earlier for an order that has ended. While a request for help is open, the time waits. | A search for planted details finds nothing outside of backups. | 6 |
| **FR-428** | The privacy page and the note at the form MUST name the new details, who sees them, and for how long. | A list compares them with what is stored. | 4 |
| **FR-429** | A real store MUST show who sells, how to reach them, the text about returns, and that Store Builder takes no part in the sale, before ordering. | All of it can be reached from the order form. | 4 |
| **FR-430** | The order, payment, and following pages MUST exist in English and Somali. The shopper can switch. | A Somali speaker has approved the texts before they are shown. | 4, 8 |
| **FR-431** | Downloading and deleting an owner's data MUST include payment details, delivery areas, and all new details of orders. | Planted details are in the file, and gone after deletion. | 5 |

**Test stores**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-453** | Finding, deciding, and the cart (FR-432 to FR-436, FR-438, FR-440 to FR-442) MUST work in test stores too. | A test store passes the same tests. | 1, 2, 3 |

**Which step may follow**

| From | To | Who |
|------|----|-----|
| Waiting for payment | Payment to check | Shopper enters the number |
| Waiting for payment | To deliver | Owner, if the money came without a number |
| Waiting for payment | Canceled | Shopper, owner, or the time limit |
| Payment to check | To deliver | Owner: "I received the money" |
| Payment to check | Waiting for payment | Owner: "I cannot find it" |
| Payment to check | Canceled | Owner |
| To deliver | On the way, or ready to collect | Owner |
| To deliver, on the way, or ready | Delivered | Owner |
| To deliver, on the way, or ready | Canceled | Owner. Paid money goes to "Money to return". |
| Canceled by the time limit | To deliver | Owner, if the money came late and there are enough pieces |

A step can be taken back once by the owner, except canceling.

### Quality Requirements

| ID | Requirement | How it is checked |
|----|-------------|-------------------|
| **NFR-401** | Orders, payment details, and shoppers MUST stay in their own store. | Tests with two owners and two stores, for each new action |
| **NFR-402** | Private links, names, phone numbers, addresses, and payment numbers MUST NOT appear in records of visits, logs, alarms, or texts for the AI. | Planted details are searched for |
| **NFR-403** | New pages MUST meet WCAG 2.2 AA, in light and dark, from 360 to 1440 pixels, and with only a keyboard. | The same automatic checks as today |
| **NFR-404** | The payment page MUST be readable within 5 seconds at 400 kilobits a second (proposed target). | Measured as before |
| **NFR-405** | Stores that are online already MUST keep working without being published again. | An old store takes a test order before and after |
| **NFR-406** | AI MUST NOT be involved in orders, sums, payments, or their texts. | No agent and no model is used |
| **NFR-408** | A store whose design was changed by AI MUST keep opening after every release, and MUST offer search, information, and "My orders". | Stores with changed parts are built and opened in a test |
| **NFR-409** | The first page and a product's page MUST be readable within 5 seconds at 400 kilobits a second, also with 5 pictures (proposed target). | Measured as before |
| **NFR-407** | One visitor MUST NOT be able to stop others from ordering or paying. | The limits for each visitor cover the new pages |

### Key Entities

- **Order**: as today, and also real or test, the way to get it, the delivery price, how it is paid, the step, and the list of all steps.
- **Payment note**: belongs to one order. The expected sum, the payment number, the sum that arrived, who confirmed it and when, and money that went back.
- **Payment method**: belongs to one store. Kind, service or bank, number, name, on or off.
- **Delivery area**: belongs to one store. Name, price, usual time.
- **Shopper's details**: belong to one order. Name, phone number, address, and possibly an email address, with the day on which they are deleted.
- **Product**: as today, and also up to four more pictures.
- **Store settings**: as today, and also the language, and whether search engines may list the store.
- **Request for help**: belongs to one order. Reason, products, text, answer, and how it ended.
- **Answer to "How was it?"**: belongs to one order. Good or not, and a text.
- **List of a device**: the private links of a shopper's own orders in one store. It is kept only on their device.
- **Permission for real orders**: belongs to one store. Asked, given, refused, or stopped, with time and reason.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-401**: At least 4 of 5 shoppers order on a phone and find out how to pay, without help, in under 4 minutes (proposed target).
- **SC-409**: At least 4 of 5 shoppers find a named product on a phone in under 1 minute (proposed target).
- **SC-410**: 5 of 5 shoppers can say before the cart what delivery to their area costs, how to pay, and whether they can return it.
- **SC-411**: At least 4 of 5 shoppers report a damaged product and find the answer without help.
- **SC-412**: 2 of 2 testers who speak Somali find no English word in a Somali store, except names.
- **SC-402**: In 20 of 20 test orders, the sum, the receiver, and the order number on the payment page match what the owner entered.
- **SC-403**: An owner finds and confirms a reported payment in under 1 minute.
- **SC-404**: 5 of 5 shoppers can say to whom their money goes.
- **SC-405**: No order ever counts as paid without the owner's confirmation, in all tests.
- **SC-406**: With 20 shoppers who order the last 5 pieces at the same time, exactly 5 orders are made. After the time limit, unpaid pieces can be bought
  again within 10 minutes.
- **SC-407**: 30 days after orders have ended, a search finds no name, phone number, address, or payment number of their shoppers outside of backups.
- **SC-408**: The operator can stop real orders of a store within 2 minutes of reading a report.

## Assumptions

These were suggestions, and became decisions with the approval on 2026-12-27.

1. **"Manual payment"** means that the shopper pays the owner directly, and the owner confirms it by hand.
2. **You approve each store** before it may take real orders. This protects shoppers and your name. It means a little work for you with each store.
3. **The owner is the seller** and answers for products, delivery, returns, and taxes. Store Builder says so clearly.
4. **A phone number is required, an email address is not**, because the first shoppers use phones and WhatsApp.
5. **Owners type the name of their mobile money service themselves**, such as EVC Plus, Zaad, or Sahal. So no list has to be kept, and every country works.
6. **48 hours** to pay, and **30 days** until details are deleted, counted from the end of the order. Today the 30 days begin with the order, but nobody can
   deliver without an address.
7. **Test orders stay**, for stores that are not approved, and so that owners can try everything first.
8. Two rules of today change: the storefront's order pages, which you told me not to touch so far, and FR-038 to FR-041, FR-201 to FR-202, and FR-221 for real orders.
   The AI agents get no new abilities.

9. **Public reviews come later**, if at all. "How was it?" goes only to the owner.
10. **Each store has one language.** Shoppers do not switch it, because the owner's own texts exist only once. Only the order pages offer both.
11. **More pictures count toward the present limits**: 200 for each store, and the monthly number of new ones. Suppliers' photos still need the owner's word that they may be used.
12. **The storefront changes**: search, pictures, language, and the cart. Stores that are online get it when their owner publishes again.
13. **Release 1 is useful at once**, also for test stores, and needs no lawyer.

### What must be true first

| Before | What | Why |
|--------|------|-----|
| Building | Your approval of this specification | The constitution allows no payments from shoppers without it |
| The first real order | Everything under "Before the first real owner" in [004](../004-real-users/spec.md): backups in another place, private AI service, legal texts, and the rest | Real names, addresses, and money are involved |
| The first real order | A lawyer looks at three more points: Store Builder's part in a sale, the text about returns, and whether showing payment details needs a permission in Somalia | I cannot decide these. They are open. |
| The Somali pages | A Somali speaker approves the new texts | FR-430 |
| Messages to shoppers | An email service | Everything else works without it |

### Small Releases

| Release | What it brings | Stories | What shoppers notice |
|---------|----------------|---------|----------------------|
| 1 | Find and decide: search, previews of links, several pictures, one language, a better cart | 1, 2, 3 | At once, in every store that is published again |
| 2 | Payment methods, delivery areas, returns, and your yes or no | 5 | Nothing yet |
| 3 | Order, pay, confirm, deliver. The private link already opens the payment page. | 4, 6 | Only invented orders |
| 4 | Follow every step, cancel, messages. Unpaid orders end by themselves. | 7, 8 | **The first real orders are possible after it** |
| 5 | Help, returns, my orders, order again | 9, 10 | The journey is complete |

What a product's page says about delivery, paying, and returns (FR-439), and the delivery price in the cart (FR-443), appear with Release 2, because the owner enters them there.
