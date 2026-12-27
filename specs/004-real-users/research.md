# Research: Real Store Owners

**Date**: 2026-12-26

## Decisions

| Topic | Decision | Why | Rejected |
|-------|----------|-----|----------|
| Closing a store | A list of reasons | Owner, operator, deletion, and missing contact can overlap | One more value in `status`, where lifting one reason would open the store for all |
| Time for thinking | 14 days, the same as backups are kept | Then a backup that still exists nearly always holds the request | Deleting at once, which cannot be undone after a mistake or a theft |
| Deleted data and backups | Keep the requests, and delete again after restoring | Changing old backups is risky, and would make them untested | Editing each backup |
| The address of a deleted store | Keep only its fingerprint | Nobody can get it again, and the name of the business is gone | Keeping the name |
| Links | A random key, saved as a fingerprint, behind `#` | The same way as sessions today. What follows `#` is not sent to servers. | The key in the normal address, which ends up in records |
| Sending email | The worker makes the link and sends it | No readable link is saved, and the API has no wait that could reveal an account | Sending from the API |
| Kind of email service | SMTP with Python's own library | Works with nearly every service, so the choice can wait | The package of one company |
| Before confirming, by invitation | Work, but no publishing | Few people, whom the operator knows | Locking them out while email is not decided |
| Before confirming, open sign-up | Nothing at all | Otherwise signing in would show whether an address was new (FR-303), and fakes would cost money | The same rule for both |
| Second proof | A code from an authenticator app | Free, works without a network, and needs no package | A code by email, which falls together with the mailbox. Keys in the device, which need a new package. |
| Who is the operator | Named in the server's settings | A thief of an account or a mistake in the database cannot make an operator | A mark in the account |
| Watching | One status address, and a watcher somewhere else | A dead server cannot call for help (FR-316) | A program on the same server |
| First place for the watcher | GitHub's timer, as a proposal | It exists, and already sends you emails | Waiting for a paid service |
| Line in stores | Added by the program that shows stores | Works for stores that are online, and is outside of the AI's reach | Changing `storefront/`, which every store would have to be made from again |
| Limits | Take at the start, give back at the end | Never past a limit, and work never stops halfway | Counting afterwards |
| Fake accounts | Confirming, few messages, and a switch that closes itself | People with slow phones or screen readers are not shut out | Picture puzzles, and a third party that follows visitors |
| Languages | Two files with texts, and a cookie | Few pages, and no package needed | A translation package, or `/so/` addresses |

## What I checked in the code

- Every record of a store has `store_id`, and one list, `STORE_COLLECTIONS`, names their collections. Progress of work lies in two more
  collections that are found through the job.
- Which stores run, and what an address shows, is asked in one class (`HostedData`), every 2 seconds. So closing works within seconds.
- Shoppers' product answers come through a second class (`PublicData`). It must ask the same question.
- The database refuses unknown fields, so each new field needs a migration. Migrations run in the order of their numbers, and one with a
  lower number can still be added later.
- The rights of the database's users are set only once, when it is first made. So the backup cannot write its sign of life into the
  database without changing them by hand. It writes a small file instead.
- Only the worker can reach the internet through its own network. The API is not meant to.
- The checkout already says that the owner sees the name and email address, and that both are deleted after 30 days, but below the fields.
- A style with a lock keeps "This is a test store" visible. An AI's styles may not use such locks (`code_policy.py`).

## Looked up

- GitHub can [start a program at set times](https://docs.github.com/en/enterprise-server@3.13/actions/reference/events-that-trigger-workflows), at the earliest every 5 minutes, and says that it can be late. In public
  projects, [it stops after 60 days without changes](https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration). So it is a beginning, and not the final watcher.
- **Tried on 2026-12-27 (T441)**: the added line stays in a real published store on a phone, while loading, moving between pages, in the
  cart, going back, and against a style that tries to hide everything. The browser reports no error. The first try failed: as a `<div>`, the
  store's own program took it for one of its parts and removed it. As a tag of its own, `<sb-line>`, it is skipped. `tests/e2e/trust.spec.ts`
  repeats this with every change.
- Somalia's law: see the table in [spec.md](spec.md).

## Still open, for the owner

The country, the services under "Money: Decide Later", a Somali speaker, and a lawyer. None of them stops Releases 1 to 3.
