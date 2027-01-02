# Feature Specification: Real Store Owners

**Feature Branch**: `004-real-users`

**Created**: 2026-12-26

**Status**: Draft. The three questions were answered on 2026-12-26. Approved by the project owner on 2026-12-26, with the changes to the
constitution.

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: User description: "Turn Store Builder from a demonstration into a product that real store owners can use. The first owners
come from Somalia. Money is decided later."

## In Short

Today, Store Builder is a well-tested demonstration for the project owner and invited people with invented businesses. After this
feature, a stranger can make an account, make and publish a store, get help, and leave again with their data deleted. The project
owner knows that everything runs, and can step in when something is wrong.

**What this does not change**: shoppers still cannot pay. Every order stays a test, and every page that says so today keeps saying it.
An owner who expects to sell must learn this **before** signing up.

**No real owner may be invited before a private AI text service is decided.** The present one may learn from what people write.

### Words used here

| Word | Meaning |
|------|---------|
| Owner | A person with an account who makes stores |
| Operator | You, the person who runs Store Builder |
| Shopper | A visitor of a published store. Shoppers have no account. |
| Offline | Shoppers cannot open the store. The owner still has everything. |
| DECIDE LATER | Needs a paid service or a decision about money. It is described here, but not chosen. |

### What was checked

Checked on 2026-12-26 in the code, in the server's setup, and in the English text of Somalia's law.

| Question | Found |
|----------|-------|
| Can a password be reset or changed? | No. There is only register, sign in, and sign out. |
| Is an email address checked? | No, only that it is written like one |
| Does signing out end all sessions? | No, only the one in this browser. A session lasts 7 days. |
| Can a stranger find out who has an account? | Yes. Registering with a used address says that it is in use. |
| Can a store go offline, or be deleted? | No. Only products, pictures of a search, and lines in a cart can be deleted. |
| Can an account be deleted, or data downloaded? | No |
| Does anybody hear of a failed backup? | No. It is only written into a record on the server. |
| Are there legal pages, or a way to report a store? | No |
| Are there limits for each owner? | No. There are limits for each job, each store, and each internet address. |
| Can the operator see accounts or block one? | No, except by looking into the database |
| Who can sign up? | Only addresses on a list in the server's settings |
| How many stores can be online? | 6 on the whole server |

## Somalia: What It Means

**This is not legal advice.** A lawyer who knows Somali law must confirm it. The article numbers come from the English text of the
[Data Protection Act, Law No. 005 of 2023](https://dataprotection.africa/wp-content/uploads/Somalia_DPA.pdf). Later changes and the
Authority's own rules were not checked in the original.

| The law says | Article | What Store Builder needs |
|--------------|---------|--------------------------|
| It also covers somebody outside Somalia who offers services to people in Somalia | 4 | Follow it, wherever the operator lives |
| Before data is collected, people must learn who collects it, why, who receives it, and which rights they have | 18 | A privacy page, and a short note where data is typed in, also at a store's checkout |
| People can get a copy, a correction, and deletion, free and without unreasonable delay | 20 | Story 2 |
| Taking back consent must be as easy as giving it | 21 | Nothing hidden behind an email to the operator |
| Under 18 is a child. From 16, a child can consent to online services. | 2, 16 | Owners must be 18 (assumption 4) |
| A written agreement and a list are needed for each service that handles personal data | 19 | A list of all services. Agreements: only the operator can sign them. |
| Data may leave Somalia only under certain conditions | 30, 31 | Say where data goes. The lawyer chooses the condition. |
| A leak that puts people at risk must be reported to the Authority within 72 hours, and to the people if the risk is high | 25, 26 | A written plan, a record of leaks, and a quick way to see who is affected |
| "Controllers of major importance" must register, renew it each year, and name a data protection officer | 32, 34 | **Ask the lawyer first.** Read word for word, the definition in article 2 could include even a small service that operates in Somalia. |

**Not found or not certain**

- A summary from 2024 names further duties from the Authority's rules, some from 1,000 people on. They were not checked in the original.
- News from October 2026 says that one house of parliament approved a Digital Transactions Bill. Whether it is law was not found.
- Whether an online seller must register a business was not found.

**What else follows from the first owners being in Somalia**

- Many will use a phone and a slow or costly connection (assumption: only partly supported by the figures that were found). So the new
  pages must be small and work on a phone.
- Somali shillings are not among the ten currencies today. US dollars are. This feature adds no currency (assumption 9).
- All pages are in English today. The pages that people must understand to trust Store Builder come in Somali too (decision 1).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A safe account (Priority: P1)

An owner proves that their email address is theirs, sets a new password when they forgot the old one, changes it, and signs out
everywhere after losing a phone.

**Why this priority**: Somebody who forgets their password today loses all their stores for good.

**Exists today**: register, sign in, sign out, well-protected passwords, and a limit on attempts.
**Missing**: everything else in this story.
**What the owner sees**: "Forgot your password?" at sign-in, and a new page "Your account".

**What can go wrong**: the message lands in spam; a link is opened twice or too late; somebody asks for links again and again to annoy
an owner; a thief is still signed in after the password was changed.

**Independent Test**: Make an account, confirm it, forget the password, set a new one, and check that a second browser is signed out.

**Acceptance Scenarios**:

1. **Given** a new account, **When** the owner has not confirmed the address, **Then** they can work on a store but not publish it,
   and the page says why and offers a new link.
2. **Given** a forgotten password, **When** the owner asks for a link, **Then** the answer is the same whether the account exists or
   not.
3. **Given** a valid link, **When** a new password is set, **Then** the link stops working and every old session ends.
4. **Given** a link that is older than its time or already used, **When** it is opened, **Then** the page says so and offers a new one.
5. **Given** a signed-in owner, **When** they change the password, **Then** they must type the present one, and all other sessions end.
6. **Given** two signed-in devices, **When** the owner chooses "Sign out everywhere", **Then** both are signed out.
7. **Given** that no email service is chosen yet, **When** an owner whom the operator knows needs a link, **Then** the operator can
   make one and hand it over personally.

**Check it yourself**: use "Forgot your password?" with your own account on your phone while your computer is signed in. The computer
must be signed out afterwards.

---

### User Story 2 - My data is mine (Priority: P2)

An owner takes a store offline and puts it back, downloads what belongs to them, and deletes a store or the whole account.

**Why this priority**: Nobody should put real plans into something they cannot leave. The law also gives this right.

**Exists today**: shoppers' names and email addresses are deleted from orders after 30 days.
**Missing**: everything else. A published store cannot even be closed.
**What the owner sees**: on "Publish", a button "Take offline". In "Your account", "Download my data" and "Delete my account". For each
store, "Delete this store".

**What can go wrong**: deleted by mistake; deleted by a thief; deleted while work is running; something left behind; deleted data comes
back when an old backup is restored; a new owner gets the old store's address, and shoppers are misled.

**Independent Test**: Publish a store, take it offline, put it back, download the data, delete the account, wait out the time for
thinking, and search every record for what is left.

**Acceptance Scenarios**:

1. **Given** a store that is online, **When** the owner takes it offline, **Then** shoppers see a friendly page without the store's
   content, no new order is possible, and one of the 6 places becomes free.
2. **Given** a store that is offline, **When** the owner puts it back, **Then** the same version opens at the same address. If no place
   is free, the page says so.
3. **Given** a store, **When** the owner deletes it, **Then** they must type its name and their password, it goes offline at once, and
   they have 14 days to change their mind.
4. **Given** 14 days have passed, **Then** all that belongs to the store is deleted, and nobody else ever gets its address.
5. **Given** an owner with two stores, **When** they delete the account, **Then** both stores go offline at once, and after 14 days the
   account and both stores are gone. Other owners' stores are untouched.
6. **Given** an owner, **When** they ask for their data, **Then** they get one file with their account, briefs, brands, products,
   pictures, and orders, that a person can open without Store Builder.
7. **Given** a backup from before the deletion, **When** it is restored, **Then** what was deleted is deleted again before the website
   opens.

**Check it yourself**: take Honeywick offline and open its address on your phone. Then put it back.

---

### User Story 3 - It keeps running (Priority: P3)

The operator is told when something stops, and can bring everything back from a backup.

**Why this priority**: Today customers would notice a failure before the operator does. It comes before inviting anybody.

**Exists today**: a backup each night, tested by restoring it, kept for 14 days on the same server, and written steps for restoring.
**Missing**: any alarm, a complete exercise of restoring on an empty server, and copies in another place.
**What the owner sees**: a plain note when something is out of order, such as "The AI service is not answering. Your work is saved."

**What can go wrong**: the server is down and so cannot send its own alarm; so many alarms that nobody reads them; an alarm that
contains private data; a backup that cannot be restored because the passwords are lost.

**Independent Test**: Stop each part one after another on a test copy. An alarm must come for each, and one message when it runs again.

**Acceptance Scenarios**:

1. **Given** a running system, **When** the website, the worker, the stores, or the previews stop, **Then** the operator gets an alarm
   that says in plain words what stopped, since when, and what to do first.
2. **Given** that the whole server is down, **Then** the alarm still comes, because the watcher is somewhere else.
3. **Given** a night whose backup failed or did not happen, **Then** the operator gets an alarm by the next morning.
4. **Given** an outside service that keeps failing, **Then** the operator gets one alarm, not one for each try.
5. **Given** an empty server and the newest backup, **When** the operator follows the written steps, **Then** owners can sign in, and
   published stores open again.

**Check it yourself**: I stop the worker for you, and you wait for the message on your phone.

---

### User Story 4 - Trust (Priority: P4)

Anybody can read who runs Store Builder, what happens to their data, and which rules apply. A shopper can see who is behind a store,
and report it.

**Why this priority**: The law asks for it before data is collected, and nobody should trust a service without a name.

**Exists today**: the note that every order is a test, and a line in each store about it.
**Missing**: all pages of this story, and any way to report a store.
**What the owner sees**: links to "Privacy", "Terms", and "Contact" on every page, one box to agree to the terms at sign-up, and a short
form for the contact page of their store.

**What can go wrong**: an owner enters a wrong name; an AI change removes the links; somebody uses reports as a weapon against another
store; texts are changed and nobody remembers what an owner agreed to.

**Independent Test**: As a shopper, find out who runs a store within three presses, and report it. As the operator, find the report.

**Acceptance Scenarios**:

1. **Given** any page of Store Builder, also signed out, **When** somebody looks at its end, **Then** they find Privacy, Terms, and
   Contact.
2. **Given** a store, **When** its owner has not filled in who they are and how to reach them, **Then** it cannot be published, and the
   page says what is missing.
3. **Given** a published store, **When** a shopper opens it, **Then** every page has links to the store's privacy and contact pages, and
   to "Report this store". An AI change can never remove them.
4. **Given** the checkout of a store, **When** a shopper is asked for a name and an email address, **Then** a short note beside it says
   why, who sees them, and that they are deleted after 30 days.
5. **Given** a shopper who reports a store, **When** they choose a reason and send it, **Then** they need no account, and the store
   stays online until the operator has decided.
6. **Given** new terms, **When** an owner signs in the next time, **Then** they see what changed, and what they agreed to earlier can
   still be looked up.

**Check it yourself**: open a store on your phone, and find the name of its owner and the report button.

---

### User Story 5 - Fair use (Priority: P5)

Each owner knows what they may use, sees it before it runs out, and cannot use up what belongs to others.

**Why this priority**: One person could use up all searches and pictures today.

**Exists today**: limits for each AI job, and the use of each job is counted.
**Missing**: limits and counts for each owner.
**What the owner sees**: in "Your account", four simple bars, such as "Pictures: 34 of 60 this month".

**What can go wrong**: two jobs at once go past a limit; a job stops halfway because a limit was reached; an owner pays with their limit
for a failure that was not their fault; many stores wait for the 6 places.

**Independent Test**: Give a test account small limits and reach each one, also with two jobs at the same moment.

**Acceptance Scenarios**:

1. **Given** an owner at 80 of 100 of a limit, **Then** they see a note where they use it, before it runs out.
2. **Given** a limit that is reached, **When** the owner tries again, **Then** nothing starts, and the page says what ran out, when it
   comes back, and what still works.
3. **Given** a job that started within the limit, **When** the limit is reached during it, **Then** the job is finished.
4. **Given** a job that failed because of Store Builder or an outside service, **Then** it does not count.
5. **Given** a reached limit, **Then** published stores stay online, and the owner can still change, download, and delete things by hand.

**Check it yourself**: I set your picture limit to 2, and you make 3 pictures.

---

### User Story 6 - The operator's overview (Priority: P6)

The operator sees all accounts, stores, work, problems, and reports in one place, and can block an account or a store.

**Why this priority**: With ten owners, looking into the database by hand is slow and dangerous. It needs the reports of Story 4 and the
counts of Story 5.

**Exists today**: nothing.
**Missing**: everything. It is not the store admin of `specs/003-store-admin`, which belongs to the owner of one store.
**What the owner sees**: nothing, unless they are blocked. Then they see why, and how to object.

**What can go wrong**: a stranger gets into it, which would open everything; the operator reads private texts out of curiosity; the
wrong account is blocked; a blocked person cannot get their data out.

**Independent Test**: Try to open it as a normal owner. Block a store and an account, and lift both again.

**Acceptance Scenarios**:

1. **Given** a normal owner, **When** they try any address of the overview, **Then** the answer is the same as for a page that does not
   exist.
2. **Given** the operator, **When** they open it, **Then** they must have proved who they are a second time, with more than the password.
3. **Given** the list of accounts, **Then** it shows the email address, the dates, the number of stores, the use, and problems, but no
   briefs, no texts, and no shoppers.
4. **Given** a report or a request for help, **When** the operator must see a private text, **Then** they write a reason first, access
   ends after one hour, and the owner can see in "Your account" when and why it happened.
5. **Given** a blocked store, **Then** it is offline at once, and the owner sees the reason and how to object.
6. **Given** a blocked account, **Then** its stores are offline and nothing can be made, but the person can still download their data and
   delete the account.

**Check it yourself**: sign in with a second, normal account and try to open the overview's address.

---

### User Story 7 - Open sign-up (Priority: P7)

Anybody can make an account without being invited. **It stays switched off until everything else is finished.**

**Why this priority**: It multiplies every mistake in the other stories, so it comes last.

**Exists today**: a list of allowed addresses in the server's settings, and at most 20 new accounts from one internet address in 15
minutes.
**Missing**: inviting people without changing settings, and protection against fake accounts.
**What the owner sees**: a sign-up page that says honestly what Store Builder can and cannot do.

**What can go wrong**: programs make thousands of accounts; many people behind one internet address, as is usual on mobile networks, are
taken for one attacker; real people cannot solve a puzzle; a wave of new people uses up everything.

**Independent Test**: With the switch on in a test copy, make accounts by program and by hand, also many from one address.

**Acceptance Scenarios**:

1. **Given** that sign-up is closed, **When** the operator invites an address, **Then** that person can make an account, and nobody else.
2. **Given** that sign-up is closed, **When** somebody else tries, **Then** the page says so kindly.
3. **Given** that sign-up is open, **Then** a new account can do nothing that costs money before its address is confirmed.
4. **Given** that sign-up is open, **When** the operator closes it, **Then** it is closed within a minute, and existing owners notice
   nothing.
5. **Given** the check against fake accounts, **Then** a person with a keyboard only or a screen reader can pass it.

**Check it yourself**: invite a friend's address, and let another person try without an invitation.

---

### Edge Cases

- **An owner with a wrong email address** cannot confirm it. They can correct it after typing their password. The old address gets a
  message.
- **An owner lost both the password and the mailbox**: the operator can help only after checking who the person is. The operator writes
  down how, and the reason is recorded.
- **Deleting while work is running**: the work is stopped first. Nothing may be saved for a store that is being deleted.
- **Deleting an account that is blocked** is possible. The operator keeps only what a lawyer says must be kept.
- **An owner comes back within the 14 days**: they can sign in and stop the deletion. The stores stay offline until they put them back.
- **The mail service is down**: the page says that the message may take longer. Nothing else stops.
- **Stores published before this feature** need the owner's name and contact too. Owners get 30 days. Then the store goes offline,
  and nothing is deleted.
- **A shopper asks for deletion before the 30 days**: the store's contact page says whom to ask, and the owner can delete the name and
  address of one order.
- **The last operator loses access**: a sealed way back in is written down and kept outside the server.
- **Many reports for one store in a short time** appear as one entry with a number.

## Requirements *(mandatory)*

You own all requirements. I build them, unless "What only you can do" names them. Numbers in **bold italics** are proposals that the
operator can change without a new version.

### Functional Requirements

| ID | Requirement | It is met when | Story |
|----|-------------|----------------|-------|
| **FR-301** | An owner MUST confirm their email address before they can publish a store. | Without it, publishing is refused on the server too. **Ends on the day of credits (009, FR-808).** | 1 |
| **FR-302** | An owner MUST be able to set a new password with a link that works once and for ***60 minutes***. | A used or old link is refused, and says so. | 1 |
| **FR-303** | No public page may reveal whether an email address has an account. | Registering and asking for a link give the same answer for a used and an unused address. | 1 |
| **FR-304** | An owner MUST be able to change the password and the email address, after typing the present password. | A wrong password changes nothing. A new address counts only after it is confirmed. | 1 |
| **FR-305** | An owner MUST be able to sign out everywhere. A new password MUST end all other sessions. | A second browser is signed out at its next press. | 1 |
| **FR-306** | Important changes to an account MUST be reported to its email address. | A new password, a new address, and a deletion each send one message, without secrets in it. | 1 |
| **FR-307** | Without an email service, the operator MUST be able to make a confirming or password link for one person. | The link follows FR-302, and making it is recorded. | 1 |
| **FR-308** | An owner MUST be able to take a store offline and put it back. | Shoppers see it within a minute. Orders and texts of the store are not reachable while it is offline. | 2 |
| **FR-309** | An owner MUST be able to delete a store, with ***14 days*** to change their mind. | It is offline at once. After the time, no record that belongs to the store is left. | 2 |
| **FR-310** | An owner MUST be able to delete their account and all its stores in the same way. | After the time, a search for their email address, names, and texts finds nothing outside of backups. | 2 |
| **FR-311** | Deleted data MUST disappear from backups within ***14 more days***, and MUST NOT return when a backup is restored. | A test restores an old backup, and the deleted store is gone before anybody can open the website. | 2 |
| **FR-312** | An owner MUST be able to download their data in one file. | It holds all points of scenario 6, and nothing of other owners. | 2 |
| **FR-313** | The address of a deleted store MUST NOT be given to another store. | A second store with the same name gets another address. | 2 |
| **FR-314** | An owner MUST be able to delete a shopper's name and email address from an order before the 30 days. | The order stays, without the person. | 2 |
| **FR-315** | The operator MUST get an alarm when the website, the stores, the previews, the worker, or the database stops. | Each one is stopped in a test, and each alarm comes. | 3 |
| **FR-316** | The watcher MUST NOT run on the server that it watches. | With the whole server off, the alarm comes. | 3 |
| **FR-317** | The operator MUST get an alarm when no good backup was made for ***26 hours***, when space runs low, or when an outside service keeps failing. | Each one is tested. A lasting problem sends one alarm, and one message when it is over. | 3 |
| **FR-318** | Alarms MUST NOT contain names, email addresses, texts, or passwords. | Planted private words never appear in an alarm. | 3 |
| **FR-319** | There MUST be written steps to restore everything on an empty server, and they MUST be tried. | Somebody follows only the written steps, and it works. The time is recorded. | 3 |
| **FR-320** | Store Builder MUST have pages for privacy, terms, and contact that anybody can open. | They are reachable from every page. No text is published before the operator approves it. | 4 |
| **FR-321** | The privacy page MUST name who runs Store Builder, which data is collected, why, on which basis, for how long, which services receive it, in which countries, and which rights people have. | A list compares it with each service that is really used. | 4 |
| **FR-322** | A new owner MUST agree to the terms and say that they are 18 or older. The version and time MUST be kept. | Without it, no account is made. An older version can still be read. | 4 |
| **FR-323** | Each store MUST have a contact page and a privacy page. Without the owner's name and one way to reach them, it cannot be published. **Publishing now writes both by itself, and shows them before (009, FR-809).** | The server refuses it too. | 4 |
| **FR-324** | Links to these pages and to "Report this store" MUST be on every page of every published store, and no AI change may remove or hide them. | An AI change that tries it is refused. Stores that are already online get the links without a new design. | 4 |
| **FR-325** | Where a shopper types personal data, a short note MUST say why, who sees it, and for how long. | It is visible before the first field. | 4 |
| **FR-326** | Anybody MUST be able to report a store with a reason, without an account. | The operator sees it. Reports alone never take a store offline. | 4 |
| **FR-327** | There MUST be a record of leaks and a written plan for the first 72 hours. | In an exercise, the operator can name the affected people within one hour. | 4 |
| **FR-328** | (From the day of credits on, [008](../008-credits/spec.md) replaces the limits for AI work, searches, and pictures.) Each owner MUST have limits for stores, stores online, AI work, searches, and pictures. | Two requests at the same moment cannot go past a limit. | 5 |
| **FR-329** | An owner MUST see their use, a note from 80 of 100 on, and a clear page when a limit is reached. | Scenarios 1 and 2 of Story 5 | 5 |
| **FR-330** | A reached limit MUST NOT stop running work, close a store, or prevent an owner from leaving. Failures that are not the owner's MUST NOT count. Of failures that come from the request itself, the first 10 in a month MUST NOT count, and later ones MUST. | Scenarios 3 to 5 of Story 5 | 5 |
| **FR-331** | The operator MUST have an overview of accounts, stores, work, problems, reports, and use. | It opens only after a second proof. Everybody else gets the answer for a page that does not exist. | 6 |
| **FR-332** | The operator MUST be able to block and unblock an account or a store, with a reason that the owner sees. | It works within a minute. A blocked person can still download and delete. | 6 |
| **FR-333** | Private texts, pictures that are not published, and shoppers' data MUST stay closed to the operator, except after writing a reason, for ***one hour***, and for one store. | Without a reason, the server refuses. The owner can see each access. | 6 |
| **FR-334** | Every action of the operator MUST be recorded, and nobody can change the record from the overview. | Each kind of action leaves one entry. | 6 |
| **FR-335** | The operator MUST be able to invite people and to open or close sign-up without a new version. | It works within a minute. "Closed" is the setting at the start. | 7 |
| **FR-336** | With open sign-up, accounts that are not confirmed MUST NOT start AI work, searches, or pictures, and are deleted after ***7 days***. | A test makes 100 of them, and nothing is used. | 7 |
| **FR-337** | Protection against fake accounts MUST NOT shut out people who share one internet address. | 50 people from one address within an hour can sign up. | 7 |
| **FR-338** | The sign-up page MUST say that a new store takes only test orders, and that shoppers can pay once the operator has allowed it (changed on 2026-12-30, because allowed stores take real orders). | It is visible before the first field. | 7 |
| **FR-339** | Sign-up, sign-in, account, legal pages, and emails MUST exist in Somali and English. A person can switch at any time, and the choice is remembered. | Each of these pages and emails exists in both languages, and a Somali speaker has approved the Somali text. | 1, 4 |
| **FR-340** | A store's contact page MUST be able to show a phone or WhatsApp number, only if the owner enters one. | It says that Store Builder takes no part in a sale agreed there. Removing the number removes it from the store within a minute. | 4 |

**Proposed limits for each owner** (the operator can change them, also for one person)

| What | Limit | Why this number |
|------|-------|-----------------|
| Stores | ***3*** | Enough to try, and small enough to manage |
| Stores online | ***1*** | Only 6 places exist on the server |
| AI work in a month | ***30*** | One new store and many small changes |
| Searches in a month | ***100*** | The search service has 1,000 free calls a month for everybody |
| Pictures in a month | ***60*** | The picture service stops for everybody at its daily amount |

### Non-Functional Requirements

| ID | Requirement | It is met when |
|----|-------------|----------------|
| **NFR-301** | The data of each owner and store MUST stay apart, also in downloads, deletion, limits, and the overview. | Tests with two owners and two stores for each new action |
| **NFR-302** | New pages MUST meet WCAG 2.2 AA, in light and dark, from 360 to 1440 pixels. | The same automatic checks as today |
| **NFR-303** | New pages MUST be usable on a slow phone connection. | **Proposed target**: the text is readable within 5 seconds at 400 kilobits a second |
| **NFR-304** | Links for passwords and confirming, and the operator's second proof, MUST NOT appear in records, alarms, or the database in readable form. | Planted secrets are searched for, as today |
| **NFR-305** | Published stores MUST keep working during and after each release of this feature. | Every store that is online opens after each release |
| **NFR-306** | Without email, alarm, or AI services, everything else MUST keep working. | Each service is switched off in a test |
| **NFR-307** | The AI's sealed box MUST stay without secrets, and no AI may read accounts, reports, or legal texts. | The present tests, with the new data added |

### Must Stay as It Is

Separate data for each store, the AI's sealed box without secrets, the owner's approval before anything goes online, shoppers' names
deleted after 30 days, published stores that keep working, light and dark mode, and WCAG 2.2 AA.

### Not Part of This

Payments from shoppers, shipping, taxes, own web addresses for stores, several people for one store, more currencies, a second server,
and an app.

### Key Entities

- **Account**: email address, whether it is confirmed, the state (active, blocked, being deleted), and the agreed version of the terms
- **One-time link**: for whom, for what, and until when
- **Store**: gets the states "offline", "blocked", and "being deleted", and the owner's public name and contact
- **Deletion**: what is deleted, when it was asked for, and when it is final. A short entry without personal data stays, so that a
  restored backup can be cleaned.
- **Use**: how much an owner used of each limit in this month
- **Report**: the store, the reason, a text, the time, and the decision
- **Operator's record**: who did what, when, to which account or store, and why
- **Leak**: what happened, who is affected, and what was done

## Success Criteria *(mandatory)*

### Measurable Outcomes

These are **proposed targets** until they are measured.

- **SC-301**: 9 of 10 people who forgot their password are back in their account within 5 minutes, without help.
- **SC-302**: An owner can take a store offline in under 1 minute, and shoppers no longer see it 1 minute later.
- **SC-303**: After the time for thinking, a search in all records finds nothing of a deleted account.
- **SC-304**: For 10 of 10 failures made on purpose, the operator is told within 10 minutes. For backups, by the next morning.
- **SC-305**: The operator, or somebody who helps, brings everything back on an empty server within 4 hours, with the written steps only.
- **SC-306**: 5 of 5 shoppers find out who runs a store, and how to report it, within 1 minute.
- **SC-307**: No owner can use more than their limits, and no published store closes because of one.
- **SC-308**: The operator can block a store within 2 minutes of reading a report.
- **SC-309**: 4 of 5 invited owners make and publish a store without help, and all 5 can say that shoppers cannot pay.
- **SC-310**: With open sign-up, 1,000 fake attempts use no AI work, no searches, and no pictures.

## Small Releases

After each one, real people can use more than before.

| Release | What it brings | Stories | Who can use Store Builder then |
|---------|----------------|---------|--------------------------------|
| 1 | Take offline, download, delete | 2 | Invited testers with invented businesses, who can now also leave |
| 2 | Safe account, at first with links handed over personally | 1 | The same people, who no longer lose their stores |
| 3 | Alarms and a tried way to restore | 3 | The same people, and you hear of problems first |
| 4 | Legal pages, contact, and reports | 4 | More testers. The texts need your lawyer. |
| 5 | Limits, then the overview and blocking | 5, 6 | **The first real owners, by invitation**, if the list below is done |
| 6 | Open sign-up | 7 | Everybody |

Release 1 comes before Release 2, although a safe account matters more, because it needs no email service and can be finished at once.

**Before the first real owner**: Releases 1 to 5, the private AI service, emails or links handed over personally, backups in another
place, legal texts from a lawyer, and one complete run on the real server.

**Before open sign-up**: all of that, an email service, and more room than 6 stores.

## Money: Decide Later

| What | What it must do | What can be built and tested without it |
|------|-----------------|------------------------------------------|
| Private AI text service | Not learn from texts, say so in a contract, say in which country it works, and be fast enough for several owners | Everything in this feature. **No real owner before it is decided.** |
| Sending emails | Deliver to usual mailboxes, prove that the sender is real, and keep no copies longer than needed | All of Story 1, with a pretend mailbox and links handed over personally |
| Backups in another place | Keep copies outside the server, locked, for a limited time | Restoring, with copies moved by hand |
| More server power | More than 6 stores online, and several owners working at once | All stories, with at most 6 stores online |
| Prices for owners | Decide whether owners pay | The limits, which are free of prices |
| Legal advice | Confirm the table about Somalia, and write or check the texts | The pages, with a clear mark "draft", never shown to the public |
| A watcher outside the server (added by me) | See when the website is gone, and reach your phone | All alarms, with a pretend receiver |

## Who Does What

| Only you can do | I can do |
|-----------------|----------|
| Say in which country you run Store Builder, and give a public contact | Build the pages and keep all texts in one place |
| Find a Somali speaker who checks the Somali texts (you, or somebody you trust) | Write the first version in both languages |
| Find a lawyer, and approve every legal text | Write a list of what the texts must cover |
| Ask the lawyer about registering with the Authority, a data protection officer, and sending data abroad | Make the list of data, services, and countries |
| Choose and pay for services, sign their agreements, and put in their keys | Connect and test them |
| Say what may not be sold | Build reporting and blocking |
| Decide about reports, blocking, and objections | Show what is needed to decide |
| Keep the passwords and the way back in outside the server | Write the steps, and practice them with you |
| Invite people, and open sign-up | Build the switch |

## What Must Change in the Constitution

The project owner approved these four points on 2026-12-26. They are in version 1.4.0 of the constitution.

| Where | Today | Proposal | Why |
|-------|-------|----------|-----|
| Principle IV, Store Isolation | Every access is checked against one store, through a layer that always filters by store | Add: the operator may see counts and states of all stores. Private content only with a recorded reason, for one store, and for a limited time. | Story 6 is not possible otherwise, and the exception must be narrow |
| A new Principle VII, People's Data | Not there | People can see, take, and delete their data. No service that learns from owners' texts is used for real owners. | Today this is only a note, and it is the main promise to real owners |
| Technology and Scope | Speaks only of the MVP | Say which limits stay after the MVP: no payments and no outside commerce platform. Add email and alarm services, through parts that can be exchanged. | The project is growing beyond the MVP |
| Release gate | Only for the MVP | Add: "Before the first real owner" and "Before open sign-up", as above | So that nobody opens too early |

It is version 1.4.0, because rules were added and none was removed.

## Decisions

The project owner answered on 2026-12-26.

1. **Language**: sign-up, sign-in, account, legal pages, and emails come in Somali and English. Everything else stays in English for now.
2. **Who runs Store Builder**: the project owner as a person, until a lawyer says otherwise. **Still open: the country.** It is needed
   before the lawyer can say which laws apply besides Somalia's, and before the privacy page can be shown.
3. **Phone or WhatsApp on a store**: allowed, if the store's owner wants it. A sale that is agreed there is between the owner and the
   shopper.

## Assumptions

1. Invited owners come first. Open sign-up is a later decision.
2. There is one operator. Helpers with their own access come later.
3. 14 days to change one's mind about deleting, and backups that are kept for 14 days. So everything is gone after 28 days.
4. Owners must be 18, although the law allows consent from 16, because owners agree to terms and sell things.
5. People say themselves that they are 18. No identity papers are collected. A lawyer must confirm that this is enough.
6. The owner's contact is public. A home address is not asked for, unless the lawyer says that it is needed.
7. The project owner's own account has no limits. Accounts that exist today count as confirmed, because the operator allowed each
   address. Honeywick gets its contact page like every other store.
8. A month for the limits begins on its first day, in world time (UTC).
9. Prices stay in the ten present currencies. Whether shillings are needed is a question for the first owners.
10. The country of the server and of each service was not checked. It must be, before the privacy page is written.
11. The store admin (`specs/003-store-admin`) is separate. Whichever is built second must include the other's data in downloads and
    deletion.
12. Two extra browser locks and automatic checks of packages, both in `docs/production-ready.md`, are small and can be done at any time.
