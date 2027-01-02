# Acceptance Record

**Date**: 2026-12-25 | **Follows**: [quickstart.md](../specs/001-store-builder-mvp/quickstart.md)

**Result so far**: all eleven criteria pass in automated tests. The MVP is **not accepted yet**, because the last step needs
people: the whole demonstration on the real server, and five testers.

| Meaning | |
|---------|---|
| **Tests** | An automated test proves it, on every change, also on GitHub |
| **Real services** | It was also done with the real AI service, on the development computer |
| **Real server** | It was seen on the real server |

## The eleven criteria

| ID | Criterion, in short | Tests | Real services | Real server |
|----|---------------------|-------|---------------|-------------|
| AX-01 | A brief is checked and submitted | Yes | Not needed | Yes, with the first store |
| AX-02 | The brand is made and saved for the right store | Yes | Yes | Yes, with the first store |
| AX-03 | Products are complete, and wrong answers are refused | Yes | Yes | Yes, with the first store |
| AX-04 | A store is made from the shared pages | Yes | Yes | Yes, with the first store |
| AX-05 | A store never shows another store's data | Yes | Not needed | **Open**: needs a second store |
| AX-06 | An edit changes only allowed files, and is shown | Yes | Yes, 10 of 10 | **Open** |
| AX-07 | A broken change is never published | Yes | Not needed | **Open** |
| AX-08 | A private preview before publishing | Yes | Yes | Yes, with the first store |
| AX-09 | Publishing gives a working address, and says what failed | Yes | Yes, 20 of 20 | Yes, with the first store |
| AX-10 | Protected files and secrets stay out of reach | Yes | Yes, 3 of 3 refused | Container checks passed there |
| AX-11 | A test order reaches only the right store | Yes | Not needed | **Open** |

## Failure and security checks

| Check | Where it is proven |
|-------|--------------------|
| Invalid answers of a model, at most three attempts | `test_generation.py`, `test_store_builder_agent.py`, `test_changes.py` |
| AI service stopped | `test_generation.py`, `test_changes.py`, `images.spec.ts` |
| Missing sizes | `test_products.py`, `generate.spec.ts` |
| Search service off, or too few results | `test_product_search.py`, `generate.spec.ts` |
| Private costs never public | `test_storefront_api.py` |
| A failed first design keeps the standard one | `test_initial_design.py`. It also happened with the real service. |
| Restart at every step of every kind of work, 36 cases | `test_recovery.py` |
| Another owner is refused at every operation | `test_secret_leaks.py`, `test_store_isolation.py`, `test_previews.py` |
| Broken build | `test_changes.py`, `edit.spec.ts` |
| Protected files, and code that tries to get out | `test_file_policy.py`, `test_sandbox_escape.py` |
| Planted secrets in prompts, containers, stores, the database, answers, and logs | `test_secret_leaks.py`. Source control is scanned on GitHub. |
| Failed publishing keeps the earlier version | `test_deployments.py`, `test_hosting.py` |
| Changed price, and a double click | `test_orders.py`, `order.spec.ts` |
| An old version can be made again exactly | `test_recovery.py` |
| Accessibility, keyboard only, and three widths | `accessibility.spec.ts`, about 30 pages |

## Known limits

- **Not for real customers**: the free text service may learn from what it is sent. Choose another one first.
- An automatic check finds only some accessibility problems. Nobody with a screen reader has tried it.
- A design that an AI made for a store is checked for errors and for the test store line, but not for readable colors.
- Deleted names of shoppers can stay in the nightly copies of the database for two more weeks.
- All stores depend on one server. If it stops, they all stop.

## The customer journey (005)

Checked on 2026-12-28 on the development computer, with invented people and orders only.

| What must be true | Proof |
|-------------------|-------|
| The last 5 pieces are never sold twice, with 20 shoppers at once, and again after unpaid orders have ended (FR-419) | `test_real_orders.py`: twice exactly 5 orders, and 15 are told |
| A store from before all this still takes a test order (NFR-405) | `test_real_orders.py` |
| AI is not involved in orders, sums, payments, or messages, and got no new tool (NFR-406) | Compared with the version before: only the fixed sentence about paying, and reading delivery prices in the store's own sandbox |
| Names, phone numbers, addresses, payment numbers, and private links are in no log, no AI text, and not in the store's own program (NFR-402) | `test_secret_leaks.py` |
| Every new page works with only a keyboard, is accessible, and fits 360 to 1440 pixels (NFR-403) | `selling.spec.ts`, `buying.spec.ts`, `help.spec.ts` |
| Pages can be read on a slow phone connection (NFR-404, NFR-409) | [measurements.md](measurements.md) |

**Not proven**: anything on the real server, on a real phone, with a real shopper, or with real money.

## Still open

1. **Owner**: do the main demonstration on the real server with a second store, about 30 minutes: change its look, publish, and
   place a test order. This closes AX-05, AX-06, and AX-11 there. (T103)
2. **Owner**: watch five people with [five-testers.md](five-testers.md). (T101)
3. **Owner**: write one or two sentences on why MongoDB was chosen.
4. **Owner**: one complete order on the real server with a real phone. (T567 of 005)

## Real store owners: what must be true

The ten points of [the specification](../specs/004-real-users/spec.md), checked on 2026-12-27.

| Point | In short | State |
|-------|----------|-------|
| SC-301 | 9 of 10 people get back in within 5 minutes after forgetting the password | The whole way passes in a browser test. **Open**: with people |
| SC-302 | A store goes offline in under a minute | Passes in tests. **Open**: on the real server |
| SC-303 | Nothing of a deleted account is left | Passes: a test searches every record, also after a backup was restored |
| SC-304 | The operator hears of 10 of 10 failures within 10 minutes | 6 of 6 parts with a quick watcher. **Open**: the timer is not switched on |
| SC-305 | Everything back on an empty server within 4 hours | Passes on the development computer. **Open**: on a second server |
| SC-306 | 5 of 5 shoppers find who runs a store, and report it | Three presses at most, in a browser test. **Open**: with people |
| SC-307 | Nobody uses more than their limits, and no store closes because of one | Passes, also with 20 requests at once |
| SC-308 | A store is blocked within 2 minutes after a report | Passes in tests: reading and deciding are on one page |
| SC-309 | 4 of 5 invited owners publish a store without help | **Open**: needs people |
| SC-310 | 1,000 fakes use nothing | Passes: they stop at 200 accounts, and nothing was used |

Each outside service (emails, alarm, AI texts, pictures, product search) was switched off alone in `test_without_services.py`. Owners could still
sign in, publish, take a store offline, download their data, and ask to delete their account. The stores' pages, the agents, and the sandbox were
not changed.

## Before the first real owner

The list from [the specification of real store owners](../specs/004-real-users/spec.md), looked at on 2026-12-27.

| Point | State | Who |
|-------|-------|-----|
| Releases 1 to 6 are built and tested | **Done** on the development computer. GitHub's tests must also be green for the version that you deploy. | Claude |
| Releases 1 to 6 run on the real server, and somebody looked at them there | **Open** | Owner presses Deploy and looks |
| Private AI text service | **Open.** DeepInfra is chosen, and not connected or tested yet. | Owner makes the account and the key |
| Links handed over personally, or an email service | **Done**: links work. An email service is a decision for later. | |
| Backups in another place | **Open.** They lie on the same server. | Owner |
| Legal texts | **Open.** One gap is left: the country of the server. Approve them only after DeepInfra is connected, because they name it. | Owner decides |
| The operator's name, country, and address | **Open** | Owner enters them in Dokploy |
| Somali texts | **Ready**, and nobody has checked the words. Until you switch them on, the pages stay in English. | Owner |
| The alarm | **Open.** Built, but nobody has switched it on. | Owner agrees |
| One complete run on the real server | **Open** | Owner |

**Result: not yet.** No real owner may be invited before every point is done (gate 5 of the constitution). Testers with invented businesses may.

## Before open sign-up

The switch is built, and closed. Open it only when all of this is done. (T479)

| Point | State | Who |
|-------|-------|-----|
| Every point of "Before the first real owner" | **Open** | See above |
| An email service | **Open.** Without one the switch refuses to move. | Owner decides, about money |
| Room for more than 6 stores online | **Open** | Owner decides, about money |

**Result: not yet.** Until then, invite people one by one.
