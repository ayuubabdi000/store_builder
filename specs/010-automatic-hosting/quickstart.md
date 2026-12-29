# Quickstart: Automatic Hosting

**Nothing here buys anything.** The pretended provider (`HOSTING_PROVIDER=pretend`) has servers, prices, and mistakes on demand.

| Try | See |
|-----|-----|
| `tests/unit/test_server_money.py` | 1,000 random orders of payments, repeats, and stops. The sums are always right. |
| `tests/integration/test_places.py` | 20 at once for one place |
| `tests/integration/test_server_orders.py` | Every lost answer, 202, refusals, a stop after each step: never two servers |
| `tests/integration/test_before_buying.py` | Each of the six conditions broken alone, and what a yes can and cannot do |
| `tests/unit/test_hostinger.py` | The adapter against answers written as in the official description, without a network |
| `tests/integration/test_other_server.py` | A real Runner behind the secure door, a wrong secret, and a server that disappears |
| `tests/integration/test_hosting_ends.py` | 14 days, notes, places, coming back |
| `tests/integration/test_server_renewal.py` | With money, without, a lost answer, a dearer price, and beside a purchase that is stuck |
| `tests/integration/test_refunds.py` | A payment that was given back leaves the book once |
| `tests/integration/test_lost_server.py` | A server that is gone, too little room, one that comes back, and a real connection |

With real money, only together with the owner: [the first purchase](../../infra/server/README.md).
