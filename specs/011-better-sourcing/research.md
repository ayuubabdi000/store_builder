# Research: Better Sourcing

Read on 2026-12-29 in the public descriptions of API.SH (`/openapi/alibaba.json`, `/openapi/1688.json`) and ExchangeRate-API, and in our own code. **No call was paid for.** What is only described, and not seen in a real answer, is checked in T874.

## R1. Which facts there are

| Fact | Alibaba search | Alibaba product | 1688 search | 1688 product |
|------|----------------|-----------------|-------------|--------------|
| Verified | `supplier.verified`, `.verified_pro` | `supplier.verified` | not known | not known |
| Years | `supplier.years` | `supplier.years` | `years_on_platform` | not known |
| Rating with its number | `reviews.score`, `.count` (of the product) | `supplier.rating`, `.rated_orders` | not known | `rating.score`, `.reviews` |
| How often it answers | `supplier.response_rate`, a text like "99.3%" | not known | not known | not known |
| On time | not known | `supplier.on_time_delivery`, a text | not known | not known |
| Ready to ship | `ready_to_ship` | not known | not known (`tags` only promise fast sending inside China) | not known |
| Delivery | `delivery_estimate`, a text | `lead_time` by quantity | not known | not known |
| Weight with packing | not known | `packaging.weight_kg` | not known | not known |
| Paid place | `sponsored` | | in some answers | |

- **Decision**: Keep these, and nothing else. Texts with a percentage become numbers, and everything unreadable becomes "not known". No extra call for `/supplier`: it would double the cost for facts that are nearly all there.
- **"Powerful merchant" of 1688 is not "verified"**, and is not shown as if it were.
- **Refused**: guessing a weight from the title or the category.

**Asked for real on 2026-12-30 (T874)**, 6 calls, 6 credits. The names of suppliers were not kept.

| What was promised | What came |
|-------------------|-----------|
| Alibaba search: verified, years, how often it answers, ready to ship, paid place | ✅ In all 48 results |
| Alibaba search: rating with its number | ✅ Without reviews it says 0 from 0, which we show as "not known" |
| Alibaba search: delivery | In 4 of 48. It is a date, such as "Delivery by Feb 18", so a later look does not keep it |
| Alibaba product: verified, years, on time | ✅ |
| Alibaba product: rating, and weight with packing | The fields are there, but were empty for this product. **A weight was not seen yet**, so owners will often have to type it |
| 1688 search: years | ✅ In all 60 results |
| 1688 search: smallest order | ✅ **New**: it is there after all, and is used now |
| 1688 product: rating with its number | ✅ |
| A product that is not there (R6) | ✅ 404 on both, and it costs one credit. Tried with numbers that nobody has, and not with a product that was really removed |
| `fresh=1` | In their description for both. Not tried, to stay at 6 calls |

## R2. What a look costs

- Every answer costs one credit, **also "not found"**. Errors of the service are free. 1,000 credits a month are free, and searches use them too. After that: $2 for 1,000, or $1 with a plan of $50 a month.
- A store with 20 products needs about 87 looks a month: 17 US cents without such a plan. **Earlier, 9 cents were named, which is only true with it.**
- **Decision**: a monthly limit for looks, ***500*** until the operator sets another number. That is at most $1 a month. Searches are never held up by it.

## R3. The order of results

- **Decision**: fixed points, in `sourcing/ranking.py`. 60 of 100 for how well it fits (its place in the service's own answer, for each marketplace alone; each place further down costs 2 of 100), 40 for the supplier: rating 16, verified 10, years 6 (full from 8 years), answers 4, ready to ship 4.
- An unknown fact gives **half** of its points, so an unknown supplier is neither good nor bad (FR-1003).
- The rating is counted as if ***25*** more people had given 4.3. So 5.0 from one person becomes 4.33, and 4.7 from 300 stays 4.67.
- A paid place gives no advantage: it counts as the middle of its page.
- Equal points: the cheaper one, and then the listing number. So the order is always the same.
- **Refused**: letting the AI judge suppliers (principle V), and hiding suppliers without facts, because that would remove 1688.

## R4. What the AI may do

It gets the first 16 of this order for each category, as today it gets the first 16 of the service. It never gets supplier facts, so it cannot change one. The sentence for the owner is put together by code from the points (FR-1005).

## R5. Exchange rates

- **Decision**: `https://open.er-api.com/v6/latest/USD`, once a day, by the worker. No key and no cost, all ten currencies of the briefs and the yuan, also Somali, Ethiopian, Ugandan, and Tanzanian money for later. It allows business use and keeping, and tells when it was made and when it ends (`time_last_update_unix`, `time_eol_unix`).
- **Its conditions**: a link "Rates By Exchange Rate API" on each page that uses the rates. Not to be passed on by a program: we show amounts to people only. It calls itself unsuitable for real transactions, so our pages say "about".
- **Checked before use**: a success, a date that is newer, all of our currencies, and no rate that moved by more than ***25 percent*** since the last one. Otherwise the old rate stays, and it is written in the log. **After 7 days without fresh rates, up to three times as much is believed.** Otherwise, a currency that really lost its value would never be renewed again.
- It is not read while the marketplace is the invented one, so no test reaches the internet.
- One real answer was read on 2026-12-30, and the program could use it.
- The table in `catalog.py` stays as the first rate, with its date 2026-12-23.
- **Refused**: `fawazahmed0/exchange-api` (free of all conditions, but nobody promises what is in it), and the European Central Bank (no East African money).

## R6. "No longer offered"

- API.SH answers 404 for a removed product. **Today our adapter treats 400 and 404 alike**, as "nothing found". For a look they have to be different: only 404 counts.
- **Decision**: the first 404 plans a second look ***24 hours*** later. The second one tells the owner. Any other answer in between begins anew.

## R7. Another product behind the same link

- **Decision**: if fewer than ***a third*** of the words of the old title are in the new one, it is "changed", and no price is compared. Suppliers change words all the time, so equal texts are not needed.

## R8. Real cost

All in whole cents of the store's currency. Each cost is rounded up, and what the owner earns is rounded down.

```text
piece    = supplier's price x rate
shipping = the owner's amount for this product, or weight in kg x price for one kilo
customs  = (piece + shipping) x percent
cost     = piece + shipping + customs + other costs
earned   = selling price now, without its tax - cost
```

- With several versions, each has its own price and its own supplier's price, if it is known. The one that earns least is shown and counts for warnings.
- If a part is not known, the page says "at least", and never shows the sum as complete. If the known parts alone are above the price, the warning comes all the same.
- **Suggested price**: `cost / (1 - margin)`, with tax on top. Without a margin: three times the piece as today, but not less than the cost with its tax. While a part is not known, it is also with a margin not less than three times the piece, because shipping would be missing in it. It is raised to the bottom of the planned range, as today.
- If the owner has renamed the versions, nobody knows which one is which. Then the dearest supplier's price counts.
- Discount codes that take a sum from the whole order are compared with the least that a product earns.

## R9. When prices are looked at

- **Decision**: a side loop in the worker, every 10 minutes, at most ***5*** products each time. It takes approved products of stores that are online and whose plan runs, longest ago first, and writes down that it took one **before** it asks. So two workers never pay for the same look, and a stop loses at most one.
- If the service says that the credits are used up, it rests for a day. The alarm "search" exists already.
- A loss is news only if there was none with the price that the owner knows and the rates of the last look. If it is the money and not the supplier, rates older than 7 days are not believed.
- The operator's own stores need no plan.
- "Look now" of an owner asks for a fresh answer (`fresh=1`). The weekly look does not need it.

## R10. The same search twice

- **Decision**: answers are kept for 24 hours under a fingerprint of marketplace, words, and limits. No owner, no store, and no words are in it, so nobody can see who searched for what. Only the saved call is ours: the price of a search in credits stays as it is.
- Searches with a photo are not kept, because the photo is private.

## R11. Who sees it

- Today `private` of a product goes to everybody who may open the products, also to a helper with this right. **That contradicts FR-047** ("owner only"), and is corrected first (T876).
