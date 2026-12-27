# Research: The Customer Journey

## R1. Who answers the order pages

**Decision**: the program that shows stores, below `/-/`, without JavaScript. In a real store it also answers `/checkout`, and leads to `/-/order`.

**Why**: the store's own code cannot see or change them. Contact and report pages work like this already.

**Tried on 2026-12-27**: a program in front of a real Next.js website answered one address itself, once by leading on (303) and once directly. In Chrome, 3 of 3
clicks on a normal link reached our own page in both ways, without an error, and "back" returned to the website. Next.js first asks for the address in the
background, does not understand the answer, and then opens it normally.

**Not chosen**: pages in the storefront (a design by AI could read along), and a page at the workspace's address (shoppers would leave the store).

## R2. Full sum without JavaScript

**Decision**: two pages. The first asks for the details and the area. The second shows the full sum, and has the button "Order".

**Why**: the delivery price depends on the area. A shopper has to see the sum before ordering (FR-408), also on an old phone. The second page
carries a check value of cart, prices, area, and payment details. If anything changed, it is shown again.

## R3. The private link

**Decision**: `/-/order/<order's ID and a seal>`. The seal is made with a secret of the server, in the same way as for previews, but with a purpose of its own.

**Why**: nothing secret is stored, it cannot be guessed, and messages can contain the link later. A wrong seal gets the same answer as a missing order.

**Consequence**: a new server secret ends all links. The guide for the server has to say it. The record of visits hides everything after `/-/order/`.

## R4. State and step

**Decision**: keep `state` (new, done, canceled) for every order, and add `step` for real ones. Code sets both together: delivered is done, canceled is canceled,
and everything else is new.

**Why**: lists, tabs, search, stock, and old orders go on working.

## R5. When personal details are deleted

**Decision**: 30 days after an order ended (FR-427). An order that nobody ever ends loses them ***180 days*** after it was placed.

**Why**: without a last day, a forgotten order would keep an address forever. That would be against principle VII.

## R6. When pieces are taken from the stock

**Decision**: at ordering, as today. The time limit gives them back. No second kind of "reserved" pieces.

**Why**: it already works without selling a piece twice, and an owner sees one number.

## R7. How a store loses its test notice

**Decision**: with the operator's yes, the next version gets another notice: "You pay the owner of this store directly." The owner publishes it. Only then are
orders real.

**Why**: the notice is a part of each version, and is checked when it is built. A store that says "test" must never take money.

## R8. Changing payment details

**Decision**: the password again, a message to the owner, and a record. An order keeps the details of its day. If they changed since then and it is not paid, its
page tells the shopper to ask the owner first.

**Why**: somebody who gets into an account would first change the number that receives the money.

## R9. Checking phone and payment numbers

**Decision**: phone numbers with + and country, as on the contact page. A payment number is 4 to 40 letters, digits, spaces, and dashes. No service is assumed.

**Why**: each service writes them in its own way, and assumption 5 of the specification leaves the service to the owner.

## R11. Search

**Decision**: the storefront searches in the products that it loads for every page anyway, at most 100. The address is `/search/<words>`, and `/search?q=` leads there.

**Why**: no new route and no index. With the words in the path, the present form for filters works without any change, also in a store whose design was changed: it sends its answers to the
address that it is given.

**Order of results**: name first, then category, details, and description. A word matches from its beginning. Capital letters and accents do not count.

## R12. Previews of links

**Decision**: pages name title, text, and picture in the usual way for messengers. A store does not know its own address, and pictures need a complete one. So the program that shows stores says it with each
request, as one more allowed header.

**To confirm first** (T504): that WhatsApp shows the picture. It wants a small file, and today's pictures are WebP with up to 1 MB.

## R13. Several pictures

**Decision**: the present picture stays the first one. Up to four more are kept as a list on the product.

**Why**: cards, cart, and old stores need only the first one, so nothing changes for them.

## R14. One language for each store

**Decision**: all fixed words are in one protected file. A setting chooses English or Somali. Without it, English.

**Consequence**: a part that AI has rewritten has its own words in it, and stays as it is until the owner asks for a change. The owner is told which parts these are.

## R15. "My orders" without an account

**Decision**: a cookie of the store's own address with at most 20 private links, for 180 days. No script can read it, and the store's own code never gets it, as with every cookie today. "Forget my orders here" removes it.

**Why**: no password, and nothing new is stored on the server. It is needed for what the shopper asks for, and not for following anybody. The privacy page names it.

## R16. Help and returns

**Decision**: at most one open request for each order, as a part of the order. The order stays "delivered", and the request has a state of its own.

**Why**: sales, stock, and the steps of the order keep their meaning. Up to five are possible, one after another.

## R17. Designs that AI has changed

**Decision**: nothing important depends on a part that AI may change. Search, information, "My orders", order, and help have protected addresses. The search field is on the protected page of all
products, and the others are linked from the line on every page.

**Tested on 2026-12-27**: a store with seven parts from before Release 1, in Somali, opens every page in the real sandbox.

## R10. Real orders and the law

**Open, for a lawyer**: Store Builder's part in a sale, the text about returns, and whether showing payment details needs a permission in Somalia. Until terms are in
force, the server refuses the operator's yes.
