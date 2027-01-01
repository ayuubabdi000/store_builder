# Quickstart: Proving That It Works

Everything here runs on this computer or on the test copy, with invented stores.

1. **Kept pages**: 1,000 requests for one product within 10 seconds. The product is read at most 5 times (US1.1). Change its price, and it is right after 10 seconds.
2. **Gone is gone**: close, block, and delete a store while people look at it. Nothing of it is shown after 1 minute.
3. **Nothing personal**: two visitors with different carts open the same pages. Neither sees anything of the other.
4. **Neighbors**: heavy load on one store. Another one on the same server needs at most 20 percent longer.
5. **Orders in the rush**: 50 orders during the load. Each is there once, with the right price and stock.
6. **The last reserved place**: 20 owners at the same moment, and exactly one gets it.
7. **Moving**: a store changes its server while it is opened every second. Not one request fails.
8. **Off**: with `TRAFFIC=off`, all tests of today pass.

**The numbers for the operator** (SC-1401, Story 6): on a server like the real one, from a second computer. Needs the owner.
