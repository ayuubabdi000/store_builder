# Quickstart Validation: Store Admin

How to prove that the store admin is right. Setup is in [README.md](../../README.md).

## Automatic checks

The same four commands as in [the quickstart of the new design](../002-workspace-redesign/quickstart.md).

| Check | Expect | Covers |
|-------|--------|--------|
| `test_order_states.py` | Allowed and refused changes, two windows, pages, search, old orders | FR-201 to FR-207 |
| `test_overview.py` | Numbers against a calculation by hand, time zones, canceled orders, no orders | FR-208 to FR-212 |
| `test_stock.py` | 20 shoppers for 5 pieces, canceling, versions, not counted, no number for shoppers | FR-213 to FR-217 |
| `test_customers.py` | Groups, deleting, 30 days | FR-218, FR-219 |
| `test_store_isolation.py`, `test_secret_leaks.py` | Another owner reaches nothing, and a planted name is in no log, address, or event | NFR-201, NFR-202 |
| `admin.spec.ts` | The way of an owner through all pages, also on a phone | FR-220 to FR-222 |
| `accessibility.spec.ts` | All new pages, light and dark, three widths | NFR-204 |

## By hand, about 10 minutes

| Step | Do this | Expect |
|------|---------|--------|
| 1 | Open a published store in the workspace | The overview opens |
| 2 | Order two products in the store as a shopper | "Orders" in the menu says "1 new" |
| 3 | Mark the order as done | It moves to "Done" |
| 4 | Set a product to 1 piece, and order it | The store shows it as not available |
| 5 | Cancel that order | It can be bought again, and sales went down |
| 6 | Delete the shopper's details | The order stays, without a name |
| 7 | Do steps 1 to 3 on a real phone | Everything can be read and pressed |

## Nothing else changed

```powershell
git diff --stat 13a86e5 -- storefront sandbox apps/api/src/store_builder/agents
```

It must print nothing.

## Speed

`tests/evaluation/admin_times.py` fills a test database with 5,000 orders and measures each route (NFR-205). The result goes into
[measurements.md](../../docs/measurements.md).
