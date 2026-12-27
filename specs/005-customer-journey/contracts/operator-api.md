# Contract: The Operator's Routes

Behind the second proof, as all of `/api/v1/operator`. Each action is recorded.

| Route | What it does |
|-------|--------------|
| `GET /requests` | Stores that asked: name, address, owner's email, since when, and how many real orders they have. Then all stores with a yes. |
| `POST /stores/{id}/real` | `decision` (`given`, `refused`, `stopped`) and `reason` (required for the last two) |

Rules:

- `given` is refused with 409 `terms_missing` while no terms are in force, and with `selling_incomplete` if something is missing by now.
- `stopped` works at once, also for the order pages that are open. Payment details disappear from every unpaid order's page.
- The operator sees the payment methods of a store that asked, because judging them is the reason for the yes. They are recorded as seen.
- A shopper's name, phone number, address, and payment number stay closed, except with a written reason, as today.
- The overview counts the requests that wait.
