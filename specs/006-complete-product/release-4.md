# Plan of Release 4: Trust

**Date**: 2026-12-28 | **State**: approved on 2026-12-28 | **Wishes**: Stories 10 to 12, FR-525 to FR-529, in [spec.md](spec.md) | **Tasks**: Phases 16 to 19 in [tasks.md](tasks.md)

## Summary

A shopper can show a photo of something broken, does not have to type the address again, and reads what others thought. No new package, no new service, and no AI.

**Order**: photos of damage, remembered details, reviews. Reviews come last, because they are the biggest part and only help once a store has customers.

**Built before Releases 2 and 3 were fully tested**, because the owner wanted to go on. So all three have to be tested together before anything goes to a server.

## Decisions

### Photos when something is damaged

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| V1 | The form works without any script, as all pages for ordering do. Up to 3 photos of up to 10 megabytes, together with the text. | Old phones, and no program on a page with private details | Sending each photo by itself |
| V2 | Every photo is opened and drawn again, at most 1,600 pixels wide. So its place, the time, and everything else that is hidden in it are gone. | FR-525. The same way as for all other pictures today. | Removing known details one by one |
| V3 | A wrong file changes nothing, and the typed text is still there. The photos have to be chosen again, because no browser lets a page fill in files. | Scenario 4 | Keeping half of a request |
| V4 | Photos belong to the details of the shopper. They are deleted with the name and address: 30 days after the end, or when the owner forgets the shopper. | FR-525, and one rule for everything | A time of their own |
| V5 | Only the owner, and helpers for orders, see them. The page of the order only says how many were sent. | Whoever has the private link of an order would see them otherwise | Showing them on the page |
| V6 | One photo at a time is worked on, for all stores together | The server has little memory | As many as come |

### Remembered details

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| V7 | The details are in a cookie of this store, on this device, for 180 days. Nothing is saved on the server. | FR-526 | An account |
| V8 | No program can read the cookie, and the store's own pages never get it | A design by AI must never see an address | The usual storage of a browser |
| V9 | The box is never ticked beforehand. "Forget my details" is on the form itself and under "My orders". | Scenarios 1 and 3 | Only in one place |
| V10 | How somebody pays is remembered as a choice only. The payment number is not. | It is a new one for each payment | Everything |

### Reviews

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| V11 | Only whoever has the private page of a **delivered real order** can write one: once for each product of the order | FR-527. Nobody else can prove that they bought it. | Open to everybody |
| V12 | The same phone number counts once for each product. This is compared with the orders whose details are still there, and nothing new is kept for it. | One person cannot order ten times for ten good reviews | Keeping phone numbers longer |
| V13 | "How was it?" stays private. Below it, each product has 1 to 5 stars, a text, and a box "Others may read this", which is not ticked. | Scenario 1 | Making old answers public |
| V14 | A text with a phone number, an email address, or a web address is not accepted, and the shopper reads why | Most insults and advertising need one, and a fixed rule is fair to all | A check by AI |
| V15 | Others see stars, text, month, "bought here", and the owner's answer. No name, no day, no order number. | Scenario 2 | First names |
| V16 | **All reviews are shown, the newest first.** The owner cannot remove, sort, or switch them off, and sees no button for it. A product shows its number of stars as soon as it has one. | FR-528 | A switch. It would be used after the first bad one. |
| V17 | The owner can answer each one once, change the answer, and report a review with one of three reasons: insult, names somebody, is no review | Scenarios 3 and 4 | "I do not agree" as a reason |
| V18 | A reported review stays until you have decided. Both sides read your reason. | Reporting must not be a way to hide something | Hiding it at once |
| V19 | The shopper can remove a review on the page of the order at any time, also years later | FR-529. The private link works as long as the order is there. | Only for 30 days |
| V20 | In new stores, reviews are on the page of the product, in a part that no design by AI can change. Stores from before get a page of their own, made by the server, and show the link after they are published again. | NFR-502 | Changing old stores from outside |

## What Is Saved

| Where | New | Rules |
|-------|-----|-------|
| `request_photos` (new, of a store) | order, request, picture, `delete_at` | At most 3 for each request, and 1 megabyte each |
| `product_reviews` (new, of a store) | product, order, stars, text, language, when, `state` (`shown`, `removed`), answer, report. One that is taken back is deleted. | One for each order and product. 1 to 5 stars. Text up to 1,000 letters. |
| Cookie `__Host-details` | name, phone, address, email, way of delivery, kind of payment | Only on the device, sealed, 180 days |

## Addresses

| Address | What it does | Answers |
|---------|--------------|---------|
| `POST /-/order/{link}` | As today, also with photos | 422 with the reason, 413 if it is too much |
| `GET /workspaces/{id}/orders/{number}/photos/{photo}` | A photo, for the owner and helpers for orders | 404 after it is deleted |
| `POST /-/order/{link}` with `review`, `take-back` | Writes or removes a review | 422 with the reason |
| `GET /-/reviews?product=…` | All reviews of a product, in English or Somali | |
| `GET /storefront/v1/stores/{id}/reviews/{product}` | The same, for the store's own pages | |
| `GET /workspaces/{id}/product-reviews`, `PUT …/{review}/answer`, `POST …/{review}/report` | For the owner and helpers for orders | 409 `reported_already` |
| `GET /operator/product-reviews`, `POST …/{review}` | Reported ones, and your decision with a reason | 409 `decided_already` |

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| I, II. Own backend, AI only in the frontend | Pass | Reviews and details are in protected parts. No AI writes, sorts, or judges a review. |
| IV. Stores are apart | Pass | Both collections belong to one store, and are tried with two owners and with helpers |
| V. Deterministic | Pass | Fixed rules, or a person |
| VII. People's data | Pass | V4, V7, V12, V15. Download, deletion, and the privacy pages cover the new data. |
| Change gate: pull requests | **Exception** | As until now |

## Risks

| Risk | What helps |
|------|------------|
| An owner orders in the own store to write good reviews | It costs a real order each time, and the same number counts once. More is not possible without knowing people. The page says "bought here", and not "checked". |
| Many big photos at once stop the program | V6, and at most 3 requests of one visitor in a minute |
| You have to decide about reports, which takes time | Three reasons only, and the text beside the button |

## Needs You

Nothing for building. Before the first public review, the lawyer should read the sentence about reviews in the terms.
