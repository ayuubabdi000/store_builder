# Quickstart Validation: Real Store Owners

How to prove that each release is right. Setup is in [README.md](../../README.md).

## Automatic checks

The same four commands as in [the quickstart of the new design](../002-workspace-redesign/quickstart.md).

| Check | Expect | Covers |
|-------|--------|--------|
| `test_closing.py`, `test_deleting.py`, `test_export.py` | Offline and back, the last place, deleting with two owners, every collection, a restored backup | FR-308 to FR-314 |
| `test_accounts.py`, `test_mail.py` | Links once and in time, the same answers, sessions that end, no email service | FR-301 to FR-307 |
| `test_status.py`, `test_watch.py` | Each part stopped, one alarm, no private words | FR-315 to FR-318 |
| `test_trust.py`, `test_reports.py`, `test_store_line.py` | Contact, terms, reports, a line that no AI change can hide | FR-320 to FR-327, FR-340 |
| `test_usage.py` | 20 requests at once, giving back, never stopping work | FR-328 to FR-330 |
| `test_operator.py`, `test_operator_privacy.py` | 404 for others, codes once, reasons, the record | FR-331 to FR-334 |
| `test_sign_up.py` | Closed and open, 50 people behind one address, 1,000 fakes | FR-335 to FR-338 |
| `test_without_services.py` | Each outside service off, one after another | NFR-306 |
| `tests/evaluation/slow_pages.cjs` | Text within 5 seconds at 400 kilobits a second | NFR-303 |
| `test_store_isolation.py`, `test_secret_leaks.py` | Another owner reaches nothing, and no key is in any record | NFR-301, NFR-304 |
| `account`, `closing`, `trust`, `operator`, `accessibility.spec.ts` | The way of a person through all new pages, two languages, light and dark, three widths | NFR-302, FR-339 |

## By hand

| Release | Do this | Expect |
|---------|---------|--------|
| 1 | Take Honeywick offline, open its address on your phone, and put it back | "This store is closed", then the store again |
| 1 | Make a store "Test", delete it, and change your mind | It is back, and offline |
| 1 | Download your data, and open `index.html` | You recognize everything |
| 2 | Make a password link with the command, and use it on your phone | The computer is signed out |
| 3 | Stop the worker in Dokploy, and wait | One alarm. After starting it again, one message that it is over. |
| 3 | Follow the steps for restoring on an empty server | You can sign in, and stores open. Write down how long it took. |
| 4 | Find out who runs Honeywick, and report it | Three presses at most |
| 5 | Open `/operator` with a second account | "Page not found" |
| 5 | Block the second account's store, and lift it again | Closed within a minute, then open |
| 6 | Invite a friend, and let somebody else try without an invitation | Only your friend gets in |

## Nothing else changed

```powershell
git diff --stat 17f5250 -- storefront sandbox apps/api/src/store_builder/agents
```

It must print nothing, unless T441 showed that the line must be a part of the store and you agreed.
