# Plan of Release 5: Growing

**Date**: 2026-12-28 | **State**: approved on 2026-12-28 | **Wishes**: Stories 13 to 15, FR-530 to FR-535, in [spec.md](spec.md) | **Tasks**: Phases 20 to 23 in [tasks.md](tasks.md)

## Summary

A new version is tried on a copy first, and the version before can come back. More than six stores can be online, because a store that nobody visits sleeps. You write plans with prices, and owners pay you directly. No new package, and no service that costs money.

**Order**: owners pay, more stores, test copy. The first can be built completely on this computer. The second needs measurements, and the third needs your server.

**Not in this release**: automatic payment (Story 16). It needs a payment company that accepts owners in Somalia.

**The tests of Releases 2 to 4 have not finished.** The owner wants to build on first. Nothing goes to the real server before all of them are green.

## Decisions

### Owners pay for Store Builder

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| G1 | You write each plan yourself: name, price, currency, 1 to 12 months, and the limits that exist today (stores, online, AI, searches, pictures) | FR-533. Prices are your decision. | Prices that I invent |
| G2 | As long as you have written no plan, everything stays as it is today, and nobody is asked for money | The first owners should try it | A date on which it begins |
| G3 | One plan can be the free one for trying. New accounts get it once, for as many days as you say. | FR-533 | Trying without an end |
| G4 | The owner chooses a plan, reads whom to pay and which reason to write, pays outside of Store Builder, and enters the payment number. Only your "yes" makes it paid. | FR-534, and Store Builder never touches money | Believing the number |
| G5 | What was agreed (price, limits, end) is copied when somebody pays. A changed plan counts from the next payment. | Scenario 5 | Looking it up in the plan each time |
| G6 | Paying early adds the time at the end. Nothing continues by itself, and nothing is taken automatically. | Fair, and FR-534 | Starting again from today |
| G7 | Notes 14, 7, and 1 day before the end: in the workspace always, and by email once you have an email service | Scenario 3 | Email only |
| G8 | After the end: 14 more days in which everything works. Then the stores go offline and no new AI work starts. | Scenario 3 | Stopping on the last day |
| G9 | Unpaid never deletes anything. Open orders, their pages for shoppers, the download, and leaving keep working. | FR-535 | Locking the account |
| G10 | After your "yes", the stores that went offline for this reason come back by themselves, if there is room | "Everything is back at once" | Publishing each one again |
| G11 | Your own limits for one person, which exist today, still win over a plan | Helping somebody must stay simple | Two places that contradict each other |

### More stores

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| G12 | A published store sleeps after 30 minutes without a visitor, and wakes with the next one. Only stores that are awake use memory. | 30 stores without 30 times the memory | A server five times as big |
| G13 | The finished store is kept, so that waking does not build it again. It came out of a sandbox, so it only ever goes back into a sandbox of the same store. | Building takes much longer than 5 seconds | Building at each visit |
| G14 | If waking takes longer, the visitor sees a page of ours, "The store opens", which goes on by itself. It is never shown for orders, paying, and "My orders": these pages come from the server and need no store that is awake. | An order must never wait for it | An error |
| G15 | Two numbers become settings: how many may be awake (6 today) and how many may be online (30). If all places are taken, the one without visitors for the longest time sleeps. | A bigger server is then only a changed number | Fixed numbers in the code |
| G16 | A store may only wake a few times in an hour because of the same visitor | Nobody can keep all places busy | No limit |
| G17 | Your overview shows both numbers, and warns from 80 percent | FR-532 | Finding out when an owner is refused |

### Trying new versions, and going back

| No. | Decision | Why | Not chosen |
|-----|----------|-----|------------|
| G18 | GitHub makes the finished programs once, after its checks are green, each with the number of its version. Off until the owner sets `FINISHED_PROGRAMS`, because everybody can download them. The database and certificate programs are still made on the server, as today, because going back must not touch them. The copy and the real website use exactly the same ones. | FR-530: what you have tried is what you get. It is free for a public project. | Building on the server each time, as today |
| G19 | The copy runs on your present server under addresses of its own, with its own database, passwords, and network, with one store, and with pretended AI, search, pictures, and emails. You start it to try something, and stop it afterwards. | A second server costs money | A second server. Better, if you want to pay for it. |
| G20 | The copy never gets a backup or a key of the real website. A program fills it with invented stores and people, and it refuses to run anywhere else. | FR-530 | Copying real data and hiding names |
| G21 | Going back means choosing the number of the version before. All of them stay on GitHub, because that is free. | FR-531, within 10 minutes | Undoing the code first |
| G22 | A version may only add to the database, so that the version before still works with it. A check on GitHub refuses one that removes or renames something. No order is lost, because the database does not go back. | FR-531 | Going back to a backup, which loses orders |

## What Is Saved

| Where | New | Rules |
|-------|-----|-------|
| `plans` (new, of the operator) | name, price, currency, months, limits, `free_days`, `state` (`offered`, `ended`) | A price in the smallest unit, as everywhere. At most one free plan. |
| `plan_payments` (new, of an account) | plan and everything agreed, payment number, `state` (`waiting`, `confirmed`, `refused`), reason, who decided, when | One waiting payment for each account. Never changed after the decision. |
| `accounts` | `plan`: limits, `paid_until`, notes that were sent | Empty means: as today |
| `deployments` | `asleep`, and why a store is offline (`unpaid`) | |
| Files of finished stores | One for each published version, with a check number | Deleted with the store, and once the version is not online any more |

## Addresses

| Address | What it does | Answers |
|---------|--------------|---------|
| `GET /account/plan` | Plan, limits, end, offers, and whom to pay | |
| `POST /account/plan/payments` | Chooses a plan and sends the payment number | 409 `payment_waiting`, 409 `plan_ended` |
| `GET, POST /operator/plans`, `PUT …/{plan}` | Writes and ends plans | 422 |
| `GET /operator/plan-payments`, `POST …/{payment}` | Confirms, or refuses with a reason | 409 `decided_already` |
| `GET, PUT /operator/how-to-pay` | Whom owners pay, and with which service | 422 |

Helpers have no access to any of these. An owner's plan is their own business.

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| Store Builder never receives, holds, or sends money | Pass | Owners pay you outside of it. It only writes down what you confirm. |
| IV. Stores are apart | Pass | A finished store only goes back into a sandbox of the same store. Tried with two stores. |
| V. Untrusted code stays in a sandbox | Pass | Kept files are never opened or run outside of one |
| Real data only on the real website | Pass | The copy has its own passwords and network, and is filled with invented people |

## Risks

| Risk | What I do |
|------|-----------|
| Waking takes longer than 5 seconds on your server | It is measured before the rest is built (T705). If it is too slow, more stores stay awake, and I tell you what server that needs. |
| The present server has no room for 6 awake stores and the copy | The copy has one store, and starts only when there is room |
| Two versions of the database at the same time | G22, tried with an order between the versions |
| An owner has paid, and you forget to confirm | Your overview shows waiting payments first. While one waits, stores do not go offline. |
| The programs on GitHub are public, as the project is | They are searched for passwords before they are saved. Settings are never inside. |

## Needs You

| What | When | If not |
|------|------|--------|
| **Your prices**, and what each plan includes | Before the first owner pays | It is built with invented prices in tests only, and nobody is asked for money |
| Whom owners pay: name, service, and number. You type it in yourself. | Before the first owner pays | Owners cannot choose a plan |
| A lawyer or accountant for what you sell: terms, receipts, tax | Before the first owner pays | Plans stay switched off |
| Three new entries in Hostinger for the addresses of the copy | For the test copy | The copy runs on this computer only |
| Changing Dokploy to the finished programs, with a backup first | Once everything is tested | The server goes on as today |
| A bigger server | Only if the measurements say so | Fewer stores are awake |
