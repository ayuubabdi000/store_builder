# Business Decision Register

Decisions of the platform owner. Only the owner changes them. Nothing about money is assumed.

| ID | Decision | Status |
|----|----------|--------|
| **BD-INF-001** | Purchasing authority | ✅ Approved, 2026-12-29 |
| **BD-EXP-001** | Grace period of 14 days | ✅ Approved, 2026-12-28 |
| **BD-FIN-001** | Share of plan payments for servers | 🙋 **Pending** |

## BD-INF-001: Infrastructure Purchasing Authority

- Store Builder may buy servers by itself **only** within the limits for spending, provider, plan, and capacity that the owner has set.
- Everything outside of them needs the owner's explicit yes, with a button.
- No purchase without enough verified **and** reserved money of customers.

- **Money that the owner adds by hand** (decided on 2026-12-29): it may pay for a server **only with the owner's button**. By itself, Store Builder uses only money of customers, and that is used first. Offered were also "like customers' money" and "never".

*Built in*: FR-911, FR-913, FR-928, FR-929, FR-930.

## BD-EXP-001: Subscription Grace Period

- 14 days, and the owner can change it.
- Hosting keeps its place during that time, and is suspended afterwards.
- Customer data is never deleted because of non-payment.
- Hosting comes back after a payment.

*Built in*: FR-919, FR-920, FR-931.

## BD-FIN-001: Infrastructure Revenue Allocation

The percentage of hosting plan payments for servers is **not chosen**. Until it is:

- No payment is allocated to servers.
- No new server is authorized, also not with the owner's button.
- Servers that are paid already go on, as far as money is there.
- Bought AI credits never count.

It is asked again with `/speckit-clarify` before buying is switched on. No option is chosen by itself, also not the recommended one.

*Built in*: FR-903, FR-904, FR-928.
