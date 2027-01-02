# Feature Specification: From a Working Store to a Complete Product

**Feature Branch**: `006-complete-product`

**Created**: 2026-12-28

**Status**: Approved by the project owner on 2026-12-28, with the suggestions under "Assumptions"

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: User description: "spec for" the list of 17 features that are not in Store Builder yet: 8 for store owners, 4 for shoppers, and 5 for the operator

## In Short

Shoppers can already find, order, pay the owner directly, get help, and come back. Owners can already run a store. This specification adds what a complete product
has besides: protection against misuse, faster pages, better selling, easier daily work, trust, and room to grow.

It is large on purpose, and is built in **five small releases**. Each one is useful alone, and each can be left out or moved.

### The 17 wishes, and what becomes of them

| # | Wish | Decision | Story | Release |
|---|------|----------|-------|---------|
| 1 | Refusing forbidden businesses | **Yes, first** | 1 | 1 |
| 2 | Smaller photos for slow phones | **Yes** | 2 | 1 |
| 3 | A second step when signing in | **Yes**, each owner chooses it | 3 | 1 |
| 4 | Discounts and coupon codes | **Yes** | 4 | 2 |
| 5 | Receipts to print or as a PDF | **Yes** | 5 | 2 |
| 6 | Taxes | **Yes, simply**: the owner writes one rate, and receipts show it. No advice about taxes. | 5 | 2 |
| 7 | Many products from a table | **Yes** | 6 | 3 |
| 8 | Visitor numbers | **Yes, without following anybody** | 7 | 3 |
| 9 | Own web address | **Yes** | 8 | 3 |
| 10 | Several people for one store | **Yes** | 9 | 3 |
| 11 | Photos when something is damaged | **Yes** | 10 | 4 |
| 12 | Accounts and saved addresses for shoppers | **Saved addresses yes, accounts no.** The device remembers the details, if the shopper wants. | 11 | 4 |
| 13 | Public reviews | **Yes**, only from people who really bought | 12 | 4 |
| 14 | A test copy of the website | **Yes** | 13 | 5 |
| 15 | More than 6 stores online | **Yes**. Needs money for a bigger server. | 14 | 5 |
| 16 | Payment for using Store Builder | **Yes, by hand**: owners pay you directly, and you confirm it | 15 | 5 |
| 17 | Automatic payment, for example by card | **Prepared, but built only after a payment company is chosen** | 16 | Later |

### Promises that stay true

These were approved earlier. No feature here may break them.

1. **Store Builder never receives, holds, or sends money of shoppers**, and never asks for a card number, a PIN, or a code of a payment service.
2. **Nobody is followed.** No advertising, and no selling of data.
3. **Shoppers' details are deleted** 30 days after their order has ended.
4. **Owners see only their own store.** The operator opens private content only with a written reason, and the owner can see it.
5. **AI decides nothing about people.** It may point at something. A fixed rule or a person decides.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Forbidden businesses are refused (Priority: P1)

Somebody describes a business that sells weapons, drugs, or false documents. Store Builder does not help. An honest owner whose words only sound similar, such as "water pistols", is
not stopped for long.

**Why this priority**: Everything that a store does appears at the operator's address. One fraudulent store can cost the trust in all others. It is needed before the first real owner.

**Independent Test**: Try 20 forbidden and 20 harmless descriptions, products, and changes, and compare what happens with the written rules.

**Acceptance Scenarios**:

1. **Given** the rules in force, **When** somebody submits a clearly forbidden business, **Then** no plan, brand, or product is made. They read which rule it is, and how to object.
2. **Given** a business that only might be forbidden, **When** it is submitted, **Then** work goes on, but the store cannot be published before the operator has said yes.
3. **Given** a published store, **When** its owner adds a forbidden product, **Then** this product is not shown to shoppers, and the owner is told why.
4. **Given** a refusal, **When** the owner objects with a few words, **Then** the operator sees both, and decides.
5. **Given** the operator changes the rules, **When** they save them, **Then** the date and the change are recorded, and stores that are online are checked again.

---

### User Story 2 - Photos that arrive fast (Priority: P1)

A shopper with an old phone and a weak connection opens a product and sees its photo soon.

**Why this priority**: The first owners are in Somalia, where many people have slow connections. Today the big photo needs 13 seconds.

**Independent Test**: Open a product with five real photos at 400 kilobits a second, and measure when the first one is there.

**Acceptance Scenarios**:

1. **Given** a product with five photos, **When** a shopper opens it on a phone with a slow connection, **Then** the first photo is there within ***5 seconds***.
2. **Given** a photo that is shown small, **When** the page loads, **Then** a small one is sent, and the big one only when the shopper enlarges it.
3. **Given** a store that was published before this, **When** somebody opens it, **Then** its photos arrive faster too, without publishing again.

---

### User Story 3 - A second step when signing in (Priority: P2)

An owner whose store receives money protects their account with a code from their phone.

**Why this priority**: Whoever gets into an account could change the number that receives the money. The password question there helps already. This helps more.

**Independent Test**: Switch it on, sign in with a right and a wrong code, lose the phone, and get back in with a spare code.

**Acceptance Scenarios**:

1. **Given** an owner, **When** they switch it on, **Then** they connect an app that makes codes, prove it with one code, and get ***8 spare codes*** to write down.
2. **Given** it is on, **When** somebody signs in with the right password only, **Then** they do not get in.
3. **Given** a lost phone, **When** the owner uses a spare code, **Then** they get in, and that spare code never works again.
4. **Given** neither phone nor spare codes, **When** the owner asks the operator, **Then** the operator can switch it off, only with a written reason, and the owner gets a message about it.
5. **Given** an account, **When** the owner opens its page, **Then** they see where they are signed in, and can end each of these.

---

### User Story 4 - Discounts and coupon codes (Priority: P2)

An owner lowers a price for a while, or gives friends a code such as "EID10".

**Why this priority**: It is the most common way to bring people back, and owners do it by hand today.

**Independent Test**: Make one lowered price and one code, order with both, and compare every sum by hand.

**Acceptance Scenarios**:

1. **Given** a product, **When** the owner sets a lower price with a beginning and an end, **Then** shoppers see both prices in this time, and the usual one afterwards.
2. **Given** a code for 10 percent, **When** a shopper enters it in the cart, **Then** the cart names the discount and the new sum before ordering.
3. **Given** a code that is over, used up, or wrong, **When** it is entered, **Then** the shopper reads which of these it is, and nothing in the cart changes.
4. **Given** a code that works once for each phone number, **When** the same number uses it again, **Then** the full price is shown before ordering.
5. **Given** a placed order, **When** the owner changes or ends the discount, **Then** the order stays as it was.

---

### User Story 5 - Receipts, with tax (Priority: P2)

A shopper gets a receipt, and an owner can show their books to an office.

**Why this priority**: Companies cannot buy without a receipt. Owners need one for their taxes.

**Independent Test**: Order as a private person and as a company, and compare both receipts with a calculation by hand.

**Acceptance Scenarios**:

1. **Given** a paid order, **When** the shopper opens its page, **Then** they can open the receipt, print it, and save it as a file.
2. **Given** a store with a tax rate, **When** a receipt is made, **Then** it shows the sum, the tax inside it, and the rate. Prices in the store always include the tax.
3. **Given** money that went back, **When** the receipt is opened, **Then** a second paper with its own number shows the returned sum. The first one never changes.
4. **Given** a month, **When** the owner asks for it, **Then** they get all its receipts and one table of sums as a file.

---

### User Story 6 - Many products from a table (Priority: P2)

An owner has 60 products in a table on the computer, and does not want to type them.

**Why this priority**: It saves hours at the beginning, for owners who already sell.

**Independent Test**: Bring in a table with 60 products, of which 5 have mistakes.

**Acceptance Scenarios**:

1. **Given** a table, **When** the owner chooses it, **Then** they see all products as they would be, and each mistake with its row. Nothing is saved yet.
2. **Given** some mistakes, **When** the owner goes on, **Then** only the right rows are saved, and the wrong ones can be downloaded, corrected, and brought in again.
3. **Given** products that are there already, **When** the same table comes again, **Then** the owner chooses between changing them and leaving them. No product is there twice.
4. **Given** new products, **When** they are saved, **Then** they are suggestions. Shoppers see them only after the owner's yes.

---

### User Story 7 - How many people looked (Priority: P2)

An owner wants to know whether anybody comes, what they look at, and where they stop.

**Why this priority**: "Nobody buys" can mean two very different things. Owners cannot see which one it is.

**Independent Test**: Visit a store 10 times in different ways, and compare the numbers.

**Acceptance Scenarios**:

1. **Given** a published store, **When** the owner opens the Dashboard, **Then** they see visitors for each day, the products that were opened most, and how many visitors filled a cart and ordered.
2. **Given** a visitor, **When** they look at several pages on one day, **Then** they count once for this day. The next day nobody can know that it was the same person.
3. **Given** programs that search the internet, **When** they visit, **Then** they do not count, as far as they say who they are.
4. **Given** a shopper, **When** they read the privacy page, **Then** it says what is counted, and that nobody is followed.

---

### User Story 8 - An own web address (Priority: P3)

An owner has bought `honeywick.com`, and wants the store to be there.

**Why this priority**: It looks more serious, and is easier to tell. The store works without it.

**Independent Test**: Connect a real address, open it, and open old links to the old address.

**Acceptance Scenarios**:

1. **Given** an address that belongs to the owner, **When** they enter it, **Then** they read in plain steps what to change where they bought it, and the page says when it works.
2. **Given** an address that belongs to somebody else, **When** it is entered, **Then** it is never connected, because the proof is missing.
3. **Given** a connected address, **When** somebody opens the old one, a product's old link, or the private page of an old order, **Then** they arrive at the right place.
4. **Given** the address is not paid any more, or points elsewhere, **When** Store Builder notices, **Then** the store works at its old address again, and the owner gets a message.

---

### User Story 9 - Several people for one store (Priority: P3)

An owner lets a sister answer orders, without giving her the password.

**Why this priority**: Today people share a password, which is dangerous. But most first owners work alone.

**Independent Test**: Invite a helper for orders, and try every page and action with this account.

**Acceptance Scenarios**:

1. **Given** an owner, **When** they invite somebody by email, **Then** this person joins with an account of their own, and sees only this store.
2. **Given** a helper "for orders", **When** they work, **Then** they can lead orders and answer requests, and cannot change products, the look, or how shoppers pay.
3. **Given** any helper, **When** they try to change payment details, invite people, or delete the store, **Then** it is refused. Only the owner can.
4. **Given** an order, **When** the owner opens it, **Then** each step names who did it.
5. **Given** an owner who removes a helper, **When** it is saved, **Then** the helper has no access from this moment.

---

### User Story 10 - A photo when something is damaged (Priority: P2)

A shopper shows the broken candle instead of describing it.

**Why this priority**: It ends most arguments at once. It is small, because the way to ask for help is there.

**Independent Test**: Add photos to a request, look at them as the owner, and check when they are gone.

**Acceptance Scenarios**:

1. **Given** the form "Something is wrong", **When** the shopper adds up to ***3 photos***, **Then** the owner sees them beside the text.
2. **Given** a photo from a phone, **When** it is saved, **Then** the place and other hidden details in it are removed.
3. **Given** a finished request, **When** the time for the shopper's other details is over, **Then** the photos are deleted with them.
4. **Given** a file that is no photo, or is too big, **When** it is chosen, **Then** the shopper reads why, and the text that they typed is still there.

---

### User Story 11 - Not typing the address again (Priority: P3)

A shopper orders a second time, and the form is already filled in.

**Why this priority**: A comfort. An account with a password would keep more people away than it helps.

**Independent Test**: Order twice on one phone, once with and once without the choice, then empty it.

**Acceptance Scenarios**:

1. **Given** the order form, **When** the shopper ticks "Remember my details on this device", **Then** the next form in this store is filled in. It is never ticked beforehand.
2. **Given** another store or device, **When** they order there, **Then** nothing is filled in.
3. **Given** a phone that others use too, **When** they press "Forget my details", **Then** everything is gone at once.

---

### User Story 12 - Public reviews (Priority: P3)

A new shopper reads what others thought, and trusts the store.

**Why this priority**: It helps to sell, but only once a store has customers. It also needs somebody who looks at reports.

**Independent Test**: Write good, bad, and insulting reviews for real invented orders, and follow each to its end.

**Acceptance Scenarios**:

1. **Given** a delivered order, **When** the shopper answers "How was it?", **Then** they can also allow that it is shown publicly. Without this choice only the owner sees it.
2. **Given** a public review, **When** others open the product, **Then** they see the words, 1 to 5 stars, the month, and "bought here", but no name.
3. **Given** a bad review, **When** the owner reads it, **Then** they can answer publicly or report it. They cannot remove it, change it, or hide the number of stars.
4. **Given** a report, **When** the operator agrees that it is an insult, names somebody, or is no review, **Then** it is removed, and both sides read why.
5. **Given** their own review, **When** the shopper opens the page of their order, **Then** they can remove it at any time.

---

### User Story 13 - Trying new versions before everybody gets them (Priority: P2)

The operator looks at a new version of Store Builder on a copy, before real owners and shoppers get it.

**Why this priority**: Today a mistake reaches everybody at once. It matters more with every real owner.

**Independent Test**: Put a broken version on the copy, see it there, and see that the real website is not touched.

**Acceptance Scenarios**:

1. **Given** a new version, **When** it is ready, **Then** it runs on the copy first, with invented stores and people only.
2. **Given** the copy, **When** its checks pass and the operator says yes, **Then** the same version goes to the real website.
3. **Given** a real version that turns out to be bad, **When** the operator chooses "go back", **Then** the version before runs again within ***10 minutes***, and no order is lost.

---

### User Story 14 - More stores online (Priority: P2)

The seventh owner can publish.

**Why this priority**: Without it, only six stores can exist. With few owners it is not urgent.

**Independent Test**: Publish 30 stores, visit all of them, and measure.

**Acceptance Scenarios**:

1. **Given** 30 published stores, **When** shoppers visit them, **Then** all of them answer, and orders work in each.
2. **Given** a store that nobody has visited for a while, **When** the first visitor comes, **Then** the page is there within ***5 seconds***.
3. **Given** one store with very many visitors, **When** others are visited, **Then** those stay as fast as before.
4. **Given** nearly no room is left, **When** the operator opens the overview, **Then** it says so, before an owner is refused.

---

### User Story 15 - Owners pay for Store Builder (Priority: P3)

You decide what Store Builder costs, and see who has paid.

**Why this priority**: The AI and the server cost money. But the first owners should try it before they pay.

**Independent Test**: Lead one invented owner through trying, paying, forgetting to pay, and paying again.

**Acceptance Scenarios**:

1. **Given** your prices, **When** an owner opens their account, **Then** they see their plan, what is included, what it costs, and until when it is paid.
2. **Given** an owner who wants to pay, **When** they choose a plan, **Then** they read whom to pay and what to write as the reason, and enter the payment number. You confirm it.
3. **Given** a plan that ends, **When** nobody pays, **Then** the owner is told ***14, 7, and 1 day*** before. After that they have ***14 more days***, and then their stores go offline.
4. **Given** a store that is offline for this reason, **When** the owner comes back, **Then** nothing was deleted. They can still finish open orders, download everything, and leave.
5. **Given** a price that you raise, **When** an owner has already paid, **Then** it is the old one until the paid time is over.

---

### User Story 16 - Automatic payment (Priority: P3, later)

A shopper pays by card or phone, and the order says "paid" by itself.

**Why this priority**: It saves the owner work. But it needs a payment company that accepts owners in Somalia, a contract for each owner, and a lawyer.

**Independent Test**: With the company's test mode only: pay, fail, pay twice, and give money back.

**Acceptance Scenarios**:

1. **Given** an owner with an account of their own at the company, **When** they connect it, **Then** shoppers can choose it beside the present ways.
2. **Given** a shopper who chooses it, **When** they pay, **Then** they do so on the company's own page. The money goes from the company to the owner, and never through Store Builder.
3. **Given** a payment that the company has confirmed, **When** the shopper comes back or closes the page, **Then** the order is paid exactly once.
4. **Given** a company that does not answer, **When** a shopper orders, **Then** the present ways still work.

---

### Edge Cases

**Protection**

- A forbidden word in a harmless meaning, or in Somali. → Never refused by the word alone if the meaning is unclear. A person decides.
- Somebody writes the forbidden goods only into a picture or a later change. → The check runs again before each publication. Reports find the rest.
- The clock of a phone is wrong. → A code from the moment before or after also works.

**Selling**

- A lowered price and a code together. → Both count: first the lowered price, then the code. Never below zero.
- A discount changes between looking and ordering. → The new sum is shown first, as today.
- A code "once for each phone number", used again after the first order's details were deleted. → It works again. Keeping the number only for this would break promise 3.
- The last use of a code by two shoppers at once. → One gets it. The other one sees the full price before ordering.
- A receipt after the shopper's details are deleted. → It stays, without name and address.
- A currency without cents, or a tax of zero. → Sums are still right to the smallest unit.

**Work**

- A table with 5,000 rows, formulas, or programs in it. → Refused with a reason. Formulas are read as text.
- A helper sees names and addresses of shoppers. → Only helpers for orders do. The privacy page of the store says that helpers of the owner may see them.
- A helper has an own store as well. → Both are in the list of their stores, clearly apart.
- The owner deletes their account. → Helpers lose the store, and keep their own accounts.
- Two owners enter the same web address. → Only the one who proves it.

**Trust**

- One person orders ten times to write ten good reviews. → The same phone number counts once for each product, as long as the store still has its details. After that nobody can know it.
- A shopper writes a phone number into a review. → The operator can remove it. The form warns before.
- A photo shows a person. → Only the owner sees it, and it is deleted like all other details.

**Growing**

- The real website stops while a new version is put on. → The version before stays.
- An owner pays two days late. → Everything is back at once after your yes.

## Requirements *(mandatory)*

### Functional Requirements

Each requirement belongs to the project owner. Numbers in ***bold italics*** are proposals, approved together with this specification.

**Protection (Stories 1 to 3)**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-501** | The operator MUST be able to write the rules about forbidden goods and businesses. Owners MUST be able to read them before they begin. | The rules are on a public page, with their date. | 1 |
| **FR-502** | Each brief, product, and publication MUST be checked against the rules. Clear cases MUST be refused by a fixed rule, unclear ones MUST go to the operator. AI alone MUST NOT refuse or block anybody. | 20 forbidden and 20 harmless examples come out as written. | 1 |
| **FR-503** | A refusal MUST name the rule and the way to object. An objection MUST reach the operator. | Each refusal has both. | 1 |
| **FR-504** | A single forbidden product MUST be kept from shoppers without closing the store. | The rest of the store works. | 1 |
| **FR-505** | Shoppers MUST get photos in a size that fits their screen. The full size MUST come only when it is asked for. | No small place gets a photo of more than ***60 kilobytes***. | 2 |
| **FR-506** | This MUST also help stores that are online already. | An old store is measured before and after. | 2 |
| **FR-507** | Owners MUST be able to add a second step to signing in, with spare codes, and to switch it off with password and code. | All scenarios of Story 3 | 3 |
| **FR-508** | Owners MUST see where they are signed in, and end each of these. | An ended device is asked to sign in again. | 3 |

**Selling (Stories 4 and 5)**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-509** | Owners MUST be able to lower prices for a time, in percent or as a sum. The usual price MUST be the one that was really asked for ***30 days*** before. | A price that was raised just before cannot be shown as "usual". | 4 |
| **FR-510** | Owners MUST be able to make codes with a value, an end, a smallest sum, a number of uses, and "once for each phone number". | Each of these rules is tried. | 4 |
| **FR-511** | The discount MUST be named in the cart, before ordering, in the order, and on the receipt, with the same sum. | All four agree. | 4 |
| **FR-512** | Every paid real order MUST have a receipt with a number of its own, without gaps, that never changes. Tests MUST NOT have one. | 100 orders at the same time give 100 numbers in a row. | 5 |
| **FR-513** | A receipt MUST show seller, date, products, delivery, discount, tax, sum, and way of paying. A company's name and tax number are a free choice. | A list compares it. | 5 |
| **FR-514** | Owners MUST be able to write one tax rate, and mark products without tax. Prices MUST always include it. Store Builder MUST NOT suggest a rate. | The owner is told to ask an accountant. | 5 |
| **FR-515** | Money that went back MUST get its own paper. | Both together give the right sum. | 5 |

**Daily work (Stories 6 to 9)**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-516** | Owners MUST be able to bring in up to ***100*** products from a table, with names, texts, prices, categories, versions, and pieces. An example table MUST be offered. | The example works without a change. | 6 |
| **FR-517** | Nothing MUST be saved before the owner has seen it, and nothing MUST be shown to shoppers before their yes. | Leaving the page changes nothing. | 6 |
| **FR-518** | Owners MUST see visitors, opened products, filled carts, and orders for each day, for ***90 days***. | The numbers match 10 counted visits. | 7 |
| **FR-519** | Counting MUST NOT use anything that recognizes a person on another day or in another store, and MUST NOT keep internet addresses. | A search in everything that is saved finds none. | 7 |
| **FR-520** | Owners MUST be able to connect one web address that they have proven to own, and to disconnect it. | A foreign address is never connected. | 8 |
| **FR-521** | Every old address of a store, a product, and an order MUST go on working. | Old links are tried after the change. | 8 |
| **FR-522** | Owners MUST be able to invite up to ***5*** helpers, each for orders, for products and stock, or for both. | Every page and action is tried with each kind. | 9 |
| **FR-523** | Only the owner MUST be able to change payment details, web address, helpers, and plan, or to delete the store. | Each is refused for helpers. | 9 |
| **FR-524** | What happened MUST name who did it. | Orders, prices, and stock show it. | 9 |

**Shoppers (Stories 10 to 12)**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-525** | A request for help MUST take up to ***3 photos*** of up to ***10 megabytes***. Hidden details in them MUST be removed. Only the owner MUST see them. | A photo with a place in it is saved without it. | 10 |
| **FR-526** | The device MUST remember a shopper's details only after their choice, only for this store, and for ***180 days*** at most. The server MUST NOT keep them for this. | Another device or store gets nothing. | 11 |
| **FR-527** | Only somebody whose order was delivered MUST be able to write a public review, once for each product of an order, and only with a choice of their own. | A made-up review is refused. | 12 |
| **FR-528** | Reviews MUST be shown completely, the good and the bad. Owners MUST be able to answer and report, and MUST NOT be able to remove or sort them out. | No page of the owner can do it. | 12 |
| **FR-529** | Shoppers MUST be able to remove their review at any time. The operator MUST decide about reports. | Both happen within a minute. | 12 |

**Growing (Stories 13 to 16)**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-530** | New versions MUST run on a copy first. The copy MUST NOT hold real people's data. | A broken version never reaches the real website. | 13 |
| **FR-531** | The operator MUST be able to go back to the version before. | Tried once, with an order placed in between. | 13 |
| **FR-532** | At least ***30*** stores MUST be able to be online, and the operator MUST be warned at ***80 percent***. | Measured with 30 stores. | 14 |
| **FR-533** | (There is no free plan any more: FR-707 of [008](../008-credits/spec.md).) The operator MUST be able to write plans with a price, a length, and limits, and one free plan for trying. | A changed plan does not change what somebody has paid. | 15 |
| **FR-534** | Owners MUST pay the operator directly. The operator MUST confirm it, and nothing MUST be taken automatically. (Since 2026-12-28 there is a second way, in [007](../007-chainpayments/spec.md): a proven payment through ChainPayments needs no confirmation.) | No other way leads to "paid". | 15 |
| **FR-535** | An unpaid plan MUST NOT delete anything, and MUST NOT stop an owner from finishing open orders, downloading, or leaving. | Each is tried while unpaid. | 15 |
| **FR-536** | Automatic payment MUST go from the shopper to the owner's own account at a payment company. Shoppers MUST type card details only there. | No such field exists in Store Builder. | 16 |
| **FR-537** | An order MUST become paid only through a proven message of the company, and only once. | A false message and a repeated one change nothing. | 16 |

**For all of them**

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-538** | Every new page and message for shoppers MUST exist in English and Somali, and Somali is shown only after a speaker has approved it. | The list of words is complete. | All |
| **FR-539** | All new data MUST be part of the download and of deleting, and be named on the privacy pages. | Planted details are found in the file, and gone afterwards. | All |

### Quality Requirements

| ID | Requirement | How it is checked |
|----|-------------|-------------------|
| **NFR-501** | Data of one store MUST NOT be reachable from another one, also not for helpers | Tests with two owners, two helpers, and two stores, for each new action |
| **NFR-502** | Stores that are online MUST keep working without being published again | An old store is tried after each release |
| **NFR-503** | New pages MUST meet WCAG 2.2 AA, in light and dark, from 360 to 1440 pixels, and with only a keyboard | The same automatic checks as today |
| **NFR-504** | The first photo of a product MUST be there within ***5 seconds*** at 400 kilobits a second (proposed target) | Measured as before |
| **NFR-505** | Every new calculation MUST be right to the smallest unit of the currency | Compared with calculations by hand, 100 examples |
| **NFR-506** | Names, codes, spare codes, and photos MUST NOT appear in logs, alarms, or texts for the AI | Planted details are searched for |

### Key Entities

- **Rule**: what is forbidden, with its words, its date, and whether it is clear or needs a person
- **Second step**: belongs to an account. Whether it is on, and which spare codes are left
- **Discount**: a lowered price, or a code with its limits and uses
- **Receipt**: number, date, copies of all sums, and possibly a second one for returned money
- **Visit count**: numbers for one store and one day, and nothing about a person
- **Web address**: name, proof, and state
- **Helper**: a person, a store, and what they may do
- **Review**: belongs to an order and a product. Stars, words, the owner's answer, and state
- **Plan**: price, length, and limits, and what an owner has paid

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-501**: 20 of 20 forbidden examples do not reach a published store, and at most 1 of 20 harmless ones has to wait for a person.
- **SC-502**: Shoppers on a slow phone connection see a product's first photo within 5 seconds, instead of 13 today.
- **SC-503**: 100 of 100 example orders with discounts and tax have the same sum in the cart, in the order, and on the receipt.
- **SC-504**: An owner brings in 60 products in under 10 minutes.
- **SC-505**: An owner can say after one look at the Dashboard whether too few people come, or too few buy.
- **SC-506**: A second order on the same phone takes under 1 minute.
- **SC-507**: No helper can reach a page or action that is not theirs, in a test of all of them.
- **SC-508**: 30 stores are online at the same time, and each answers its first visitor within 5 seconds.
- **SC-509**: A bad version is replaced by the one before within 10 minutes, without losing an order.

Until they are measured, all of these are proposed targets.

## Assumptions

My suggestions, where the list left something open. You approve them together with the rest.

1. **What is forbidden** (Story 1): weapons and ammunition, drugs, medicine on prescription, false documents, stolen or copied goods, protected animals, adult content, gambling, and promises of quick
   money. **Alcohol and tobacco are forbidden too**, because the first stores are in Somalia. The lawyer checks the list.
2. **Shoppers get no accounts.** "My orders" and the remembered details do the same without a password, and nothing new is kept on the server.
3. **Reviews show no name**, and are only for real orders. A store with tests has none.
4. **Visitor numbers are not exact.** Whoever comes from two devices counts twice. That is the price for following nobody.
5. **One currency and one tax rate** for each store. More is for later.
6. **Owners buy their web address themselves.** Store Builder does not sell any.
7. **Payment for Store Builder works like in the stores**: directly, by hand, with a payment number. No payment company is needed for it.
8. **The free plan for trying** has the present limits: 3 stores, 1 of them online, and 30 AI jobs a month. You decide the prices.
9. **Text messages (SMS) are not used** for the second step, because they cost money for each one.

### What must be true first

| Before | What | Why |
|--------|------|-----|
| Building | Your approval of this specification | Principle VI of the constitution |
| Release 1 for real owners | You and the lawyer confirm the list of forbidden goods | I cannot decide what is legal |
| Release 2 for real owners | The lawyer or an accountant says how long receipts must be kept, and what must be on them | It may collide with deleting shoppers' details after 30 days. This is open. |
| Release 3: helpers and web addresses | An email service, for invitations and warnings | Links can be handed over by hand until then |
| Release 5: more stores | Money for a bigger server, or a second one for the copy | Six stores use the memory of today's server |
| Release 5: plans | Your prices | Nobody else can decide them |
| Automatic payment | A payment company that accepts owners in Somalia. **I do not know yet whether there is one that fits.** I would look for it first. | Without it, nothing can be built or tested |
| Automatic payment | A change of the constitution, which today allows only payment "directly and by hand" | Principle VI |

### Small Releases

| Release | What it brings | Stories | Needs you |
|---------|----------------|---------|-----------|
| 1. Safe and fast | Forbidden businesses, fast photos, second step | 1, 2, 3 | The list of forbidden goods |
| 2. Selling better | Discounts, codes, receipts, tax | 4, 5 | An answer about receipts |
| 3. Easier work | Products from a table, visitor numbers, own web address, helpers | 6, 7, 8, 9 | An email service |
| 4. Trust | Photos of damage, remembered details, reviews | 10, 11, 12 | Nothing |
| 5. Growing | Test copy, more stores, plans | 13, 14, 15 | A bigger server, prices |
| Later | Automatic payment | 16 | A payment company, a lawyer |

**Smallest useful part**: Release 1 alone. It is also the only one that should be done before the first real owner.
