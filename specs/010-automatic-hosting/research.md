# Research: Automatic Hosting

**Date**: 2026-12-28. Hostinger's facts are from its [official API description](https://developers.hostinger.com/openapi/openapi.json), version 11.2.0, read on that day. Nothing was called with a key.

## Assessment of What Exists

| Part you asked for | What is there | Decision |
|--------------------|---------------|----------|
| Billing Service | `PlanData`, `CheckoutData`, `payments/watching.py`: proven payments, counted once, all or nothing | Reuse. Add one entry to the book in the same change. |
| Subscription Manager | `accounts/plans.py`: notes, end, offline, back. `LeavingData` closes and opens stores. | Reuse. The 14 days become a setting. |
| Runner | `sandbox/runner.py` starts containers with fixed limits. It has no secret and no network. | Extend: a secure door for other servers, and a question "how full are you?" |
| Publishing | `deployments/`: job, test, going live, address | Reuse. It asks for a place first. |
| Showing stores | `deployments/gateway.py` (`Shops`) runs what the database wants | Extend: each store on the server of its place |
| Recovery | `Shops` starts a store again after a stop. Backups each night, on the same server. | Extend to lost servers |
| Capacity Manager, Provider Adapter, Provisioning, book | Nothing. The number 6 is fixed in `MOST_SHOPS`. | New |

**Why other servers stay so small**: a store's container has no network. It asks for products through its own input and output, and the program on the main server answers from the database. So another server needs only the Runner. It gets no password, no database, and no data of people.

## Decisions

### R1. Only the Runner runs on other servers
- **Decision**: `Shops` on the main server opens containers through the Runner of the server where the store has its place.
- **Rationale**: Isolation stays exactly as it is. A lost server loses nothing.
- **Alternatives**: a complete Store Builder on each server (many databases), Docker Swarm or Kubernetes (forbidden), stores with their own network (weaker isolation).
- **Price of it**: all visits still go through the main server. It stays the limit for very many visitors.

### R2. TLS with a secret for each server
- **Decision**: Python's own `ssl` with a shared secret (PSK), TLS 1.2, `ECDHE-PSK-CHACHA20-POLY1305`. The secret is calculated from `HOSTING_SECRET` and the server's number.
- **Rationale**: Tried on 2026-12-28: a wrong secret, no secret, and a false server are refused. No certificate to renew, no new package, and nothing secret in the database.
- **Alternatives**: certificates (a package or a tool to make them), WireGuard (changes the main server's network), SSH (a key that opens the whole server).

### R3. An order is written down first, and never repeated
- **Fact**: `POST /api/vps/v1/virtual-machines` buys and sets up. It has **no key against repeating**.
- **Decision**: Before sending, the order is saved with a host name of its own (`sb-<number>`) and the list of servers known until then. A lost answer is answered by looking: a server with this name, or one subscription that was not there before.
- **If looking gives nothing for 30 minutes**: the state is `unclear`, and the owner decides. Never the program.

### R4. "Payment is being processed" (202) is a normal answer
- **Fact**: Then only a subscription is named, and the server is **not set up**.
- **Decision**: Wait until the server of this subscription is there in the state `initial`, then use `POST …/{id}/setup`, which exists for exactly that.

### R5. Cost
- **Facts**: Prices are in cents without taxes. `first_period_price` can be lower than `price`, which counts for each later period.
- **Decision**: needed = `price` × 3 months × (100 + tax) / 100, rounded up. The tax percentage is set by the owner. Just before ordering, the price is read again, and a higher one stops the order.

### R6. Automatic renewal is switched off
- **Facts**: A subscription has `is_auto_renewed`. There are calls to switch it off, and to renew.
- **Decision**: Off, right after buying. We renew with `POST …/subscriptions/{id}/renew` 7 days before the end, only with reserved money. A lost answer is answered by looking whether the end has moved.
- **Not known**: whether Hostinger accepts "renew" for a subscription whose automatic renewal is off. **Must be tried with the owner's real account.**

### R7. Setting up
- **Fact**: A post-install script of at most 48 KB runs once. Its text is kept in the Hostinger account.
- **Decision**: It installs Docker and gVisor, loads the two finished programs by their version, and starts the Runner. It is deleted from the account after the test, because it holds the server's secret.
- **Needs**: finished programs on GitHub (`FINISHED_PROGRAMS`, built in 006, still switched off).

### R8. Firewall
- **Decision**: Hostinger's firewall lets only the main server's address reach the Runner's port. Everything else is closed, also SSH.

### R9. One order at a time
- **Decision**: A unique index allows only one open **purchase**, and one open **renewal** for each server. That answers "one need, one order" without locks, and a purchase that is stuck cannot let a running server end. A second need waits for the first server.

### R10. Places
- **Decision**: One record for each store that has a place, with the store as its key. A server counts its used places in its own record, in the same change.
- **How many**: (memory − 1 GB for the system − 1 GB for a new version that is tested beside the old one) / 1 GB, at most what the owner sets. A store may use up to 1 GB. KVM 2 with 8 GB gets **6**. The Runner allows one container more than places.
- **Alternatives**: counting what is used now (goes wrong when all stores are busy at once).

### R13. Prices for the pages
- **Problem found while checking**: only the worker has the key, and the pages need prices, sizes, and places to show.
- **Decision**: The worker saves the provider's offers every hour in `hosting_offers`. Pages read only that. If they are older than 24 hours, no months upfront are offered. Before an order, the price is read fresh.

### R14. Changing the secret between servers
- **Decision**: `HOSTING_SECRET` can hold two values. The first is for new connections, and the second is still tried until every server has the new one.

### R11. The key can do everything
- **Fact**: A Hostinger token "has the same permissions as the owning user". It could delete the main server.
- **Decision**: Only the worker gets it. The adapter has no call for deleting, stopping, or recreating a server, so no mistake of ours can do that.

### R12. Months upfront
- **Decision**: Your plans already have a length in months. Without room, only plans of 3 to 6 months are offered, and only those that cover the missing money. No second price list.

## What Cannot Be Known Without the Owner

1. Whether R6 works as described.
2. Which exact names and prices the owner's account sees.
3. How long a real server takes until it is ready.
4. Whether 6 real stores fit on 8 GB when all are busy.
5. How much memory an offer has. The description calls `metadata` in the price list "flexible", and promises nothing about it. So a size is `None` until a real answer has shown it, and an offer without a known size is never bought by the program.
