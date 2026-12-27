# Contract: The Store's Own Pages

These are in the shared storefront. Parts below `components`, `sections`, and `styles` can be changed by a store's design. `app` and `lib` cannot.

| Address | What is new |
|---------|-------------|
| every page | One language. Title, text, and picture for messengers. `noindex`, except in a real store whose owner allows it. |
| `/search` | A field and a button. `?q=` leads to the address below. Works without JavaScript. |
| `/search/{words}` | Results with the present filters and sorting. 1 to 80 letters. Without a result: collections and all products. |
| `/products` | The search field is here too, because every menu leads to this page |
| `/products/{slug}` | Up to 5 pictures, "Delivery and returns" (real store), "Ask about this product", and up to 4 other products |
| `/storefront/v1/stores/{id}/selling` | Public, only for a real store: lowest delivery price, number of areas, collecting, names of the ways to pay, days for returns. Never a number that receives money. |
| `/cart` | "Only 2 are left" with one press to take 2. The lowest delivery price (real store). |

**Pictures**: a list that can be moved by touch, with small ones to choose from. Enter or a press enlarges, Escape closes, and the focus goes back. Only the first one is loaded at once.

**Other products**: the first collection that has the product, then its category. In the store's order, without the product itself and without what is sold out.

**New for the cart** (`/shop-api/cart`): `left` for a line of which too few are there, and only then (FR-217 of the store admin), and `delivery_from_minor` and `collect` in a real store.

**Words**: `lib/words.ts` has every fixed word in both languages. A test fails if one is missing, or if a component has a word of its own.

**Stores that were changed by AI**: their own parts are used as they are. They get the same data, and may ignore what they do not know.
