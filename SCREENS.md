# Store Builder: Screen Prompts

Prompts for seeing every screen in a design tool, such as Lovable, before it is built.

**How to use**: open a new project in the design tool. Paste Prompt 1, wait for the result, then paste Prompts 2 to 6 in
order in the same chat. The result is a picture of the product, not the product. It has no real accounts, AI, or data.
[spec.md](specs/001-store-builder-mvp/spec.md) stays the source of truth.

The look is based on "Thinkery, AI Research Workspace UI Kit" by Mansi Oza, CC BY 4.0. [HOW-IT-FITS.md](HOW-IT-FITS.md) has
all values, and [design-preview.html](design-preview.html) shows every screen.

## All Screens

| # | Screen | Who sees it | Status | Prompt |
|---|--------|-------------|--------|--------|
| 1 | Home | Everyone | **Built** | 1 |
| 2 | Create an account | Everyone | **Built** | 1 |
| 3 | Sign in | Everyone | **Built** | 1 |
| 4 | Your stores | Owner | **Built** | 1 |
| 5 | Business brief | Owner | **Built** | 2 |
| 6 | Business plan | Owner | **Built** | 2 |
| 7 | Brand review | Owner | **Built** | 3 |
| 8 | Product review | Owner | **Built** | 3 |
| 9 | Product editor | Owner | **Built** | 3 |
| 10 | Product search | Owner | **Built** | 3 |
| 11 | Store images | Owner | **Built** | 3 |
| 12 | Create and preview the store | Owner | **Built** | 4 |
| 13 | Publish | Owner | **Built** | 4 |
| 14 | Ask for a change | Owner | **Built** | 4 |
| 15 | Review a change | Owner | **Built** | 4 |
| 16 | Orders and one order, in the store's admin | Owner | **Built** again, as in [admin-preview.html](admin-preview.html) | 4 |
| 16b | Dashboard of a store | Owner | **Built**, as in [admin-preview.html](admin-preview.html) | None |
| 16c | Stock of a store | Owner | **Built**, as in [admin-preview.html](admin-preview.html) | None |
| 16d | Customers of a store, and one customer | Owner | **Built**, as in [admin-preview.html](admin-preview.html) | None |
| 16f | One real order: check the money, deliver, and money to return | Owner | **Built** | None |
| 16e | Payment and delivery, and asking for real orders | Owner | **Built**, as in [preview.html](specs/005-customer-journey/preview.html) | None |
| 17 | Store home | Shopper | **Built** | 5 |
| 18 | All products | Shopper | **Built** | 5 |
| 19 | Collection | Shopper | **Built** | 5 |
| 19b | Search and its results | Shopper | **Built**, as in [preview.html](specs/005-customer-journey/preview.html) | None |
| 20 | Product, with up to 5 pictures and others that fit | Shopper | **Built** again | 5 |
| 20b | Delivery, paying, and returns, only in a store with real orders | Shopper | **Built** | None |
| 21 | Cart | Shopper | **Built** | 5 |
| 22 | Test order form | Shopper | **Built** | 5 |
| 22c | Help with an order, "How was it?", and "My orders" | Shopper | **Built** | None |
| 22b | Real order: details, full price, paying the owner, and the order's private page with canceling and reporting | Shopper | **Built**, as in [preview.html](specs/005-customer-journey/preview.html) | None |
| 23 | Order confirmation | Shopper | **Built** | 5 |
| 24 | Error and "not found" | Everyone | **Built** | 6 |
| 25 | Forgotten password, and what a link from a message opens | Everyone | **Built** | None |
| 26 | Your account: address, password, use, download, deletion | Owner | **Built** | None |
| 27 | Privacy, terms, and contact of Store Builder | Everyone | **Built**, texts wait for the operator's decisions | None |
| 28 | Contact, take offline, and delete a store, on the page "Publish" | Owner | **Built** | None |
| 29 | A store's contact, privacy, and report pages, and "This store is closed" | Shopper | **Built** | None |
| 30 | Overview: numbers, accounts, one account, one store, reports, requests for real orders, settings, record | Operator | **Built** | None |
| 31 | Open sign-up: "Look into your mailbox" and "Finish your sign-up" | Everyone | **Built**, switched off | None |

Screens 25 to 31 came with [real store owners](specs/004-real-users/spec.md), and were built without a design tool.

Added later, and not in the prompts below: the public page with the rules (`/rules`), "Our rules" on the pages Brief, Products, and
Publish, the code when signing in, the second step and the devices on the account page, "Discounts", "Receipts", "Reviews", "Helpers", products from a table, visitors on the Dashboard, and an own web address under "Publish" for owners, the invitation for a helper, the receipt of an order, "Your plan" for owners with the note about room for their store (also under "Publish"), and "To decide", "Rules", "Reviews", "Plans", and "Servers" for the operator.

## Prompt 1: Style, Home, Accounts, and Your Stores

```text
Build a clickable prototype of a web app called "Store Builder". It turns a short business idea into a small online
store. A person describes an idea, AI suggests a plan, a brand, and products, the person approves each one, and then
previews and publishes the store. Use invented data only: no backend, no real sign-in, and no real AI. I will add more
screens in later messages, so keep one shared style.

STYLE
- Calm, simple, and friendly, with a lot of empty space. Light and dark mode, with a switch between them.
- Light: page #fbfcfd, cards white, headings #10151c, text #4e5865, thin borders #e3e7ec, errors #b4232b.
- Dark: page #0b0e13, cards #111721, headings #e9edf3, text #a6aebb, thin borders #232b37, errors #f19399.
- Fonts: Geist for headings with weight 600, and Inter for text.
- Main buttons have a gradient from blue #1f66c7 to green #0f7a70 with white text. Secondary buttons look like cards.
- Cards have corners of 12 pixels, buttons and fields 10, and a very soft shadow.
- The home page, one half of the account pages, and the top of "Your stores" have a deep blue and green gradient.
- Pages of a store have a menu on the left with nine steps and their state. On a phone it is behind a "Menu" button.
- Logo: a small white shop awning on a blue and green square, beside the words "Store Builder".

RULES FOR EVERY SCREEN
- Works from 360 to 1440 pixels wide with no sideways scrolling. Buttons are at least 44 pixels tall.
- Every field has a visible label. Hints sit under the label, and errors sit beside the field.
- Every error says what failed, whether the work is safe, and what to do next.
- Use plain, short words. Do not use technical terms.
- One main button on each screen.
- Clear keyboard focus, readable contrast, and never color alone to show a status.

SCREEN 1: HOME
Top bar with the logo, "Sign in", and "Get started". Large heading "Your idea, open for business". Text "Describe the
store you want. Store Builder helps you make it real." A large white rounded box to type an idea, with the button "Start
building". Below, a section "From a sentence to a store" with three steps: Describe it, Shape it, Publish it.

SCREEN 2: CREATE AN ACCOUNT
A small centered form with email and password, a password hint, one button, and a link to sign in.

SCREEN 3: SIGN IN
The same layout, with a link to create an account. Also show the error for a wrong email or password.

SCREEN 4: YOUR STORES
Heading "What will you sell?" above the same idea box, now with a "Store name" field and the button "Create store". Below,
"Your stores" as a grid of cards. Each card has a cover with the store's first letter, its name, and its status. Use
three example stores: "Tide & Thread" (Live), "Honey & Wick" (Products ready to review), and "Little Sprout" (Brief not
finished). Also show the empty state: "Your stores will appear here. Create your first one above."
```

## Prompt 2: Brief and Business Plan

```text
Add these screens in the same style. The example store is "Tide & Thread", which sells modern clothing to young people.

Every screen inside a store now shares a layout: the store's name at the top, and a row of steps: Brief, Plan, Brand,
Products, Preview, Publish. Show which steps are done, current, or locked. On phones, show it as "Step 2 of 6" with a menu.

SCREEN 5: BUSINESS BRIEF
One page with two cards.
"Your idea" (required): What is your business? What kind of products? Who are your customers?
"Optional details": Business name (hint: leave this empty to get a suggestion), Style you like, Currency for prices.
Show characters left, a "Saved" message, and the button "Submit brief". Also show two missing answers after submitting.
After submitting, show "Your brief is submitted" with a link to the business plan.

SCREEN 6: BUSINESS PLAN, with these five states
a) Before: a short explanation and the button "Create my business plan".
b) Working: a list of steps with the current one marked, the text "You can leave this page. The work continues.", and a
   "Cancel this work" button.
c) Questions: "A few questions first", with two questions, for example "Who is it for: men, women, or both?" and "What is
   the most you want to buy of one item?". An answer can be left empty.
d) Review: an editable plan. "Your business" with a summary, customers, and the largest first order. "Products to find" with
   groups such as Tops (4, $8 to $40), Shoes (2, $20 to $45), and Bags (3, $5 to $30). Then "What was assumed" and "What
   your store cannot do yet". Buttons "Save changes" and "Confirm this plan". Below, a box "Or ask for a different plan".
e) Failed: which step failed, "Your brief is safe", and a "Try again" button.
```

## Prompt 3: Brand, Products, Search, and Images

```text
Add these screens in the same style.

SCREEN 7: BRAND REVIEW
Left: a large sample of the brand in use, with the name "Tide & Thread", the tagline "Everyday style, made easy", colors
ink #1B1F3B, white, blue #0B5FA5, and a yellow accent, and an example button and product card.
Right: editable store name, tagline, short description, tone of voice, color palette, and font. Beside each color pair,
show "Easy to read" or "Hard to read".
Buttons: "Approve brand", "Save changes", and "Suggest a new brand". Once approved, show a clear "Approved" mark. Show the
notice "You changed the brand. Approve it again." No logo is created, so show the name as text.

SCREEN 8: PRODUCT REVIEW
A grid of 9 clothing products. Each card has a photo, name, category, price, and a label: "Marketplace find" or "Sample".
A card can also show "Needs an answer", for example "Which sizes are available?".
At the top: "9 products. Your store needs 6 to 12." Filters for category and for products that need attention.
Buttons: "Approve products", "Add a product", and "Find more products". Each card has a menu: Edit, Replace, Remove.
"Approve products" stays unavailable, with the reason, until every question is answered.
Notice: "Prices are suggestions. They leave out shipping, customs, and returns."

SCREEN 9: PRODUCT EDITOR
Fields for name, description, price, category, photos, details such as material and fit, and "Available to order". Options
such as Size and Color, with a table of versions and their prices. On phones, the table becomes stacked cards.
A separate box "Only you can see this": supplier name, supplier price, smallest order, marketplace, and a link to the
listing. For a supplier's photo: a checkbox "I confirm that I may use this photo". Without it, the photo is not published.

SCREEN 10: PRODUCT SEARCH
Two tabs: "Use words" and "Use a photo".
Words: a search box, plus filters for price and smallest order. Only Alibaba is searched.
Photo: an upload area, with this notice above the button: "Your photo is shared with an outside search service. We delete
our copy after 24 hours."
Results: cards with a photo, title, price, currency, smallest order, supplier, and marketplace, with a button "Add to my
products". Also show: searching, nothing found with suggestions, search unavailable, and an unsuitable photo.

SCREEN 11: STORE IMAGES
Four groups: Brand, Products, Main picture, and Banners. Each picture is labeled "In use", "Draft", or "Placeholder".
Opening one shows the current picture beside the new draft, a box "Describe the change", and buttons "Create a new
picture", "Keep this one", and "Discard". Also show: creating, and "Pictures are not available right now. Your store can
still go ahead with placeholders."
```

## Prompt 4: Preview, Publish, Changes, and Orders

```text
Add these screens in the same style.

SCREEN 12: CREATE AND PREVIEW THE STORE, with these states
a) Locked: "Approve your brand and products first", with a link to whichever is missing.
b) Ready: a short summary and the button "Create my store".
c) Working: steps such as "Organizing your store", "Designing it", and "Checking it", with "Cancel this work".
d) Preview: the store in a large frame, with a switch for phone, tablet, and computer. Label: "Private preview. Only you can
   see this." Buttons "Publish" and "Ask for a change".
e) A notice: "Your own design could not be finished, so your store uses the standard design. Everything works."

SCREEN 13: PUBLISH
Shows the version to publish and the checks it passed. The button "Publish this version" opens a confirmation that says
the store will be public. States: publishing with steps, live with the address and "Open my store", failed with "Your
earlier version is still online", and "Unknown, checking". Below, a history of earlier versions.

SCREEN 14: ASK FOR A CHANGE
The preview on one side, and a chat-style box on the other: "What would you like to change?" Example requests as small
buttons: "Make the header dark green", "Show featured products first". Earlier requests below, each marked Accepted,
Discarded, or Refused. Show three answers: a question back ("Better in what way: larger pictures, or simpler colors?"), a
refusal with a reason, and "Prices are changed in the product editor" with a link.

SCREEN 15: REVIEW A CHANGE
A plain summary of what changed, then "Before" and "After" previews. A list of checks, each marked passed or failed. A
closed section, "Show the technical details", with the changed files. Buttons "Accept this change" and "Discard". When a
check failed, "Accept" is unavailable and the reason is shown.

SCREEN 16: TEST ORDERS
A read-only list: order number, date, items, and total. Every order is labeled "Test order". Opening one shows its
items. Notice: "These are test orders. No payment was taken." Also show the empty state. On phones, use cards.
```

## Prompt 5: The Store That Shoppers See

```text
Now add the finished online store. This is a separate website with its own look, so do NOT use Store Builder's logo,
glow, or style. The store is "Tide & Thread": "Everyday style, made easy". Colors: ink #1B1F3B, white, and blue #0B5FA5,
with a small yellow accent. Modern, young, and friendly, with large product photos.

Every page has a header with the store name, menu, and cart count, and a footer with short information. Every page also
shows a small notice: "This is a test store. Orders are not real."
Never show supplier names, supplier prices, or marketplaces. Do not invent reviews, discounts, or stock numbers.

SCREEN 17: STORE HOME
Main picture with a heading and a "Shop now" button, featured products, collections (Tops, Shoes, Bags), a banner, and
a short "About" section.

SCREEN 18: ALL PRODUCTS
A product grid with filters for category, size, and price, plus sorting. Two columns on phones. Show "No products match".

SCREEN 19: COLLECTION
The same grid for one collection, with its name and a short introduction. Also show an empty collection.

SCREEN 20: PRODUCT
Photos, name, price, description, details, and choices for size and color. A quantity and the button "Add to cart". Also
show an unavailable product, a message when no size was chosen, and a product with a placeholder picture.

SCREEN 21: CART
Items with photo, choices, quantity, price, and "Remove", then the total and "Continue to test order". Also show the empty
cart, and notices for a changed price and for an item that is no longer available.

SCREEN 22: TEST ORDER FORM
Heading "Place a test order". Name and email only, and a summary of the order. A clear notice: "This is a test. You will
not pay, and nothing will be delivered." Do NOT add any card, bank, or payment fields.

SCREEN 23: ORDER CONFIRMATION
"Your test order was received", the order number, items, and total, the test notice again, and "Keep browsing".
```

## Prompt 6: Error Pages and Final Check

```text
Add SCREEN 24: "We could not find that page" and "Something went wrong. Your saved work is safe.", each with one button.
Make one pair for Store Builder and one in the style of the store.

Then add a page called "All screens" that links to every screen and every state, grouped as: Start, Create, Review,
Preview and publish, and The store. Finally, check every screen at 360, 768, and 1440 pixels. Fix sideways scrolling,
cut-off text, hidden buttons, missing labels, and poor contrast.
```

## Using the Result

Decide what you like and dislike for each screen number, for example "Screen 8: larger photos". Those notes can then be
applied when each screen is built. Code from the design tool is not copied into this project, because it has not passed the
project's security, privacy, and accessibility checks.
