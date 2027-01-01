# Feature Specification: Less Typing, From an Idea to a Live Link

**Feature Branch**: `009-less-typing`

**Created**: 2026-12-28

**Status**: Approved on 2026-12-28, with the PDF package and the pictures for more credits

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: Nine requirements of the project owner from 2026-12-28

## In Short

An owner writes **one text** about the business. The AI fills in everything else, and the owner only corrects what is wrong. Nothing is asked twice. "Publish" ends with the link of the store, and not with a form.

## What Was Found

I compared each requirement with the program of today.

| No. | You want | Today | Change |
|-----|----------|-------|--------|
| 1 | AI suggests business details | Only the description is free. Kind of products and customers **must** be typed. Name and style can be left empty. | Only the description is needed |
| 2 | Two border mistakes fixed | The first box has two inputs, each with its border | A picture from you |
| 3 | Brand as a PDF, and the whole brand for the next AI | No PDF. The product AI gets **nothing** of the brand. The design AI gets no name, slogan, or words to use and avoid. | Both |
| 4 | Somalia instead of USA | "USA" is written nowhere. The country is never asked for, so **the AI guesses** one. | Somalia is given to the AI, and can be changed |
| 5 | Product pictures in the preview | Gray placeholders, until the owner makes and keeps each picture | Pictures are made together with the store |
| 6 | AI fills input fields | Plan and brand are filled. Business idea, contact, delivery, and payment are not. | Filled where something is known |
| 7 | No email confirmation when publishing, and a live link | Publishing is refused before the email address is confirmed, and before a contact form is saved | Both steps go. The link is shown. |
| 8, 9 | Nothing asked twice | The list is below | One place for each detail |

### What is asked twice today

| Detail | Asked at | Afterwards |
|--------|----------|------------|
| Name of the store | New store, business idea, brand, contact | Suggested by the AI once. Changed on the brand page only. |
| Kind of products, customers | Business idea, and again in the plan | The plan only |
| Where customers live | A question of the AI, the plan, and the delivery areas | The country at the start. Delivery areas begin with it. |
| Email | Account, contact | The account. It can be changed for shoppers. |
| Phone | Contact, mobile money | Contact. Mobile money begins with it. |
| Name of the person who gets the money | Contact, mobile money, bank | Typed once, and filled in for the others |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One text is enough (Priority: P1)

An owner describes the business, presses once, and reads a finished plan.

**Independent Test**: Write only "I sell handmade bags for women in Mogadishu", and get to a plan without another field.

**Acceptance Scenarios**:

1. **Given** only a description, **When** the owner begins, **Then** the plan has customers, kinds of products, style, name, country, and prices. Each can be changed.
2. **Given** something was guessed, **When** the owner reads the plan, **Then** it is marked as a suggestion.
3. **Given** no country in the text, **Then** it is **Somalia**, and prices are in US dollars. **Given** another country in the text, **Then** that one counts.
4. **Given** a text that is too short to understand, **Then** the owner reads what is missing. This is the only case with a question.

### User Story 2 - Nothing twice (Priority: P1)

**Independent Test**: Go from the idea to a published store with real orders, and write down each field that asks for something already known.

**Acceptance Scenarios**:

1. **Given** a detail that is known, **When** a later page needs it, **Then** it is filled in, and can be changed there.
2. **Given** an owner changes a filled-in detail, **Then** the change stays, and no AI writes over it.
3. **Given** a phone number or a name for payments, **Then** it is **never made up**. If it is not known, the field is empty.

### User Story 3 - Publishing gives the link (Priority: P1)

**Independent Test**: A new owner with a paid plan presses "Publish", and opens the link on a phone.

**Acceptance Scenarios**:

1. **Given** a finished store, **When** the owner presses "Publish", **Then** no email has to be confirmed, and no form has to be filled in.
2. **Given** the store is online, **Then** the link is large, with buttons to open, copy, and share it with WhatsApp.
3. **Given** shoppers must know who is behind a store, **Then** the page shows before publishing what they will see: the store's name and the account's email address, with "Change".

### User Story 4 - Pictures in the first preview (Priority: P2)

**Independent Test**: Make a store with 8 products. The preview shows 8 pictures and no gray box.

**Acceptance Scenarios**:

1. **Given** products without a picture, **When** the store is made, **Then** the AI makes one for each, and the main picture too.
2. **Given** a picture that fails, **Then** the store is still made, and that place says so.
3. **Given** pictures by AI can be wrong, **Then** the preview says so, and the owner can change each one. Shoppers see them only after publishing.

### User Story 5 - The brand as a file, and for every AI (Priority: P2)

**Independent Test**: Download the PDF, and compare the texts of products and the design with it.

**Acceptance Scenarios**:

1. **Given** a brand, **When** the owner presses "Download as PDF", **Then** they get one or two pages: name, slogan, description, colors with their codes, font, tone, and words to use and to avoid.
2. **Given** a changed brand, **Then** the PDF shows the change.
3. **Given** a finished brand, **When** the next AI begins, **Then** it gets **all** of it, and product texts follow its tone and words.

### User Story 6 - Clean borders (Priority: P3)

**Independent Test**: The two places of your picture, in light and dark, on a phone and a computer.

### Edge Cases

- No paid plan, once credits are switched on → the AI fills in nothing, because it costs you money. The owner can still type everything, as in 008.
- The text names several countries → the plan names all, and the first one is where delivery begins.
- Someone signs up with a stranger's email address → see "What You Should Know".
- The AI for pictures is off, or its free amount is used up → the store is made with placeholders, and says when to try again.
- Stores from before → nothing is written over. Their owners read nothing new, except the link and the PDF.

## Requirements *(mandatory)*

### Functional Requirements

| ID | Requirement | How it is proven | Story |
|----|-------------|------------------|-------|
| **FR-801** | Only the description of the business MUST be needed to begin. | A plan from one sentence | 1 |
| **FR-802** | The AI MUST suggest customers, kinds of products, style, name, and prices from it, and mark them as suggestions. | 10 different texts | 1 |
| **FR-803** | Where no country is named, it MUST be Somalia, with US dollars. The owner MUST be able to change both. | Texts with and without a country | 1 |
| **FR-804** | The AI MUST NOT ask questions, except when the text cannot be understood. | The same 10 texts | 1 |
| **FR-805** | Each detail MUST have one place where it is kept. Every other page MUST fill it in from there. | The list above, page by page | 2 |
| **FR-806** | What an owner has changed MUST NOT be written over by AI. | A changed field, and then new AI work | 2 |
| **FR-807** | Phone numbers, account numbers, and names of people MUST NOT be made up. | No such detail is known | 2 |
| **FR-808** | Publishing MUST work without a confirmed email address, from the day on which credits begin (see "What You Should Know", 1). | A new account with a paid plan | 3 |
| **FR-809** | Publishing MUST NOT need a form. What shoppers will see about the owner MUST be shown before. | A first publication | 3 |
| **FR-810** | After publishing, the link MUST be shown with open, copy, and share. | On a phone | 3 |
| **FR-811** | Real orders MUST still need a confirmed email address and a phone number. | A store without them | 3 |
| **FR-812** | Making a store MUST make a picture for each product without one, and the main picture. | 8 products | 4 |
| **FR-813** | The price in credits MUST name the pictures before the button is pressed. | The button | 4 |
| **FR-814** | A failed picture MUST NOT stop the store. | A picture service that is off | 4 |
| **FR-815** | An owner MUST be able to download the brand as a PDF, with every part of it. | Compared part by part | 5 |
| **FR-816** | The AI for products and the one for designs MUST get the whole brand. | What was sent to them | 5 |
| **FR-817** | The box for the idea MUST be one input with one border, like in a chat. | Seen on a phone and a computer, in light and dark | 6 |

### Requirements for Quality

| ID | Requirement | How it is proven |
|----|-------------|------------------|
| **NFR-801** | From the description to a live link, an owner MUST have to type at most ***1 field***, and press at most ***8 buttons***. | Counted in a browser |
| **NFR-802** | Every page MUST stay usable on a phone, and in light and dark | The present checks |
| **NFR-803** | All words for owners MUST exist in English, and in Somali where the page has Somali today | As before |

## Success Criteria *(mandatory)*

- **SC-801**: Of 10 different descriptions, at least 9 lead to a plan that the owner accepts with at most 2 changes.
- **SC-802**: On the way from idea to link, no detail is asked for twice.
- **SC-803**: The first preview of a new store shows a picture for at least 9 of 10 products.

## What You Should Know

1. **Without the email confirmation, anybody can sign up with somebody else's address, and publish with it.** Shoppers would then see a wrong address. Two things make this rare: publishing needs a paid plan once credits begin, and you can block a store. **Until credits are switched on, this protection is missing.** So I propose: it goes away together with the day of credits.
2. **A lost password cannot be helped** if the email address was wrong. The account page will still ask for confirmation, but nothing waits for it.
3. **Pictures cost.** A store with 8 products needs 9 pictures, so 9 credits more: ***21 instead of 12***. Cloudflare's free amount is enough for about 95 pictures a day, for all owners together.
4. **The PDF needs one free, small package** for the program. I would add none without your yes.
5. **It takes longer.** Products can only begin when the brand is finished, and pictures are made one after the other.

## Assumptions

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

1. No AI work of its own is needed for the suggestions. They come with the plan, at the same price of 15 credits.
2. US dollars stay the usual currency, also for Somalia. The list does not get the Somali shilling, unless you want it.
3. The law asks who is behind a store. So the contact page of a store stays, and only the form in the way goes.
4. The final checks of [008](../008-credits/tasks.md) (T780 to T785) come first, because this changes the same pages.

## Needs You

| What | Why |
|------|-----|
| A screenshot of the two borders, or the names of the two pages | I cannot find out which ones you mean |
| Your yes to the free PDF package | It is new in the project |
| Your lawyer: is the store's name and an email address enough on the contact page? | Before the form goes away for real owners |
