# Research: Store Admin

**Date**: 2026-12-26

## Decisions

| Topic | Decision | Why | Rejected |
|-------|----------|-----|----------|
| Where the admin lives | In the workspace, inside each store | The owner has an account there, and the frame, the colors, and the safety checks exist | A separate program with its own sign-in, or an `/admin` in each public store, which would put owner functions at a public address |
| Whose look | Today's blue and green, arranged like the kit | One product, one look. The colors are tested for readability in light and dark. | The kit's green and its fonts, which would be a second look |
| States of an order | New, done, canceled | True for a test order, and easy to understand | Paid, shipped, delivered |
| Undoing | Done can go back. Canceled cannot. | Undoing a cancellation would need the pieces again, which may be sold | Every change in every direction |
| Stock | A collection of its own | See plan, section 2 | A field in the product or its versions |
| Keeping stock right | A condition inside the existing transaction | It works the same way as carts today, without locks | Checking first and subtracting later, which sells the last piece twice |
| Reserving pieces in the cart | No | A forgotten cart would block a product for 7 days | Reserving for some minutes |
| Numbers of the overview | Calculated for each request | Always right, and fast enough with an index. Nothing can become outdated. | Saved daily sums |
| Time zone | The browser's own, sent with the request | No setting is needed | UTC, which puts evening orders in the wrong day |
| Customers | Calculated, not saved | The deletion after 30 days then needs no second place | A customer collection |
| Naming a customer in an address | The number of one of their orders | Contains nothing personal | The email address, or a code made from it, which can be guessed |
| Chart | Own SVG, about 60 lines | One simple kind of chart | A chart package, at 50 KB or more |
| Pages of a list | Page numbers, 25 rows | Like the kit, and simple | Endless scrolling, which hides the end and is hard with a keyboard |

## What I checked in the code

- Orders are made in one transaction with their cart (`commerce/orders.py`), and more parts can be added to it.
- The database accepts only known fields in an order (`migrations/0011_orders.py`), so a migration is needed.
- `public_product` and `_line` are the two places that decide what shoppers see as available. The preview uses the first.
- Published stores fetch products at each visit without keeping them, and have words for "not available".
- Names and email addresses are deleted by the worker after 30 days, in one place.

## The design kit

Read with the Figma plugin on 2026-12-26, without changing it: a shop page and eight admin screens for "Dealport", in green `#4ea674` with
the fonts Lato, Nunito, and Public Sans. Small gray text is `#8b909a` on white, about 3.2 to 1, which is below the 4.5 that is needed.

**Not known**: its maker and license. The file does not name them, and a search did not find its page.

## Not checked yet

- How an old published store words it when only a part of the wanted pieces is left. It probably says "not available any more". The
  first task of Story 3 looks at it.
- The speed with 5,000 orders.
