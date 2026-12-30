# Quickstart: Better Sourcing

**No test asks API.SH or the exchange rates.** All answers are recorded shapes with invented suppliers.

| Try | See |
|-----|-----|
| `tests/unit/test_ranking.py` | The same results always in the same order, one 5.0 against 300 times 4.7, and unknown suppliers in the middle |
| `tests/unit/test_real_cost.py` | 20 products worked out by hand (SC-1002), and unknown parts |
| `tests/unit/test_exchange_rates.py` | A wrong, old, or missing answer keeps the rate from before |
| `tests/integration/test_sourcing.py` | Numbers for the whole store and for one product, and every place where a loss is asked about |
| `tests/integration/test_price_looks.py` | Dearer, gone twice, another product, no answer, two workers, and the monthly limit |
| `tests/security/test_who_sees_costs.py` | Shoppers, helpers, other owners, logs, and prompts never see a cost |

By hand, with the invented marketplace (`MARKETPLACE_PROVIDER=fake`): search, add a product, type a price for one kilo, and lower the selling price below the cost.

**With the real service** (T874): needs the owner's yes, because 6 calls are paid from the free amount.
