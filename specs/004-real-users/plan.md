# Implementation Plan: Real Store Owners

**Branch**: `004-real-users` | **Date**: 2026-12-26 | **Spec**: [spec.md](./spec.md)

## Summary

Store Builder gets what a demonstration does not need and real people do: closing and deleting, safe accounts, alarms, legal pages,
limits, an overview for the operator, and sign-up that can be opened. It comes in six small releases, each useful by itself. Nothing that
costs money is chosen. Each outside service sits behind a part that can be exchanged, with a pretend one for tests.

## Technical Context

**Language/Version**: Python 3.13 in the API and worker, TypeScript 7.1 with React 19 in the workspace

**Primary Dependencies**: FastAPI, Next.js 16.5, argon2, as today. **No new package**: emails use Python's own `smtplib`, the second proof uses
`hmac`, and downloads use `zipfile`.

**Storage**: MongoDB. Five migrations, `0013` to `0017`, one for each release that needs one. `0012` stays reserved for the store admin.

**Testing**: pytest with a real MongoDB, Playwright with axe, as today

**Target Platform**: Phones and computers from 360 to 1440 pixels, and the owner's own server

**Project Type**: Web application in an existing repository

**Performance Goals**: NFR-303 and SC-301 to SC-310, all proposed targets

**Constraints**: no change to `storefront/` or the agents, stores that are online keep working, no secrets in records or alarms, everything works
without email

**Scale/Scope**: up to about 100 owners, 6 stores online, 1 operator, 6 releases

## Constitution Check

Checked against version 1.4.0.

| Principle | Effect of this feature | Result |
|-----------|------------------------|--------|
| I. Own commerce backend | Email and alarm services are no commerce platforms, and can be exchanged | Pass |
| II. Frontend-only AI sandbox | Agents get no new tool. The new line in stores is added outside of the store's code. | Pass |
| III. Generated output is untrusted | Reports and contact details are typed by people, and shown as plain text only | Pass |
| IV. Store isolation, with the operator's exception | Owners keep today's checks. The operator has a separate class that returns counts and states only, and private content only with a valid, recorded reason. | Pass |
| V. Deterministic by default | No AI in any part of this feature | Pass |
| VI. Specification before code | Approved by the owner on 2026-12-26 | Pass |
| VII. People's data | This feature builds it | Pass |
| Gates 5 and 6 | Releases 5 and 6 begin with their lists | Pass |

**After the design (Phase 1)**: unchanged. There is no violation to justify.

## How It Is Built

### Release 1. Take offline, download, delete (Story 2)

**Closed for a reason.** A store gets a list `closed_for`, with any of `owner`, `operator`, `deletion`, and `contact`. It is open only when the list is
empty. So a store that the owner closed stays closed when the operator lifts a block. Every place that asks "is it open?" uses one shared
condition: which stores run, what an address shows, carts and orders, and the public product answers.

**A place on the server.** Putting a store back checks for a free place and takes it in one transaction, so two owners cannot take the last
one. If none is free, nothing changes, and the page says so.

**Deleting.** The owner types the store's name and the password. An entry in the new collection `deletions` says what goes and when. The store
closes at once, and unfinished work is canceled. The worker looks every hour for entries whose time has come. It deletes all records in
all collections that belong to the store, in small portions that can be repeated after a restart. A test compares the list with every
collection in the database, so a new collection can never be forgotten.

**After restoring a backup.** The time for thinking (14 days) is as long as backups are kept. So nearly every backup that still exists already
holds the request. For the rest, `backup.sh restore` first saves the entries of `deletions` and puts them back afterwards. Then a command deletes
again, ends all sessions, and only then may the website start.
**Known limit**: if the whole server is lost, requests since the last backup (at most a day) are lost too, and must be made again.

**Backups by age.** Today the newest 14 are kept, however old. They will be deleted after 14 days, but the last good one always stays.

**Download.** One `.zip` file, made when it is asked for: a page `index.html` that opens in any browser, orders and products as tables, the account and
briefs as text, and the pictures. It needs the password, and 3 are allowed each day.

### Release 2. A safe account (Story 1)

**Links.** A link holds a random key. Only its fingerprint is saved, as with sessions today. The key stands behind `#` in the address, so that no
server record and no other website sees it. The page sends it in the body.

**Emails.** The part `mail/` has three forms: `off`, `pretend` for tests, and `smtp`, which nearly every email service understands. The API only notes
"send this kind of message to this person". The worker makes the link and sends it. So a slow mail service stops nobody, answers take the
same time whether the account exists or not, and no link is ever saved in readable form.

**Without email**, the operator makes a link with a command on the server, until the overview exists (Release 5). Each use is recorded.

**Who has an account?** There are two ways to sign up, and neither reveals it:

| Sign-up | How it works |
|---------|--------------|
| By invitation (closed) | The link from the operator opens the form. The person can work at once, and confirms the address before publishing. Without a link the answer is always "closed". |
| Open (Release 6) | The answer is always "Look into your mailbox". The first sign-in needs the link from the message. Somebody who has an account gets a message that says so. |

**Languages.** A cookie `language`, like the one for light and dark. Texts of the pages in decision 1 lie in one file for each language. A test
refuses a text that is missing in one of them. Problems from the server are translated by their code. Each translated part names its language
for screen readers. Somali stays switched off until a Somali speaker has approved it.

### Release 3. It keeps running (Story 3)

**Signs of life.** Worker, stores, previews, and backup each leave a sign at regular times. The API adds the database, the space on the disk, and outside
services that keep failing. `GET /status` puts this together as "ok" or "trouble" with the names of the parts, and nothing else.

**The watcher is outside.** A small program, `infra/watch/watch.py`, asks `/status`. When something is wrong twice in a row, it sends one alarm, and one more
message when it is over. If there is no answer at all, that is an alarm too. Where it runs is **DECIDE LATER**. To begin, it can run on GitHub,
which already has the project: it opens an issue, and GitHub writes an email to you. GitHub may start it late, so the 10 minutes of SC-304 cannot
be promised that way. The project is public, so such an issue says only "a part has stopped", without naming which one.

**Restoring** is practiced on an empty server in a test, with the written steps only, and the time is recorded.

### Release 4. Trust (Story 4)

**Legal texts** are files in the project, with a version and a date, in both languages. Each has a mark `approved`. The website refuses to show a text
without it on the real server. I write what must be covered, and a lawyer writes or checks the words.

**The line in stores.** "Contact · Privacy · Report this store", and one sentence: if you order, the owner sees your name and email address for 30
days. The program that shows stores adds it to each page, outside of the store's own code. So it works for stores that are online already, and
no AI change can remove it. Its style uses the same lock as the line "This is a test store". The three pages behind it are also answered by
that program, never by the store.
**This must be tried first (T441)**, because the store's own program could remove what it does not know. If it does, the fallback is a new
part in `storefront/src/lib`, which needs your yes, since every store would then be made again.

**Contact.** Name and email address are needed for publishing. Phone or WhatsApp is optional. Stores that are online today get 30 days, with
a note on every page of the owner. Then `closed_for` gets `contact`.

### Release 5. Limits and overview (Stories 5 and 6)

**Limits.** A job takes its share when it starts: one piece of AI work, and as many searches or pictures as it may need. What was not used goes
back at the end, and everything goes back when the failure was not the owner's. So two requests can never go past a limit, and work that
has begun always finishes. Taking and starting happen in one transaction.

**The operator** is named in the server's settings, not in the database. A stolen account cannot make itself the operator. The second proof is a
six-digit code from an app on your phone. Its secret is also only in the settings and in your password manager, which is the way back in when
the phone is lost. A proof lasts 30 minutes without use, and a code works once.

**The overview** is a part of the workspace at `/operator`. Its data comes from one class, `OperatorData`, that lists each field it may return. For
everybody else, addresses there do not exist. Private content needs a grant: one store, one hour, one reason. The owner sees it in "Your
account".

### Release 6. Open sign-up (Story 7)

A switch in the overview, "closed" at the start. An open sign-up needs a working email service, so the switch refuses to move without one.
There is no picture puzzle, because it shuts people out. Instead: an account that is not confirmed can do nothing, disappears after 7 days,
one address can get only a few messages, and more than 200 sign-ups an hour close sign-up and send an alarm.

## Risks

| Risk | Answer |
|------|--------|
| Something is deleted that should stay | 14 days, name and password, a test with two owners that counts every record before and after |
| Something stays that should be deleted | A test that fails when a collection is not on the list |
| The line breaks a store's page | Tried first on a store with its own design, on a phone, and in moving between pages |
| Messages land in spam | Decided with the email service. The page says where to look, and the operator can hand over a link. |
| A wrong Somali text misleads somebody | It stays off until a Somali speaker approves it |
| The new parts slow down a small server | No new program runs on it. The watcher is outside. |
| The operator is locked out | The secret is in the password manager, and the server's terminal always works |
| The store admin (003) is built at the same time | Do one after the other. Its migration keeps the number `0012`, and its collection must join the list for deleting and downloading. |
| A release is only half ready | Each one has its own tests and your yes, and can go online alone |

## Project Structure

### Documentation (this feature)

```text
specs/004-real-users/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md
├── contracts/{account-api,operator-api,public-pages}.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
apps/api/
├── migrations/{0013_closing,0014_accounts,0015_contact,0016_usage,0017_operator}.py    # new
├── src/store_builder/
│   ├── accounts/{closing,deleting,export,links,routes,purge}.py                         # new
│   ├── mail/{base,pretend,smtp,messages,sending}.py                                     # new
│   ├── health/{signs,status}.py                                                         # new
│   ├── trust/{contact,line,pages,reports,terms}.py                                      # new
│   ├── usage/{limits,routes}.py                                                         # new
│   ├── operator/{proof,routes,private,command}.py                                       # new
│   ├── core/{config,database,events}.py, auth/, jobs/{queue,kinds,worker}.py
│   ├── deployments/{service,gateway}.py, commerce/retention.py
│   └── previews/pages.py                                                                # adds the line
└── tests/{integration,security,unit}/
apps/workspace/src/
├── app/{account,forgot,link,privacy,terms,contact,operator}/                            # new
├── app/{sign-in,register}/, app/workspaces/[id]/deploy/
├── texts/{en,so}.ts, texts/legal/                                                       # new
└── lib/language.ts, components/{LanguageSwitch,LegalLinks,Use}.tsx                      # new
infra/server/{backup.sh,compose.yaml,make_settings.py,README.md}, infra/watch/watch.py
tests/e2e/{account,closing,trust,operator}.spec.ts                                       # new
```

**Structure Decision**: Everything stays in the existing programs. Only the watcher is new, and it runs somewhere else.

## Complexity Tracking

No violations. The list `closed_for` instead of one more state is needed because two people can close the same store for different reasons.
