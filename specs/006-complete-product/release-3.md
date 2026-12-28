# Plan of Release 3: Easier Work

**Date**: 2026-12-28 | **State**: approved on 2026-12-28 | **Wishes**: Stories 6 to 9, FR-516 to FR-524, in [spec.md](spec.md) | **Tasks**: Phases 10 to 14 in [tasks.md](tasks.md)

## Summary

Owners bring in products from a table, see how many people come, use a web address of their own, and let helpers work without sharing a password. No AI, and no program that was not there already (`dnspython` came with another one, and is now named).
A company for sending emails is **not needed for building**: an invitation is a link that the owner hands over, as yours are today.

**Order**: table, visitor numbers, helpers, web address. The first three need nothing from you. The web address comes last, because one thing must be tried on the real server first.

## Decisions

### Products from a table

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| W1 | Only CSV files, up to 1 megabyte and 500 rows. Every table program can save one. Commas, semicolons, and tabs are recognized, and so are the usual ways to write letters. | No new package, and no hidden formulas or programs | Excel files. They need a package, and can hold more than a table. |
| W2 | One row is one product, or one version of it. Rows with the same number (or the same name, if there is no number) belong together. | People write sizes below each other | One column for each size |
| W3 | Looking and saving are two steps. The first one saves nothing. The second one sends the same file again, with a mark that says exactly what was seen. | FR-517, and nothing half-finished lies around | Keeping the file on the server |
| W4 | New products are suggestions, as today. A product that is there already is recognized by its number, or by its exact name. The owner chooses "change them" or "leave them", and sees old and new beside each other. | FR-517, and no product is there twice | Guessing what looks alike |
| W5 | Everything else stays as if it was typed: at most 100 products, the rules about forbidden goods, remembered prices, and stock. | One way for all products | A second set of rules |

### Visitor numbers

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| W6 | The program that shows stores counts on the server. No cookie, no script, and nothing in the browser. | Works in stores from before, and follows nobody | A counting service from outside |
| W7 | A visitor is recognized **for one day and one store** by a fingerprint of address and browser, made with a random number that is only in memory and is thrown away at midnight. Only the sums are saved. | FR-519. Not even a stolen copy of the database says who came. | Saving the fingerprints |
| W8 | After a restart in the middle of a day, some visitors count twice. The page says that the numbers are not exact. | The price of W7 | Saving the random number |
| W9 | Programs that say who they are do not count, and neither do pages that a browser loads in advance | Scenario 3 | Guessing who is a program |
| W10 | Four sums for each day: visitors, visitors who opened a product, who filled a cart, who ordered. And how often each product was opened. Kept for 90 days. | They show where people stop (SC-505) | Single visits |

### Helpers

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| W11 | **Everything is closed for helpers, unless it is on a list.** Each address of the server says what it needs: `orders`, `products`, or `owner`. A new address without this word is only for the owner. | A forgotten one is then too strict, and never too open (SC-507) | A list of what is forbidden |
| W12 | A test goes through all addresses of the program with each kind of helper, and compares them with one table | The table is the promise, and nobody can forget to add a new address | Trying a few by hand |
| W13 | An invitation is a link, for one email address, for 7 days, once. The owner hands it over. With an email service it is also sent. | Works today | Waiting for an email service |
| W14 | A helper has an own account. Limits, such as AI jobs, are those of the owner. A helper's own stores stay apart. | Nobody shares a password | Accounts below an account |
| W15 | Orders, prices, stock, and discounts name who did it: "you", or the helper's email address. A removed helper stays named, and a deleted account becomes "a helper from before". | FR-524 | Only a number |
| W16 | The store's own page about privacy says that helpers of the owner may see names and addresses of shoppers | It is true from then on | Saying nothing |

### Own web address

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| W17 | The proof is a line that only the owner of the address can write (a TXT record), with a code of this store. **And** the address must lead to your server. | Leading there alone proves nothing, because anybody could then claim it for another store | Trusting whoever types it first |
| W18 | The old address always goes on working. Pages lead to the new one. **Private pages of orders, the cart, and ordering stay where they were opened.** | Links that shoppers saved must work, and a cart must not get lost in the middle | Leading everything away |
| W19 | Store Builder looks again every hour. If the address leads elsewhere for a day, the store goes back to its old address, and the owner reads why. | Scenario 4 | Closing the store |
| W20 | With and without `www.` both work, and one leads to the other | People type both | Only one |
| W21 | A certificate is only made for an address that is proven and leads here | The limit of the free certificates | For whoever asks |
| W23 | Right at the door, an own address is translated into the old one of the store | Cart, orders, receipts, and private pages work at both without a change | Teaching every page two addresses |
| W22 | You can switch the whole thing on and off with one setting, and it is **off** until the trial on your server is done | See "To find out first" | On from the beginning |

## To Find Out First

| Question | How | What if not |
|----------|-----|-------------|
| **Does your web server (Traefik, part of Dokploy) pass on addresses that it does not know, without disturbing the Dokploy page and the Store Builder page?** | First on this computer with the same version. Then once on your server, together with you, with a backup made before. | Then each new address needs a press on "Deploy" from you. It works, but not by itself. |
| Do stores load product pages in a way that the server can count? | A visit in a browser, compared with the numbers | A small signal from the page. Stores from before would then count less. |

## What Is Saved

| Where | New | Rules |
|-------|-----|-------|
| `products` | `item_number` | Up to 40 letters. Once for each store, if there is one. Never shown to shoppers. |
| `visit_days` (new, of a store) | day, four sums, and opened products | One for each day. Deletes itself after 90 days. |
| `helpers` (new, of a store) | account, `orders`, `products`, since when, `invited_by` | At most 5, with open invitations. Once for each account and store. |
| `links` | a new kind `helper`, with the store and what is allowed | As other links: only a fingerprint, 7 days, once |
| `stores` | `domain`: address, code for the proof, `state` (`waiting`, `works`, `lost`), when it was looked at, and what was wrong | One for each store. A proven address belongs to one store only. |
| `events` | who did it, also for prices, stock, and discounts | As today, only an ID |

## Addresses

| Address | What it does | Answers |
|---------|--------------|---------|
| `GET /workspaces/{id}/products/table` | The example table, or the owner's own products as a table | |
| `POST /workspaces/{id}/products/table/look` | Reads a file. Saves nothing. Gives products, mistakes with their row, and what is there already | 422 `not_a_table`, `too_many_rows` |
| `POST /workspaces/{id}/products/table` | Saves the right rows. Needs the mark from looking. | 409 `changed`, 409 `too_many_products` |
| `GET /workspaces/{id}/visitors?days=30` | Sums for each day, and the products that were opened most | |
| `GET`, `POST /workspaces/{id}/helpers`, `PUT`, `DELETE …/{helper}` | Only for the owner. Inviting needs the password. | 409 `too_many_helpers` |
| `PUT`, `DELETE /workspaces/{id}/domain`, `POST …/domain/look` | Only for the owner. Connecting needs the password. | 409 `domain_taken`, 409 `not_offered` |

## Who May Do What

| Part | Orders | Products and stock | Only the owner |
|------|--------|--------------------|----------------|
| Orders, requests for help, customers, receipts | ✅ | | ✅ |
| Products, stock, pictures of products, table. Not the big pictures of the store, and no search with AI. | | ✅ | ✅ |
| Dashboard with sales | ✅ | | ✅ |
| Visitor numbers | | | ✅ |
| Discounts, brief, brand, look, publishing, contact, language | | | ✅ |
| Payment and delivery, tax, helpers, web address, deleting, real orders | | | ✅ |

*Discounts are only for the owner, because they cost money. You can decide otherwise.*

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| I, II. Own backend, AI only in the frontend | Pass | No agent gets anything new |
| IV. Stores are apart | Pass, with care | Helpers open a store that is not theirs. This is one place in the code (`workspaces/access.py`), closed unless it is on the list, and tried for every address. |
| V. Deterministic | Pass | Nothing here is decided by an AI |
| VII. People's data | Pass | W7: no address and no fingerprint is saved. W16: the privacy page names helpers. Download and deletion cover the new data. |
| No payments | Pass | A helper can say "the money arrived". Nobody but the owner can change where it goes. |
| Change gate: pull requests | **Exception** | As until now |

## Risks

| Risk | What helps |
|------|------------|
| A helper reaches something that is not theirs | W11 and W12 |
| A change to the web server stops your whole website | W22, a trial on this computer first, a backup before, and the way back written down |
| Somebody claims the address of somebody else | W17, tried with two stores |
| A table from a strange program is read wrongly | The owner sees everything before it is saved |
