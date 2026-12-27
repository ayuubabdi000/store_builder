# Research: Store Admin

**Date**: 2026-12-26

## Decisions

| Topic | Decision | Why | Rejected |
|-------|----------|-----|----------|
| Where the admin lives | In the workspace, inside each store | The owner has an account there, and the frame, the colors, and the safety checks exist | A separate program with its own sign-in, or an `/admin` in each public store, which would put owner functions at a public address |
| Whose look | Today's blue and green, and the website's own parts | One product, one look. The colors are tested for readability in light and dark. | The kit's green and its fonts, which would be a second look |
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
| Pages of a list | Page numbers, 25 rows | Simple | Endless scrolling, which hides the end and is hard with a keyboard |

## What I checked in the code

- Orders are made in one transaction with their cart (`commerce/orders.py`), and more parts can be added to it.
- The database accepts only known fields in an order (`migrations/0011_orders.py`), so a migration is needed.
- `public_product` and `_line` are the two places that decide what shoppers see as available. The preview uses the first.
- Published stores fetch products at each visit without keeping them, and have words for "not available".
- Names and email addresses are deleted by the worker after 30 days, in one place.

## The design kit

Its maker and license are not written in the file, and two searches did not find them. So on 2026-12-27 the owner decided to go on without it. The
first preview, which was arranged like the kit, was replaced.

## How a published store words it (T320, 2026-12-27)

A published store shows the server's own message when a product cannot be put into the cart, or an order is refused. So "Only 2 left." appears in
stores that were published before, without publishing them again. A line in the cart that has become too large says "This is not available any
more. Remove it to continue.", because the store itself knows only available or not. The shopper can then add fewer pieces.

## Not checked yet

- The speed with 5,000 orders.
