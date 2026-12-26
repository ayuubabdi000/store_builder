# Feature Specification: Store Admin

**Feature Branch**: `003-store-admin`

**Created**: 2026-12-26

**Status**: Approved by the project owner on 2026-12-26, with the suggestions under "Assumptions"

**Input**: User description: "I want to add to stores an admin, spec and others", with the design kit
["E-commerce Dashboard (Admin) UI Kits"](https://www.figma.com/design/d0y5Ej1pKm4fWhjp7j6u1H/E-commerce-Dashboard--Admin--UI-Kits--Community-?node-id=1-2)

## In Short

Store Builder helps an owner to **make** a store. Afterwards there is only a list of test orders that can be read. This feature adds
the part for **running** a store: see how it does, work through orders, keep count of stock, and look up customers.

It is an admin for **each store and its owner**. It is not an admin over all stores and all owners of Store Builder.

### What the kit shows, and what we take

| In the kit | Decision | Why |
|------------|----------|-----|
| Dashboard: sales, orders, chart, best sellers, latest orders | **Yes**, as "Dashboard" | All of it can be calculated from real orders |
| Order management: numbers, tabs, search, list, pages | **Yes**, as "Orders" | It is the daily work of a store |
| Customers and customer details | **Yes**, as "Customers", for 30 days | Names are deleted after 30 days, and that promise stays |
| Stock, "out of stock" | **Yes**, as "Stock" | Without it, a store sells what it does not have |
| Products, categories, brand, product media | Already there | The steps Products, Brand, and Pictures do this |
| Light and dark, menu, "Your shop" | Already there | From the new design |
| Transactions, payment methods, credit card | No | Every order is an unpaid test |
| Coupon codes | Not now | It changes prices and the checkout in every store. It deserves its own specification. |
| Product reviews | Not now | Shoppers have no accounts, so anybody could write anything |
| Visitors, users per minute, sales by country | No | Store Builder does not follow shoppers, and does not ask where they live |
| Admin roles, control authority | Not now | A store has exactly one owner |
| Phone, address, social media, and photo of a person | No | They are personal details that nobody needs for a test order |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Work through orders (Priority: P1)

An owner opens "Orders" and sees at once what is new. They open an order, and mark it as done, or cancel it.

**Why this priority**: Orders are why a store exists. Today the owner can neither finish one, nor find one, nor see more than the
newest 100.

**Independent Test**: Place three test orders in a published store. Mark one as done and cancel one. The numbers, tabs, and list
agree after each step.

**Acceptance Scenarios**:

1. **Given** three new orders, **When** the owner opens "Orders", **Then** they see the number of new, done, and canceled orders, and
   the newest order first.
2. **Given** a new order, **When** the owner marks it as done, **Then** it moves to "Done", and can be put back to "New".
3. **Given** a new order, **When** the owner cancels it and confirms, **Then** it is canceled for good, and no longer counts as sales.
4. **Given** 60 orders, **When** the owner goes to the next page, **Then** older orders appear, and every order can be reached.
5. **Given** the number of an order, or the name or email address of a shopper, **When** the owner searches for it, **Then** only
   matching orders are shown.
6. **Given** the same order in two windows, **When** it was changed in one, **Then** the other cannot overwrite the change without
   seeing it.

---

### User Story 2 - See how the store does (Priority: P2)

An owner opens their store and sees an overview: sales, orders, what needs attention, a chart by day, best sellers, and the latest
orders.

**Why this priority**: It is the first page of the kit, and it answers "how is my store doing?" in one look. It needs the states of
orders from Story 1.

**Independent Test**: Place orders on known days, open the overview, and compare each number with a calculation by hand.

**Acceptance Scenarios**:

1. **Given** orders in the last 7 days and in the 7 days before, **When** the owner opens the overview, **Then** sales and the number
   of orders are shown with the difference to the days before.
2. **Given** a canceled order, **When** the overview is shown, **Then** the order is not part of sales or best sellers.
3. **Given** the overview, **When** the owner chooses 30 days, **Then** all numbers and the chart change to 30 days.
4. **Given** new orders or products that are sold out, **When** the owner opens the overview, **Then** these are listed first, and
   lead to the right page.
5. **Given** a published store without orders, **When** the owner opens the overview, **Then** it explains how a first test order is
   made, and shows no empty chart.

---

### User Story 3 - Keep count of stock (Priority: P3)

An owner writes how many pieces they have. Each order takes its pieces from that number. At zero, shoppers see that the product is
not available.

**Why this priority**: It prevents selling what is not there. It touches ordering, so it comes after the parts that only read.

**Independent Test**: Set a product to 2 pieces and order 2. The product becomes unavailable in the store. Cancel the order, and it can
be bought again.

**Acceptance Scenarios**:

1. **Given** a product with 2 pieces, **When** a shopper orders both, **Then** the stock is 0, and the store shows the product as not
   available, without publishing again.
2. **Given** one piece left, **When** two shoppers order it at the same moment, **Then** exactly one order is made, and the other
   shopper is told that it is no longer available.
3. **Given** a canceled order, **When** its pieces had been taken from the stock, **Then** they are back.
4. **Given** a product without a number, **When** it is ordered, **Then** nothing is counted, and it works as today.
5. **Given** a product with sizes, **When** the owner opens "Stock", **Then** each size has its own number.
6. **Given** 3 pieces or fewer, **When** the owner opens "Stock", **Then** the product is marked as almost sold out.

---

### User Story 4 - Look up a customer (Priority: P4)

An owner sees who ordered in the last 30 days, how often, and for how much. They can open one customer, and can delete what is known
about them.

**Why this priority**: It is useful when a shopper asks about an order, but orders can already be searched by name after Story 1.

**Independent Test**: Order twice with one email address and once with another. Two customers are shown. Delete one. Their orders stay,
without a name.

**Acceptance Scenarios**:

1. **Given** two orders with the same email address, **When** the owner opens "Customers", **Then** they are one customer with 2 orders
   and their sum.
2. **Given** a customer, **When** the owner opens them, **Then** their orders are listed, and each can be opened.
3. **Given** a shopper who asks to be forgotten, **When** the owner deletes their details and confirms, **Then** the name and the email
   address are gone from all their orders at once, and the orders stay.
4. **Given** an order that is older than 30 days, **When** the owner opens "Customers", **Then** its shopper is not listed, and the page
   says why.

---

### Edge Cases

- **A store that was never published**: Dashboard, Orders, and Customers say what has to be done first, like the steps do today.
- **A store that is changed and published again**: orders, stock, and customers stay as they are.
- **A product was deleted or renamed after an order**: the order and the best sellers keep the name and price of the order.
- **A product gets new sizes**: new sizes are not counted until the owner writes a number. Numbers of removed sizes disappear.
- **The owner lowers the stock while a shopper has the product in the cart**: the shopper is told in the cart or when ordering, as with a
  product that was removed. No order is made with fewer pieces than were asked for.
- **An order from before stock was counted is canceled**: nothing is added to the stock.
- **A canceled order whose product is gone**: it is canceled, and nothing else happens.
- **An order exactly at midnight, or an owner in another time zone**: a day is a day where the owner is.
- **Nothing in the days before**: the overview shows no percentage, instead of a meaningless one.
- **Two people with one email address, or one person with two**: the email address decides. The page does not guess.
- **Very long names, large sums, and many products**: nothing is cut off, and no page scrolls sideways.

## Requirements *(mandatory)*

Every requirement belongs to the project owner. The numbers start at 201, so that they never meet those of the other
specifications.

### Functional Requirements

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-201** | Every order MUST have one state: new, done, or canceled. Orders that exist already MUST count as new. | Old and new orders show a state. | 1 |
| **FR-202** | Owners MUST be able to mark an order as done, put it back to new, and cancel a new order after confirming. A canceled order MUST stay canceled. | Every allowed change works, and every other one is refused with a reason. | 1 |
| **FR-203** | A change of an order MUST NOT overwrite another change that the owner has not seen. | With two windows, the second one is told to look again. | 1 |
| **FR-204** | Owners MUST be able to reach every order in pages, and narrow the list by state. | With 60 orders, each one is on exactly one page. | 1 |
| **FR-205** | Owners MUST be able to find orders by number, name, or email address. | Each of the three finds the right orders. | 1 |
| **FR-206** | An order MUST have its own page with products, prices, sum, time, state, and the shopper while they are known. | The page of an order shows all of it. | 1 |
| **FR-207** | Products, prices, and sums of an order MUST NOT be changeable. | There is no way to do it. | 1 |
| **FR-208** | The overview MUST show sales and the number of orders for the last 7 or 30 days, with the difference to the same number of days before. | All numbers match a calculation by hand. | 2 |
| **FR-209** | Canceled orders MUST NOT count as sales, in the chart, for customers' sums, or for best sellers. | Canceling one order changes each of them. | 1, 2, 4 |
| **FR-210** | The overview MUST show sales by day as a chart, and the same numbers as a table for people who cannot see the chart. | A screen reader reads each day and its sum. | 2 |
| **FR-211** | The overview MUST show up to five best sellers and the five latest orders. | They match the orders. | 2 |
| **FR-212** | The overview MUST name what needs the owner: new orders, sold-out products, and almost sold-out products, each leading to its page. | Each appears and disappears with its cause. | 2, 3 |
| **FR-213** | Owners MUST be able to write a number of pieces for each product, or for each of its versions, and to stop counting it. | Each can be set, changed, and removed. | 3 |
| **FR-214** | An order MUST take its pieces from the stock in the same moment in which it is made, or neither MUST happen. The stock MUST never be below zero. | 20 shoppers at the same time buy exactly the 5 pieces that exist. | 3 |
| **FR-215** | A product or version without enough pieces MUST be shown to shoppers as not available, without publishing again. | It is seen when the page is opened again. | 3 |
| **FR-216** | Canceling an order MUST return exactly the pieces that it took. | The stock is as before the order. | 3 |
| **FR-217** | Shoppers MUST NOT see how many pieces exist, unless they ask for more than there are. | No page or answer for shoppers contains the number. | 3 |
| **FR-218** | Owners MUST be able to see the customers of the last 30 days with their number of orders, sum, and last order, and open each one. | They match the orders. | 4 |
| **FR-219** | Owners MUST be able to delete a customer's name and email address from all their orders after confirming. The orders MUST stay. | Both are gone everywhere, and all sums are unchanged. | 4 |
| **FR-220** | A store MUST have two separate menus: one with the eight steps to make it, and one for its admin with only Dashboard, Orders, Customers, and Stock. Each MUST have one button to the other. "Test orders" becomes "Orders" in the admin. | The admin's menu shows none of the steps. Every page can be reached with at most two choices, or three on a phone. | 1 to 4 |
| **FR-221** | Every page with orders MUST say that all orders are unpaid tests. | The sentence is on each of them. | 1, 2, 4 |
| **FR-222** | The owner of a published store MUST arrive at its overview when they open the store. | The cards and the menu lead there. | 2 |

### Quality Requirements

| ID | Requirement | It is met when |
|----|-------------|----------------|
| **NFR-201** | Everything here MUST be reachable only for the signed-in owner of the store. | Signed-out people and another owner get nothing, at every address. |
| **NFR-202** | Names and email addresses MUST NOT appear in web addresses, logs, or the history of events. | A search for a planted name finds it nowhere. |
| **NFR-203** | The deletion after 30 days MUST stay as it is. | The existing test passes unchanged. |
| **NFR-204** | Pages MUST meet WCAG 2.2 level AA, in light and dark, from 360 to 1440 pixels, and with only a keyboard. | The automatic check finds no problem, and the keyboard journey works. |
| **NFR-205** | Every page here MUST open within 1 second for a store with 5,000 orders (proposed target). | Measured on the development computer. |
| **NFR-206** | Stores that are published already MUST keep working without being published again. | An old published store takes an order, before and after. |
| **NFR-207** | AI MUST NOT be involved. All numbers are calculated. | No agent and no model is used. |
| **NFR-208** | The design MUST use today's colors, fonts, and parts. From the kit, only the arrangement of the pages is taken. Its logo, name, photos, icons, and texts MUST NOT be used. | A comparison finds none of them. |

### Key Entities

- **Order**: as today, and now also a state, when the state changed, and which pieces it took from the stock.
- **Stock**: the number of pieces of one product, or of one version of it. A product without it is not counted.
- **Customer**: not saved. It is calculated from the orders whose shopper is still known.

## Success Criteria *(mandatory)*

- **SC-201**: An owner finds a certain order among 100 in under 15 seconds, and marks it as done with at most two presses after that.
- **SC-202**: All numbers of the overview match a calculation by hand, for at least three different sets of orders.
- **SC-203**: With 20 shoppers who order the last 5 pieces at the same time, exactly 5 pieces are sold.
- **SC-204**: Every automatic test that passed before still passes. Tests are only changed where "Test orders" became "Orders", and
  where the list may now be changed.
- **SC-205**: At least 4 of 5 testers can say, without help, how many orders are new and what to do with one (proposed target).

## Out of Scope

Payments, refunds, shipping, coupons, reviews, visitor numbers, sales by country, emails to shoppers or owners, orders that the owner
writes by hand, several people for one store, downloads as a file, an admin over all stores, changing the owner's password, and
changes to the shared storefront.

## Assumptions

The owner accepted these with the approval on 2026-12-26.

1. **"Admin" means one for each store**, used by its owner in the workspace, with the account that they have already.
2. **The arrangement of the kit, in the colors and fonts of Store Builder.** On 2026-12-26 the owner saw a first preview in the old
   arrangement and did not like it, saw a second one in the kit's green, and chose this.
   [admin-preview.html](../../admin-preview.html) decides how the pages look: numbers in cards, a chart with a label, tables with
   product pictures, page numbers, and details in a panel beside the list. The menu and the top bar of all owner pages get this look.
   The admin's menu does not show the steps for making a store (decided by the owner on 2026-12-26).
3. **Three states are enough**: new, done, canceled. "Paid", "shipped", and "delivered" would promise something that a test order
   does not have.
4. **Customers are visible for 30 days only**, because Store Builder promises shoppers that their details are deleted then.
5. "Almost sold out" begins at 3 pieces.
6. FR-041 of the first specification said that orders can only be read. This feature replaces that sentence. Products, prices, and
   sums still cannot be changed (FR-207).

### Open before building

- **The maker and the license of the kit.** They are not written in the file, and could not be found. The owner looks at the kit's
  page in the Figma Community and tells me both. Until then only the general arrangement is used, which many shops share.
