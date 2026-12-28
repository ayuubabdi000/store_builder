# Contract: The Shopper's Pages

At the store's own address, answered by Store Builder. They work without JavaScript, load nothing from outside, and have the policy of the other `/-/` pages.
English, and Somali once the texts are approved.

| Address | What it is |
|---------|------------|
| `GET /-/ask?product=` | Leads to the owner's WhatsApp with the product's name and address already written, or to `/-/contact` |
| `GET /-/info` | Delivery areas with prices and times, collecting, ways to pay (without numbers), returns, and contact. With `?product=` it has "Ask about this product". |
| `GET /checkout` | Real store: leads to `/-/order`. Test store: the store's own page, as today. |
| `GET /-/order` | Name, phone, area or collecting, address, email (free choice), payment method. An empty cart leads to `/cart`. |
| `POST /-/order` with `do=check` | Shows products, delivery, and the full sum, or the form again with each problem named |
| `POST /-/order` with `do=order` | Makes the order and leads (303) to its private page. If anything changed, the check page is shown again and says what. |
| `GET /-/order/{link}` | The private page |
| `POST /-/order/{link}` | `do=paid` with `reference`, `do=cancel`, `do=help` with `reason`, `items`, and `text`, or `do=answer` with `good` and `text`. Leads back (303). |
| `GET /-/orders` | The orders of this device in this store, with date, sum, and step |
| `POST /-/orders` | `do=again` with an order: fills the cart, leads to it, and names what is missing. `do=forget`: empties the list. |

**The private page shows**, from top to bottom: the step in big words, what to do next, payment details with the exact sum and the order number as the reason (only in
`to_pay` and `to_check`), the products, delivery, all steps with their times, the owner's contact, "Something is wrong" with the reasons that are possible now and the owner's answers, "How was it?" once it is delivered, "Order again", and
"Report this order".

**It never shows** the full name, address, or phone number: "A… Y…", the area, and the last 3 digits.

**Fixed sentences**, which no owner can change:

- "You pay the owner of this store directly, and not Store Builder."
- "Never send anybody your PIN, password, or a code."
- "Only the owner sees your details. They are deleted 30 days after your order has ended."

**Limits**, for each visitor and minute: 10 orders, 10 payment numbers, 5 requests for help, and 60 other changes. For a store: 30 orders. The visitor's address decides, as in
`core/limits.py`.

**Answers**: 404 for a wrong or old link, the same as for a page that does not exist. 409 as a page with words. 429 "Try again in a minute."

**The line on every page** is in the store's language, and also has "Delivery and returns" (real stores), and "My orders" (real stores).

**Hidden from the store's own code**, which runs at the same address: `Referrer-Policy: origin`, so that neither a next page nor the browser's list of pages names a private link.
`Cross-Origin-Opener-Policy: same-origin`, so that no window of the store can look inside. A request that is not for a whole page (`Sec-Fetch-Dest`) gets 404.

**Which orders a store takes** is decided by the version that shoppers see, together with the operator's yes. If the version says "you pay the owner" and there is no yes any more, the store
takes nothing: `/-/order` answers 409, and `/shop-api/orders` answers 409 `real_store`. Private pages of open orders go on working.

**A closed store**, for whatever reason, still shows a shopper the page of their order: without whom to pay, with "This store is closed at the moment", and with the owner's
email address and phone number. A payment number can still be written. Every other page is closed.

**`do=report`** with `reason`, `text`, and `email` saves a report that names the order. The operator sees its steps, without written words and without the shopper.

**`do=help`** has `item-0`, `item-1`, and so on, with how many pieces of each line of the order.

**`/-/orders`** reads the cookie `__Host-orders`: at most 20 private links, for 180 days. No script can read it, and a request that is not for a whole page gets 404.
`do=again` sets the number of each product in the cart to that of the order, so pressing twice changes nothing more.

**`do=cancel`** works only in `to_pay`. If it is too late, the page simply shows the present step.

**Times** are written as "3 hours ago", because the page does not know the shopper's time zone.

**Safety**: changes only from the store's own address. `Cache-Control: no-store` and `noindex` on all of them. A link in WhatsApp is made by the shopper's own press, and
Store Builder sends nothing there.
