# Implementation Plan: Email With Lettr, and Deleting a Store at Once

**Branch**: `013-email` (work in `main`) | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Status**: Approved by the owner on 2026-12-31, with the two changes under "What the Research Changed"

**Input**: Feature specification from `/specs/013-email/spec.md`

## Summary

Lettr becomes a third kind of the present mail service. The queue of messages gets ranks, an amount for each day, and a protection against double emails. On top come new emails for owners, a look for shoppers' emails, reports of what arrived, and newsletters that stay locked. Deleting at once uses the present deletion, made due now and guarded by a link. The facts are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13, TypeScript with Next.js 16, as today

**Primary Dependencies**: only existing ones (FastAPI, httpx, Pillow, PyMongo). **No new package and no new program.** One new outside service: Lettr, chosen by the owner.

**Storage**: MongoDB, 5 new collections and some new fields ([data-model.md](data-model.md)), migration `0045_mail.py`

**Testing**: pytest with a pretend Lettr. No network. The browser tests run on GitHub, as the owner decided.

**Target Platform**: the owner's server with Docker. Shoppers and owners read emails mostly on phones.

**Project Type**: web application

**Performance Goals**: an important email is handed over within 1 minute, also with 500 others waiting. A store is gone within 5 minutes. (Proposed targets, not measured.)

**Constraints**: 100 emails a day for everybody together on the free plan; 3 requests a second; the key only in the worker; no real email without the owner's yes

**Scale/Scope**: with 100 a day, about ***25 to 30 real orders a day*** for all stores together (estimate: 3 emails for each order, and some for accounts). After that, the paid plan is needed.

## Constitution Check

| Principle | Before | After the design |
|-----------|--------|------------------|
| I. Own backend | Pass | Lettr only delivers. Everything that counts stays with us. |
| II. AI only in the frontend sandbox | Not touched | No AI in this feature |
| III. Untrusted until validated | Pass | Reports are checked, and can only count or mark. Words of owners and shoppers are made safe in one place. |
| IV. Isolation | Pass | Choices, readers, and newsletters go through the shared data layer. New tests with two owners, a helper, a shopper, and a thief. Numbers for the operator hold no address and no store. |
| V. Deterministic | Pass | Everything is code |
| VI. Specification first | Pass | **The owner approves plan and tasks before code** |
| VII. People's data | Pass | Deleting at once strengthens it. Lettr is named in `docs/personal-data.md` and the privacy draft before the first real email. Of addresses that do not work, only a fingerprint is kept. Deleted stores stay deleted after a restore (R8). |
| VIII. Paid before provisioned | Not touched | Nothing is bought |

**One new service is justified**: without one, no email can be sent at all. No exception is needed.

## How It Fits Together

```text
something happens ─▶ message (only numbers) ─▶ queue: 1 safety  2 orders  3 other  4 news
                                                      │
                                     worker takes one, if the amount allows it
                                                      │
                                    writes it now ─▶ Lettr ─▶ mailbox
                                                      │
          operator's numbers ◀── marks the address ◀── report "arrived / bounced / spam"

delete now ─▶ name + password (+ code) ─▶ email with a link ─▶ page says what goes
           ─▶ last button, signed in ─▶ everything checked again ─▶ offline ─▶ deleted
           ─▶ email to the owner, and only a number to the operator for new servers
```

## Project Structure

### Documentation (this feature)

```text
specs/013-email/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/{api,lettr}.md
├── checklists/requirements.md
└── tasks.md, TRACKER.md        # the next step
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0045_mail.py
└── src/store_builder/
    ├── mail/
    │   ├── base.py, providers.py, sending.py, messages.py, texts.py, orders.py   # present
    │   ├── lettr.py         # the only place that knows Lettr
    │   ├── kinds.py         # each kind of message: rank, and whether it can be switched off
    │   ├── amounts.py       # how many may go out now. Only calculates.
    │   ├── frames.py        # look and text of an email, from the same parts. Only calculates.
    │   ├── reports.py       # takes in what arrived
    │   ├── owners.py        # new orders, stock, and the week
    │   ├── choices.py       # what each person wants, and the link for leaving
    │   └── news.py          # newsletters and their readers
    ├── accounts/{deleting,links}.py, accounts/deleting_now.py
    ├── auth/routes.py, commerce/{orders,order_steps,stock}.py
    ├── operator/{routes,command}.py, health/status.py
    ├── shopping/{forms,pages}.py, images/routes.py     # the tick, two pages, the logo as PNG
    └── core/{config,database}.py, jobs/worker.py
apps/workspace/src/app/
├── workspaces/[id]/deploy/{DeleteStore,DeleteNow}.tsx
├── workspaces/[id]/{emails,newsletters}/, emails/stop/
├── link/LinkWork.tsx, operator/mail/
infra/server/{compose.yaml, README.md}
```

**Structure Decision**: everything about emails stays in the present folder `mail/`. The worker sends, as today. The API only takes in reports.

## Order, and What Is Useful When

1. **Emails really arrive** (story 1). After this, you can connect Lettr, and all present emails work.
2. **An email for each new order** (story 2).
3. **Delete a store at once** (story 3). Needs 1.
4. **Know what did not arrive** (story 4). Deleting at once asks whether the address works, so until then it only asks whether it is confirmed.
5. **Look, receipt, and answers** (story 6), before the choices, because more people see it.
6. **Stock, week, and choices** (story 5).
7. **Newsletters** (story 7), locked.
8. **Final checks**, with the real try, for which I ask.

Each step is useful alone, and can go online alone.

## What the Research Changed

| In the specification | Now | Why |
|----------------------|-----|-----|
| FR-1224: a corrected address is freed "also at Lettr" | A **corrected** address works by itself. For the **same** address, you write to Lettr's support once. | Lettr has no function for it (R7) |
| FR-1238: newsletters must not use the kept amount | They stop already at **half** of the day | Else 80 newsletters could stop the emails about orders (R5) |
| FR-1217: a restore brings no store back | On the same server it works already. For a **new** server, you get an email with a number for each store deleted at once. | Such a list would be lost with the server (R8) |

## Testing

Tests first. Each guard is removed once, to see that a test fails: no following, words stay words, the key against double emails, the reserve, each of the five proofs for deleting, the check at the last button, the password for reports, no shopper's details in owners' emails, the store filter, and the lock of newsletters.

## Risks

| Risk | What we do |
|------|------------|
| 100 emails a day are too few | Ranks, a reserve, and a warning at 80 percent. The operator decides about paying. |
| Lettr does not accept the domain, or closes the account | Everything goes on without email. `smtp` allows another service without new code. |
| One owner's newsletter ruins the arrival of all emails | Locked, allowed store by store, confirmed readers only, stopped at complaints |
| Somebody deletes the store of another | Five proofs, 7 days after a new address, and a warning email |
| A store is deleted by mistake | "In 14 days" is chosen already. The page says what goes. Nobody can bring it back. |
| An email shows something private | Owners' emails hold no details of shoppers. Lettr's logs may keep texts for 30 days (R13). |

## Complexity Tracking

| Added | Why | Simpler way that was refused |
|-------|-----|------------------------------|
| `silent_addresses` | An address can belong to an owner, a helper, or a shopper of any store | A mark at each account and order: the same address would be tried again and again |
| `mail_days` | Numbers without addresses, for the amount and the operator | Counting messages: they would have to be kept longer, with more in them |
| Our own newsletters in place of Lettr's | Shoppers' addresses stay with us and are deleted with the store | Lettr's contacts: kept there without end, and paid above 500 people |
| An email with a number to the operator | The only place outside the server that costs nothing | A list on the server is lost with it |
