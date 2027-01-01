# Feature Specification: Email With Lettr, and Deleting a Store at Once

**Feature Branch**: `013-email` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-31

**Status**: Approved by the owner on 2026-12-31, with all numbers in ***bold italics***. Nothing is built.

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: "Integrate Lettr email functionality into Store Builder", all 22 features of the list agreed on 2026-12-31, and "instant store delete with email".

## In Short

Store Builder can write emails, but no email service is connected, so nobody gets one. This feature connects [Lettr](https://docs.lettr.com/introduction.md), makes sending dependable, and adds the emails that owners and shoppers miss most.

It also lets an owner **delete a store at once**. Because this cannot be undone, a private link in an email must confirm it.

**The one rule**: An email helps, and nothing depends on it alone. Whatever an email says can also be seen in Store Builder or on the page of the order. The one exception is on purpose: without email, a store cannot be deleted at once.

### What Exists, and What Is New

| No. | Feature | Today | Story |
|-----|---------|-------|-------|
| 1 | Confirm the email address | ✅ Built, waits for a service | 1 |
| 2 | New password after forgetting it | ✅ Built, waits | 1 |
| 3 | Safety messages | ✅ Built, waits | 1 |
| 4 | Invite helpers | ✅ Built, waits | 1 |
| 5 | Plan and credits | ✅ Built, waits | 1 |
| 6 | Web address, suppliers, real orders | ✅ Built, waits | 1 |
| 7 | Email for each new order | ❌ | 2 |
| 8 | Sold out, or almost | ❌ Only on the dashboard | 5 |
| 9 | Weekly summary | ❌ | 5 |
| 10 | Choose which emails to get | ❌ | 5 |
| 11 | Each step of an order, for shoppers | ✅ Built, waits | 1 |
| 12 | The store's logo and colors | ❌ Plain text only | 6 |
| 13 | Receipt in the email | ❌ Only as a page | 6 |
| 14 | Replies go to the store owner | ❌ | 6 |
| 15 | See what arrived, and what did not | ❌ Only whether it was sent | 4 |
| 16 | Warning before the daily amount is used up | ❌ | 4 |
| 17 | The most important emails first | ❌ The oldest goes first | 1 |
| 18 | No following of opens and clicks | ❌ Lettr follows unless it is told not to | 1 |
| 19 | Never the same email twice | ❌ Possible after a broken connection | 1 |
| 20 | See and correct an address that does not work | ❌ | 4 |
| 21 | Newsletters | ❌ | 7 |
| 22 | Delete a store at once | ❌ Only after 14 days | 3 |

### What You Must Know First

1. **Lettr's free plan sends at most 100 emails a day, and 3,000 a month, for all stores together** ([source](https://docs.lettr.com/learn/sending/usage-quotas.md)). New accounts begin with lower limits for a while. Above that, the next plan costs $15 a month for 50,000 ([source](https://lettr.com/pricing)).
2. **You need a web address of your own**, and must prove at its provider that it is yours. Lettr also judges it. An address ending in `.tech` loses points, and one younger than a month usually needs a person at Lettr to look at it ([source](https://docs.lettr.com/learn/domains/approval.md)).
3. **Backups keep a deleted store for up to 14 more days.** Nobody can open it there, and it is said honestly before deleting.
4. **Newsletters stay locked until the lawyer has agreed.** They can be built, and nobody can send one.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Emails really arrive (Priority: P1)

Everything that Store Builder already writes is sent through Lettr: the right ones first, never twice, and without following anybody.

**Why this priority**: Without it, no other part of this feature works. Today, somebody who forgets their password needs the operator.

**Independent Test**: Connect a test key, sign up, forget the password, and order something. Each email comes once, with links that lead straight to Store Builder.

**Acceptance Scenarios**:

1. **Given** a connected service, **When** somebody signs up, **Then** the email to confirm their address is handed over within ***1 minute***.
2. **Given** any email, **Then** its links lead directly to Store Builder or the store, and nothing in it reports that it was opened.
3. **Given** 50 waiting messages about orders, **When** somebody asks for a new password, **Then** that email goes next.
4. **Given** a connection that breaks after Lettr took an email, **When** it is tried again, **Then** the person still gets it only once.
5. **Given** that the amount of the day is used up, **Then** nothing is lost: important emails use a reserve, and the others wait for the next day.
6. **Given** that no service is connected, **Then** everything works as today.

---

### User Story 2 - An email for each new order (Priority: P1)

The owner gets an email as soon as a shopper orders.

**Why this priority**: Today an owner has to look by themselves. An order that nobody sees is a lost customer.

**Independent Test**: Place a real order in a store. The owner gets one email that leads to this order.

**Acceptance Scenarios**:

1. **Given** a real order, **Then** the owner gets one email with its number, the products, the sum, how it is paid, and a link to the order.
2. **Given** this email, **Then** it holds no name, phone number, or address of the shopper. These are behind the link, after signing in.
3. **Given** a helper who may work with orders, **Then** they get it too, if they want.
4. **Given** more than ***10*** orders within an hour, **Then** the rest of that hour comes together in one email.
5. **Given** a test order, **Then** no email is sent.

---

### User Story 3 - Delete a store at once (Priority: P1)

An owner who is sure can delete a store for good without waiting 14 days, and confirms it with a link in an email.

**Why this priority**: The owner of Store Builder asked for it. People have a right to have their data deleted, and 14 days are long for somebody who is sure.

**Independent Test**: Ask for it, use the link, and press the last button. The store, its address, and everything in it are gone, and another store of the same owner is untouched.

**Acceptance Scenarios**:

1. **Given** "Delete this store…", **Then** the owner sees two choices: "In 14 days", which is chosen already, and "Now, for good".
2. **Given** "Now, for good", **When** they type the store's name and their password, **Then** they get an email, and nothing about the store has changed yet.
3. **Given** the link, **When** it is opened, **Then** a page says what will be lost, how many products, orders, and receipts, and offers the receipts for download. Opening the link alone deletes nothing.
4. **Given** this page, **When** the owner is signed in and presses "Yes, delete it for good", **Then** the store is offline at once, everything in it is deleted within ***5 minutes***, and a last email says so.
5. **Given** a link that was used, or is older than ***60 minutes***, **Then** it does nothing and says so.
6. **Given** a real order that has not ended, **Then** "Now, for good" cannot be used, and the page names the open orders. "In 14 days" works as today.
7. **Given** a store that waits for its 14 days, **Then** the owner can also choose "Now, for good" there.
8. **Given** a helper, or another owner, **Then** they can neither ask for it nor use the link.
9. **Given** a backup from before, **When** it is restored, **Then** the store does not come back.

---

### User Story 4 - Know what did not arrive (Priority: P2)

The operator sees how emails do, and owners can correct an address that does not work.

**Why this priority**: A wrong letter in an address is common. Today nobody would ever know.

**Independent Test**: Send to addresses that arrive, bounce, and complain. Each result is seen by the right person.

**Acceptance Scenarios**:

1. **Given** the operator's overview, **Then** it shows for the last ***30 days*** how many emails were sent, arrived, bounced, were marked as spam, and wait, by kind of email, without any address or text.
2. **Given** ***80 percent*** of the day's or the month's amount is used, **Then** the operator is warned once, in the overview and by email.
3. **Given** an owner whose address does not work, **When** they are signed in, **Then** each page tells them and leads to where they correct it.
4. **Given** a shopper's address that does not work, **Then** the owner sees at this order: "Our email did not arrive. Please call."
5. **Given** an address that does not work, **Then** nothing more is sent to it until it is corrected or confirmed again.
6. **Given** a report about an email that did not come from Lettr, **Then** it is refused and changes nothing.

---

### User Story 5 - Owners choose what they get (Priority: P2)

Owners also hear about stock and about their week, and switch off what they do not want.

**Why this priority**: Useful, but the numbers are on the dashboard already. Too many emails are worse than too few.

**Independent Test**: Let a product run out, wait for Monday, and switch both off. Then neither comes any more.

**Acceptance Scenarios**:

1. **Given** a counted product that is sold out or almost sold out, **Then** the owner gets at most **one** email about stock a day, with all products in it.
2. **Given** Monday at ***8:00, Mogadishu time***, **Then** the owner of a published store gets last week's orders, sales, visitors, and best product, compared with the week before.
3. **Given** a week without orders and visitors, **Then** no summary is sent.
4. **Given** the page "Your emails", **Then** new orders, stock, and the summary can each be switched on or off for each store. New orders and stock are on at the beginning, and the summary is ***off***.
5. **Given** a link "Do not send me this any more" in such an email, **Then** it works without signing in, after pressing one button.
6. **Given** messages about safety, payments, the plan, and deleting, **Then** they cannot be switched off, and the page says why.

---

### User Story 6 - Emails that look like the store (Priority: P2)

A shopper sees at once which store writes, has the receipt in the email, and can simply answer.

**Why this priority**: Trust. An email in plain text from a name that they do not know looks like fraud to a shopper.

**Independent Test**: Order in two stores with different logos and colors, and answer both emails.

**Acceptance Scenarios**:

1. **Given** a message about an order, **Then** it shows the store's name, logo, and main color, and can be read in light and dark, and without pictures.
2. **Given** an email program that shows only text, **Then** everything important is there too.
3. **Given** a real order that is paid, **Then** the email holds the receipt: products, sums, and tax, the same as on its page.
4. **Given** that the shopper presses "Answer", **Then** the answer goes to the store's public contact address, and never to Store Builder.
5. **Given** the sender, **Then** it says "Hodan Fashion through Store Builder", so that nobody mistakes it for somebody else.
6. **Given** a text of an owner in an email, **Then** it can add no links, pictures, or code of its own.

---

### User Story 7 - Newsletters, once the lawyer agrees (Priority: P3)

Owners write to shoppers who asked for it.

**Why this priority**: Owners want to sell again to those who bought. But it touches the law, and one careless owner can ruin the arrival of everybody's emails.

**Independent Test**: With the lock off in a test copy: a shopper agrees and confirms, gets a newsletter, and leaves with one press.

**Acceptance Scenarios**:

1. **Given** that the operator has not switched newsletters on, **Then** no owner and no shopper sees anything of them.
2. **Given** the order form, **Then** an empty tick asks "Tell me about new things from this store". Without it, the order is just as easy.
3. **Given** the tick, **Then** the shopper first gets one email and confirms it. Before that, they get no newsletter.
4. **Given** a newsletter, **When** the owner has written it, **Then** they see it as it will look, and how many people get it, before they send it.
5. **Given** any newsletter, **Then** it has a link that ends them at once and without signing in, and says who sends it.
6. **Given** an owner, **Then** they may send at most ***4*** newsletters a month, and only after the operator has allowed this store to.
7. **Given** too many complaints about one store, more than ***1 in 1,000*** and at least ***3***, **Then** its newsletters stop, and the operator decides.

---

### Edge Cases

- **Somebody else knows the owner's password**: they still need the owner's mailbox. The email says "This was not you?" and how to protect the account.
- **Somebody has just changed the account's email address**: "Now, for good" is closed for ***7 days***, so that a thief cannot send the link to themselves.
- **The owner's address is not confirmed, or does not work**: only "In 14 days" is offered, and the page says why.
- **A store that the operator has blocked, or about which a report is open**: only "In 14 days", so that nothing disappears during the check.
- **Work is running when the store is deleted**: it is stopped first. Credits that were not used up come back, as today.
- **Deleting breaks off in the middle**: the store stays offline, and deleting goes on by itself until everything is gone.
- **Two links were asked for**: only the newest works.
- **The order was changed or canceled before its email was sent**: the email says what is true at the moment of sending, as today.
- **A shopper's details were deleted**: nothing more is sent to them, as today.
- **Lettr is away for hours**: emails wait and are tried again, for up to ***3 days***. Today they are given up after five tries, which is only minutes. The operator sees how many were given up. An email with a link always brings a fresh one.
- **An old summary**: one that could not be sent on its day is left out, and not sent late.
- **Somebody marks a password email as spam**: important emails still go to them, and newsletters do not.
- **The logo cannot be loaded**: the store's name stands there in letters.
- **An owner has several stores**: each choice and each email names its store.
- **Lettr is replaced later**: everything but the reports of what arrived keeps working with another service.

## Requirements *(mandatory)*

### Functional Requirements

**Sending**

- **FR-1201**: All present messages to owners, helpers, and shoppers MUST be able to go out through Lettr, from one address of the operator's own domain.
- **FR-1202**: Following opens and clicks MUST be switched off for every email, and links MUST NOT be changed on the way.
- **FR-1203**: Messages MUST have three ranks: first signing in, safety, and deleting; then orders, payments, and plans; then everything else. A higher rank MUST go first, and the oldest first within a rank.
- **FR-1204**: ***20 percent*** of the daily amount MUST be kept for the first rank. If the amount is used up, all others MUST wait, and MUST NOT count as failed.
- **FR-1205**: One message MUST reach a person at most once, also after a broken connection or a restart.
- **FR-1242**: If the service is away, a message MUST be tried again for up to ***3 days***, with growing pauses, unless it makes no sense any more by then.
- **FR-1206**: The key for Lettr MUST be known only to the program that sends, and MUST NOT appear in a page, a log, or an answer. A test key MUST be refused on the real server.
- **FR-1207**: Without a service, everything that works today MUST go on working, and features that need one MUST say so or not appear.
- **FR-1208**: Automatic tests MUST NOT send anything to Lettr.

**New orders**

- **FR-1209**: Each new real order MUST bring the owner, and helpers for orders who want it, one email. From the ***11th*** within an hour, they MUST be put together.
- **FR-1210**: Emails to owners and helpers MUST NOT hold a shopper's name, phone number, address, or payment number.

**Deleting at once**

- **FR-1211**: Owners MUST be able to choose between "In 14 days", which is chosen at the beginning, and "Now, for good".
- **FR-1212**: "Now, for good" MUST need the store's name, the password, the code of the second step if it is switched on, a link from an email, and a last button while signed in as the owner.
- **FR-1213**: The link MUST work once, for ***60 minutes***, for one store and one owner. A newer one MUST end it. Opening it MUST change nothing.
- **FR-1214**: It MUST be refused while a real order is open, while the store is blocked or a report about it is open, with an address that is not confirmed or does not work, and for ***7 days*** after the account's address was changed. The reason MUST be said, and "In 14 days" MUST stay possible.
- **FR-1215**: Before the last button, the owner MUST read that nobody can bring the store back, how many products, orders, and receipts go, that receipts may have to be kept for years, and that backups hold a copy for up to 14 days.
- **FR-1216**: After the last button, the store MUST be offline at once, and everything that belongs to it MUST be deleted, exactly as after 14 days. Its web address MUST never be given to somebody else.
- **FR-1217**: A store that was deleted at once MUST NOT come back when a backup from before is restored.
- **FR-1218**: The owner MUST get an email when it is asked for, and one when it is done. The operator's record MUST keep that it happened, without a name.
- **FR-1219**: Nothing outside this store may change: other stores, the account, the plan, and paid credits MUST stay.

**What arrived**

- **FR-1220**: Store Builder MUST take in from Lettr whether an email arrived, bounced, or was marked as spam. Reports that do not prove that they come from Lettr MUST be refused, and the same report twice MUST count once.
- **FR-1221**: The operator MUST see these numbers by kind of email, without addresses and texts.
- **FR-1222**: The operator MUST be warned once at ***80 percent*** of the daily or monthly amount, and the amounts MUST be settings, because plans change.
- **FR-1223**: An address that does not exist MUST be marked. Nothing more MUST be sent to it, and its owner, or the owner of the order, MUST be told in Store Builder.
- **FR-1224**: Correcting the address MUST be enough. If the same address works again, the person MUST be able to take the mark away, and the operator MUST be told what to write to Lettr, because only Lettr can lift its own block. *(changed by the plan, R7)*

**Choices of owners**

- **FR-1225**: Owners and helpers MUST be able to switch new orders, stock, and the weekly summary on and off for each store, also from the email itself.
- **FR-1226**: Stock MUST bring at most one email a day for each store, and only when something has newly run low or out.
- **FR-1227**: The summary MUST show the same numbers as the dashboard for the same days.
- **FR-1228**: Messages of the first rank, and those about payments and the plan, MUST NOT be able to be switched off.

**How emails look**

- **FR-1229**: Messages to shoppers MUST show the store's name, logo, and main color with words that can be read on it. A version as plain text MUST always be there.
- **FR-1230**: Emails MUST load nothing from any website but Store Builder or the store.
- **FR-1231**: The email about a paid real order MUST hold its receipt, with the same numbers as its page.
- **FR-1232**: Answers of shoppers MUST go to the store's public contact address. The name of the sender MUST name the store and Store Builder.
- **FR-1233**: Words of owners and shoppers MUST be shown as words only, never as links, pictures, or code.

**Newsletters**

- **FR-1234**: Newsletters MUST be off until the operator switches them on, which waits for the lawyer, and until the operator has allowed the single store.
- **FR-1235**: Only shoppers who ticked an empty box and confirmed it by email MUST get them. The day and the words that they agreed to MUST be kept.
- **FR-1236**: Every newsletter MUST be able to be ended with one press, at once, and for this store only.
- **FR-1237**: The list MUST belong to one store. The owner MUST see how many are on it, be able to remove somebody, and get it with their download.
- **FR-1238**: Newsletters MUST NOT use more than half of a day's amount *(changed by the plan, R5)*, MUST be at most ***4*** a month for each store, and MUST stop at too many complaints.

**For all of it**

- **FR-1239**: All new emails and pages for shoppers MUST exist in English and Somali. Pages for owners follow today's rule.
- **FR-1240**: Lettr MUST be named in the list of personal data and in the draft of the privacy page before the first real email is sent, with what it gets, where, and for how long.
- **FR-1241**: What was sent MUST be kept for at most ***30 days***, without its text.

### Key Entities

- **Message**: whom it is for, its kind and rank, what became of it, and when. Never a link or a text.
- **Address that does not work**: which one, since when, and why.
- **Choices**: for each person and store, which emails they want.
- **Request to delete at once**: the store, the owner, until when the link works, and whether it was used.
- **Store that is gone**: only its number and the day, so that no backup brings it back.
- **Reader of a newsletter**: the address, the store, the day, and the words that they agreed to.
- **Newsletter**: the store, its text, when it went out, to how many, and how many arrived.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1201**: Of 20 real emails to four different email services, ***19*** are in the inbox within ***2 minutes***, and not among spam. *(needs the owner's domain and yes)*
- **SC-1202**: Somebody who forgot their password is signed in again within ***5 minutes***, without the operator.
- **SC-1203**: Of 1,000 pretended emails with broken connections and restarts, none reaches a person twice, and none is lost.
- **SC-1204**: With 500 waiting emails, one for a new password is still sent within ***1 minute***.
- **SC-1205**: After deleting at once, nothing of the store is found anywhere in the running system within ***5 minutes***, and nothing of a second store has changed.
- **SC-1206**: Restoring a backup from before brings back none of the stores that were deleted at once.
- **SC-1207**: Deleting at once is impossible if any one of the five proofs is missing: name, password, second step, link, last button.
- **SC-1208**: Of 5 owners, ***5*** understand before the last button that it cannot be undone. *(needs five people)*
- **SC-1209**: No email holds anything that reports that it was opened, or a link that leads through another website.
- **SC-1210**: All emails can be read in light and dark, on a phone, without pictures, and in both languages.

## Assumptions

- The operator makes the account at Lettr, proves the domain, creates the key, and enters it on the server. The key never goes into a chat or the project.
- The free plan comes first. When it is too small, the operator decides about paying. Nothing is bought by itself.
- Lettr says that it stores data in the EU and has an agreement about data protection ([source](https://lettr.com/pricing)). It keeps sent emails for about 10 days. The lawyer checks both.
- The prices and limits of Lettr were read on 2026-12-31. They are checked again before the plan.
- "Almost sold out", receipts, visitors, and the numbers of the dashboard are those that exist today.
- "Open" means a real order that is neither finished nor canceled, as today.

## Out of Scope

- Deleting a whole **account** at once. It keeps its 14 days.
- Receiving emails in Store Builder, and answering them there.
- Designing emails with an editor, and Lettr's own templates, lists, and AI assistant.
- Messages by WhatsApp or SMS.
- An own sending address for each store.

## What Waits for You

| What | When it is needed |
|------|-------------------|
| Your yes to this specification | ✅ Given on 2026-12-31 |
| An account at Lettr, and the proof of your domain | Before the first real email |
| Your yes to 20 real test emails (SC-1201) | After building |
| The lawyer: Lettr as a service, and newsletters | Before the first real email, and before newsletters |
| The Somali speaker: all new texts | Before Somali is switched on |
