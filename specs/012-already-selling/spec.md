# Feature Specification: I Already Sell

**Feature Branch**: `012-already-selling` (no branch was made; the work goes on in `main`)

**Created**: 2026-12-31

**Status**: Approved by the owner on 2026-12-31, with all numbers in ***bold italics***. Nothing is built.

**Changed on 2026-12-31**: the owner dropped every step that waited for a lawyer or a Somali speaker. The owner decides alone. Where this
specification still names one of them, read "the owner".

**Input**: "Not everyone builds a store from scratch. Some already have their products, their business, and their name." One question at the start decides the way. Whoever has an idea goes the present way. Whoever already sells goes a short way with their own name, logo, photos, and prices.

**Preview**: [preview.html](preview.html) shows the way with invented examples. Where it differs from this text, this text counts.

## In Short

Today, everybody begins with "What will you sell?", and the AI invents a plan, a name, and products. Somebody who has sold dresses on WhatsApp for three years needs none of that. They need their own things online.

With this feature, they answer one question, and then follow four steps: **your business, your products, how you sell, look and publish**. They begin with the photos on their phone.

**The one rule**: What belongs to the owner is never invented. The AI may suggest words and colors. It never makes up a price, a size, a material, or a picture of a product that really exists.

### What Exists, and What Is New

| Part | Today | New |
|------|-------|-----|
| The question at the start | ❌ Everybody describes an idea | **New** |
| Four short steps | ❌ Eight steps, beginning with a brief and a plan | **New** |
| Own photos for products | ❌ Pictures come from the AI or from a supplier | **New** |
| Many photos at once | ❌ | **New** |
| Names and descriptions suggested from a photo | ❌ | **New** |
| Own logo | ❌ Stores show only their name | **New** |
| Own name and colors without AI | Only by changing what the AI made | **New** |
| Ready-made looks without AI | One standard design | **New: three** |
| Products from a table, or typed by hand | ✅ | Nothing. It is reused. |
| Sizes, colors, and stock | ✅ | Asked later, and only if wanted |
| Payment, delivery, test orders, publishing | ✅ | Nothing. They are reused. |

### What You Must Know First

1. **Suggestions from photos need an AI that can see pictures.** Whether the present AI service can, and what it costs, is checked before the plan is written. Without it, everything else still works, and owners type names and descriptions themselves.
2. **From the day on which credits begin, AI and publishing need a paid plan** (008). An owner without one can still bring in photos, names, prices, and a logo. They are told this at the beginning, and not at the last button.
3. **Photos go to an outside AI service** when suggestions are wanted. The owner reads this before, and can say no.

## Clarifications

### Session 2026-12-30

- Q: How many answers does the first question have? → A: Two: "I already sell" and "I have an idea".
- Q: Where is it asked? → A: On the front page, before signing up.
- Q: What do they bring first? → A: Photos, many at once. Each photo becomes one product. A table stays possible.
- Q: What does the AI do with a photo? → A: It suggests a name and a description.

### Session 2026-12-31

- Q: Does the way in the preview fit, with three additions? → A: Yes. Several photos of one product can be put together. Sizes and colors are asked after the price, and only if wanted. That publishing needs a paid plan is said early, once plans begin.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The question at the start (Priority: P1)

A visitor chooses "I already sell" or "I have an idea", and is then led the way that fits.

**Why this priority**: Without it, nobody finds the short way.

**Independent Test**: Choose each answer signed out and signed in. The idea way is as it was, and the other one begins with "Your business".

**Acceptance Scenarios**:

1. **Given** a visitor on the front page, **Then** they see both answers with one sentence each, and no field to fill in yet.
2. **Given** "I have an idea", **Then** today's box for the idea appears, and everything after it is as before.
3. **Given** "I already sell", **When** the visitor signs up or signs in, **Then** they arrive at "Your business", and are not asked again.
4. **Given** an owner with a store who creates another one, **Then** they are asked the same question.
5. **Given** a wrong choice, **When** the owner changes it before the store is created, **Then** nothing that they entered is lost.
6. **Given** that credits have begun and the owner has no plan, **Then** they read before the first step that publishing and AI need one, what it costs, and what works without it.

---

### User Story 2 - From photos to products (Priority: P1)

An owner chooses many photos on their phone. Each one becomes a product. They check the names, enter prices, and are done.

**Why this priority**: It is the heart of the feature. Entering products one by one is what makes people give up.

**Independent Test**: Choose 10 photos on a phone. Ten products appear with these photos, and only names, descriptions, and prices are open.

**Acceptance Scenarios**:

1. **Given** 10 chosen photos, **Then** there are 10 product drafts, each with its photo, while the owner sees how many are done.
2. **Given** that suggestions are wanted, **Then** each draft receives a name, a description, and a category, marked "Suggested by the AI. Please check it."
3. **Given** a photo from which something cannot be seen, such as material, size, or brand, **Then** the suggestion does not mention it.
4. **Given** a product without a price, **Then** the price is empty and named as missing. The AI never suggests one here.
5. **Given** several products without a price, **When** the owner enters one price for all, **Then** only the empty ones receive it.
6. **Given** three photos of the same dress, **When** the owner puts them together, **Then** they are one product with three photos, and the first is the main one. They can take them apart again.
7. **Given** a product with a name and price, **When** the owner chooses "It has sizes or colors", **Then** they can enter them. Nobody is asked who does not choose it.
8. **Given** a name that the owner typed while the AI was still looking, **Then** the suggestion does not replace it.
9. **Given** one photo that cannot be used, **Then** it is named with the reason, and all others go on.
10. **Given** that the connection breaks after 6 of 10 photos, **When** the owner returns, **Then** the 6 are there, and only the others must be chosen again.
11. **Given** that the AI does not answer, or the owner does not want it, **Then** everything can be typed by hand, and no credits are charged for what was not suggested.

---

### User Story 3 - Name, logo, and colors of their own (Priority: P1)

An owner enters the name of their business, chooses their logo, and one color. That is the whole brand.

**Why this priority**: Their customers must recognize the shop. A store cannot be created without a brand, and today only the AI can make one.

**Independent Test**: Enter a name, a logo, and a color with the AI switched off. The store shows all three.

**Acceptance Scenarios**:

1. **Given** a name, a few words about what they sell, and a phone number, **Then** the owner can go on. Logo and color are not needed.
2. **Given** a logo, **Then** up to three colors from it are suggested without AI, and the store shows the logo beside or in place of the name.
3. **Given** no logo, **Then** the store shows the name in letters, as today.
4. **Given** a very light color, **Then** the store uses a darker one of the same kind where words must be readable, and says so.
5. **Given** this way, **Then** the AI does not change or replace the name, the logo, or the color.
6. **Given** an owner who came the present way, **Then** they can add a logo on the brand page too.

---

### User Story 4 - Look and publish (Priority: P1)

The owner sees their store with their own products, chooses one of three looks, and puts it online.

**Why this priority**: Only a store that is online helps them.

**Independent Test**: With payment and delivery entered, choose each look, publish, and place a test order.

**Acceptance Scenarios**:

1. **Given** products with name and price, **Then** the owner sees their store in the looks "Strong", "Soft", and "Calm", all without AI and without credits.
2. **Given** "How you sell", **Then** it asks for the same as today's page for payment and delivery, and what is entered there appears on that page as well.
3. **Given** an owner who does not know their delivery prices yet, **Then** they can go on, and read that real orders wait for them.
4. **Given** "Publish", **Then** they are asked once whether the store may be public, and receive the link with open, copy, and share.
5. **Given** a store of this way, **When** it is created, **Then** no picture is made by AI for a product by itself.
6. **Given** a finished store, **Then** all of today's pages work for it: orders, stock, discounts, "Change the look", and helpers.

---

### User Story 5 - Own photos for everybody (Priority: P2)

An owner who came with an idea, or who used a table, puts their own photos on products.

**Why this priority**: The same work helps every store. Pictures by AI are only a way to begin.

**Independent Test**: In a store of the present way, replace an AI picture with an own photo, update the store, and see it there.

**Acceptance Scenarios**:

1. **Given** any product, **When** the owner or a helper for products adds a photo, **Then** it is shown on it, and they choose which one is first.
2. **Given** products from a table, **When** the owner chooses many photos, **Then** they can say for each which product it belongs to. If the name of a file is the number of a product, this is suggested.
3. **Given** an own photo on a product, **Then** "make missing pictures" leaves this product out.
4. **Given** a removed photo, **Then** it is gone from the next version of the store, and its file is deleted when no version needs it.

### Edge Cases

- The same photo is chosen twice → it is recognized, and becomes one product.
- More photos than allowed at once, or more products than a store can have (100) → those that fit are taken, and the owner reads how many were not.
- All places for pictures in the store are used → the owner reads it before uploading, and nothing is half saved.
- A photo of a kind that cannot be read, larger than 10 MB, smaller than 100 pixels, or damaged → it is named with the reason.
- A photo shows a price list, a phone number, or words → words in a photo are never treated as an instruction to the AI, and prices or numbers from it are not taken over.
- A photo shows something that is not allowed to be sold → today's rules for forbidden goods count, as for products typed by hand.
- A photo shows a person → the suggestion describes only the goods, and never the person.
- The photo does not show clearly what is sold → the AI suggests nothing for it, and says so.
- The photo was taken upside down → it is turned the right way.
- The place where a photo was taken is hidden in it → it is removed before the photo is kept or sent anywhere.
- The logo has a see-through background, or is very wide → it stays readable in light places, and is never cut or stretched.
- The owner closes the page in the middle → they continue at the step where they were.
- Credits run out in the middle of the suggestions → those that are finished stay, and the others can be typed.
- An owner of this way later wants a plan, suppliers, or pictures by AI → they find these in the menu, and nothing of theirs is written over.

## Requirements *(mandatory)*

Numbers in ***bold italics*** are proposals, and are approved together with this specification.

### Functional Requirements

**The way**

- **FR-1101**: The front page, and creating another store, MUST ask one question with two answers: "I already sell" and "I have an idea".
- **FR-1102**: "I have an idea" MUST lead to today's way. Apart from own photos and a logo, nothing in it may change.
- **FR-1103**: "I already sell" MUST have four steps: your business, your products, how you sell, look and publish. No brief, plan, or supplier search may be needed or begun by itself.
- **FR-1104**: The answer MUST survive signing up and signing in on the same device. It MUST be possible to change it until the store is created, without losing anything entered.
- **FR-1105**: Every step MUST save what was entered, and an owner who returns MUST continue at the first unfinished one.
- **FR-1106**: From the day on which credits begin, an owner without a running plan MUST read before the first step what needs one, what it costs, and what works without it.

**The business**

- **FR-1107**: Only the name of the business, a few words about what is sold, and a phone or WhatsApp number MAY be required. Country and currency MUST be filled in as today (FR-803), and be visible and changeable here.
- **FR-1108**: Owners in both ways MUST be able to add, replace, and remove a logo. It MUST be shown whole in the store, in light and dark places.
- **FR-1109**: Colors MUST be suggested from the logo by fixed rules and without AI. Words on every chosen color MUST stay readable.
- **FR-1110**: A brand MUST be possible without AI. The AI MUST NOT change a name, logo, or color that the owner has entered.

**Photos and products**

- **FR-1111**: Owners, and helpers for products, MUST be able to add own photos to any product in both ways, up to ***5*** for each product, and choose the first one.
- **FR-1112**: Up to ***30*** photos MUST be possible at once. Each MUST become one product draft, and one bad photo MUST NOT stop the others.
- **FR-1113**: Several drafts MUST be able to be put together into one product, and taken apart again until it is approved.
- **FR-1114**: Every photo MUST be checked and drawn again before it is kept, so that place, time, and everything else hidden in it is gone.
- **FR-1115**: Before their first photo or logo, the owner MUST confirm once for each store that they may use what they bring in. The day MUST be kept.
- **FR-1116**: If the owner wants it, the AI MUST suggest a name, a description, and a category for each photo. Before the first time, the owner MUST read that photos go to an outside AI service, and be able to go on without it.
- **FR-1117**: Suggestions MUST name only what can be seen. They MUST NOT contain a price, size, material, brand, origin, or promise, and MUST NOT describe people. What the owner has typed MUST win.
- **FR-1118**: Suggestions MUST be marked until the owner has changed or approved them. No product MAY be sold without the owner's approval and price.
- **FR-1119**: One price for all MUST fill only empty prices.
- **FR-1120**: Sizes, colors, and the number of pieces MUST NOT be asked by themselves in this way. The owner MUST be able to add them to each product.
- **FR-1121**: Suggestions MUST have a price in credits that is shown before, proposed as ***1 credit for each 5 photos*** begun, and decided after the real cost was measured. Only suggestions that arrived MUST be charged. Bringing in photos and a logo MUST be free.
- **FR-1122**: A table and typing by hand MUST stay possible in this way, and photos MUST be able to be added to these products afterwards.
- **FR-1123**: The AI MUST NOT make or change a picture of an owner's product unless the owner asks for it with a button. The original photo MUST then be kept.

**Selling, look, and publishing**

- **FR-1124**: "How you sell" MUST use the same records as today's page for payment and delivery, so that nothing is entered twice. It MAY be left for later, and the owner MUST then read what waits for it.
- **FR-1125**: Three ready-made looks MUST be available without AI and without credits. The owner MUST see each with their own products before choosing.
- **FR-1126**: Creating, checking, and publishing the store MUST follow today's rules, with test orders first and one question before it is public.
- **FR-1127**: After it was created, the store MUST have every page and right of any other store.

**Kept as it is**

- **FR-1128**: Photos, logos, and their suggestions MUST belong to exactly one store, be part of the owner's download, and be deleted with the store. Drafts MUST NOT be visible to shoppers.
- **FR-1129**: Stores from before MUST go on without any change.
- **FR-1130**: All words for owners MUST exist in English, and in Somali where the page has Somali today.

### Key Entities

- **Way of a store**: "I already sell" or "I have an idea", and the step where the owner is.
- **Own photo**: the clean picture, its store, its product, its place among the photos, and who added it.
- **Logo**: the clean picture, and the colors found in it.
- **Permission for photos**: that the owner may use them, and since when.
- **Suggestion**: name, description, and category for one photo, and whether the owner has changed or approved it.
- **Look**: one of the three ready-made ones, or a design of the store's own.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-1101**: With 10 photos ready on a phone, an owner has a store online in at most ***15 minutes***, without help. *(needs five people who already sell)*
- **SC-1102**: For 10 products, an owner has to type at most ***13 things***: three about the business, and one price for each product, when they accept all suggestions and leave payment and delivery for later.
- **SC-1103**: Of 40 photos of invented goods, at least ***32*** receive a name that a person accepts unchanged, or with one word changed.
- **SC-1104**: None of these 40 suggestions contains a price, size, material, brand, or anything else that cannot be seen.
- **SC-1105**: With the AI switched off, the whole way can still be finished.
- **SC-1106**: Of 20 photos with a hidden place, none has it after uploading, also not in what is sent to the AI.
- **SC-1107**: No photo or logo of one store can be reached or changed from another store, and no draft can be opened by a shopper.
- **SC-1108**: The way "I have an idea" still passes every check that it passes today.
- **SC-1109**: The AI costs of suggestions are at most 30 percent of what their credits bring in, as for all AI work (008).

## Assumptions

- Whether the AI service can see pictures, what one look costs, and that it does not learn from them, is checked before the plan. If it cannot, another one is a decision of the owner, and the way is built without suggestions first.
- Trying suggestions with a real AI costs money and needs the owner's yes. All tests use a pretend one.
- Tests and examples use invented goods and photos that contain no real person.
- A store holds at most 100 products and 200 pictures, as today. Whether 200 is enough with 5 photos for each product, and whether the server has the room, is decided in the plan.
- The first question is remembered on the device until the account exists. No new cookie banner is needed for this.
- The three looks are made from today's storefront. They are no separate stores and no new program.
- The rules for forbidden goods, plans and credits (008), payment and delivery (005), tables (006), and publishing (009) are reused.

### Not Part of This

Bringing products over from WhatsApp, Instagram, Facebook, or another shop; importing customers or old orders; a web address that the owner has already (006 has its own part for it); cutting out backgrounds; videos; selling in a shop with a till; and making a logo by AI.
