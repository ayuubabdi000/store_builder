---
description: "Tasks for Email With Lettr, and Deleting a Store at Once"
---

# Tasks: Email With Lettr, and Deleting a Store at Once

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/)

**State**: approved by the owner on 2026-12-31. Building.

**Tests**: written first, with a pretend Lettr and invented people. **No task sends a real email**, except T964 and T998 after the owner's yes. Each new test file has a name that no other one has, because the same name twice stops all tests.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `APP` = `apps/workspace/src`, `PAGES` = `APP/app/workspaces/[id]`, `DM` = `data-model.md`, `R` = `research.md`. *After* = depends on. *Then* = what must be true.

## Phase 1: Setup

- [x] T953 Write the migration `apps/api/migrations/0045_mail.py`, which only adds: DM `messages.kind`, `messages.rank`, `messages.once`, `messages.on_store`, `messages.order_id`, `messages.news_id`, `messages.reader_id`, `messages.state`, `messages.unclear_since`, `messages.reports`, `messages.over_at`, DM `links.kind`, `links.on_store`, `links.message_id`, DM `users.email_changed_at`, DM `stores.stock_told`, `stores.news`, and the collections DM `mail_days`, `silent_addresses`, `mail_choices`, `readers`, `newsletters`. Put the last three into `STORE_COLLECTIONS` in `API/core/database.py` and into `API/accounts/export.py` · FR-1237, FR-1241 · *Then*: messages from before get a rank and a day on which they end, and the version before still runs
- [x] T954 [P] Add the settings of contracts/lettr.md to `API/core/config.py`, `infra/server/compose.yaml`, `infra/copy/`, and `README.md`, with tests in `TESTS/unit/test_mail_settings.py` · FR-1206, FR-1222, FR-1234 · *Then*: the key is only in the worker, and a test key stops the real server's start
- [x] T955 [P] Let `TESTS/conftest.py` stop every call to `lettr.com`, and write a pretend Lettr with all answers of R4 in `TESTS/fakes/lettr.py` · FR-1208 · *Then*: a test that calls the real address fails

## Phase 2: Emails really arrive, User Story 1 (P1)

**Goal**: all present emails go out, in the right order, never twice. **Independent test**: sign up, forget the password, and order, with the pretend Lettr.

- [x] T956 [P] [US1] Write tests in `TESTS/unit/test_lettr.py`: the three switches are off in every email, `{{…}}` stays as it is, each answer of R4, and no key, address, or text in a log · FR-1202, FR-1206, FR-1233 · *After* T955
- [x] T957 [P] [US1] Write tests in `TESTS/integration/test_sending.py`: ranks, the reserve, a used-up day, 3 days, 23 hours, a restart in the middle, 1,000 emails with broken connections, and 500 waiting · FR-1203 to FR-1205, FR-1242, SC-1203, SC-1204 · *After* T953, T955
- [x] T958 [US1] Build `API/mail/lettr.py` by contracts/lettr.md, choose it in `API/mail/providers.py`, and give `Letter` in `API/mail/base.py` its number, kind, look, and address for answers · FR-1201, FR-1202 · *After* T956, T954 · *Then*: `smtp` and `pretend` work as before
- [x] T959 [P] [US1] Build `API/mail/kinds.py` with the rank of each kind and whether it can be switched off, and `API/mail/amounts.py`, which only calculates how many may go now, with tests in `TESTS/unit/test_mail_amounts.py` · FR-1203, FR-1204, FR-1228, FR-1238 · *Then*: a kind without a rank fails a test
- [x] T960 [US1] Change the queue in `API/core/database.py` and `API/mail/sending.py`: DM `messages.rank`, `messages.once`, `messages.over_at`, waiting without a failed try, growing pauses, and what Lettr said last in the record `mail` of `server` · FR-1203, FR-1204, FR-1242 · *After* T957, T958, T959 · *Then*: the address is removed as soon as a message is over
- [x] T961 [US1] Protect against double emails by R3 in `API/mail/sending.py` and `API/accounts/links.py`, with DM `links.message_id` and `messages.unclear_since` · FR-1205 · *After* T960 · *Then*: after a broken connection the link in the email that arrived still works
- [x] T962 [US1] Count each email in DM `mail_days.sent`, `mail_days.failed`, `mail_days.unknown`, and add the alarm `mail_setting` to `API/health/status.py` · FR-1207, FR-1222, FR-1241 · *After* T960 · *Then*: a wrong key or domain loses no email
- [x] T963 [P] [US1] Write the steps for the account, the domain, and the key into `infra/server/README.md`, and Lettr with SparkPost into `docs/personal-data.md` and the draft in `APP/texts/legal/index.ts` · FR-1240 · *After* T954
- [x] T964 [US1] **Needs the owner's yes and a test key that the owner enters.** Send 5 emails with it. All go to the owner's own mailbox. Look at them on a phone · R12 · *After* T961

**Checkpoint**: can go online alone. You connect Lettr, and all present emails work.

## Phase 3: An email for each new order, User Story 2 (P1)

**Goal**: no order stays unseen. **Independent test**: a real order brings one email that leads to it.

- [x] T965 [P] [US2] Write tests in `TESTS/integration/test_order_mails.py`: one for each order, helpers, the 11th in an hour, a test order, an order that was canceled before, and no detail of the shopper · FR-1209, FR-1210 · *After* T953
- [x] T966 [US2] Build `API/mail/choices.py` with DM `mail_choices.orders`, `mail_choices.stock`, `mail_choices.week`, which says who gets what · FR-1225 · *After* T953 · *Then*: without a record it is yes, yes, no
- [x] T967 [US2] Build the emails `new_order` and `new_orders` in `API/mail/owners.py`, asked for in the same change as the order in `API/commerce/orders.py`, with words in `API/mail/texts.py` in both languages · FR-1209, FR-1210, FR-1239 · *After* T965, T966, T960 · *Then*: an order that fails brings no email

**Checkpoint**: can go online alone.

## Phase 4: Delete a store at once, User Story 3 (P1)

**Goal**: an owner who is sure needs no 14 days. **Independent test**: ask, open the link, press the last button. A second store is untouched.

- [x] T968 [P] [US3] Write tests in `TESTS/integration/test_deleting_now.py`: each of the five proofs left out once, every reason of FR-1214, a link that is used, old, or replaced, an order that comes in between, a stop in the middle, a second store letter by letter the same, and a restore · FR-1211 to FR-1219, SC-1205 to SC-1207 · *After* T953
- [x] T969 [P] [US3] Write tests in `TESTS/security/test_mail_privacy.py`: another owner, a helper, and a thief who has the password but not the mailbox · FR-1212 to FR-1214 · *After* T953
- [x] T970 [US3] Add the link `delete_store` to `API/accounts/links.py` and `API/auth/routes.py`, with DM `links.on_store`, 60 minutes, and set DM `users.email_changed_at` when the address changes · FR-1213, FR-1214 · *After* T968, T961 · *Then*: looking at the link changes nothing, and shows nothing to others
- [x] T971 [US3] Build `API/accounts/deleting_now.py` by contracts/api.md: whether it is possible, asking, and the last button that checks everything again · FR-1212, FR-1214, FR-1216, FR-1219 · *After* T970, T969 · *Then*: a store that waits its 14 days can be deleted now too
- [x] T972 [US3] Let the worker look every 30 seconds for what is due, in `API/accounts/deleting.py` · FR-1216, SC-1205 · *After* T971
- [x] T973 [US3] Write the emails `delete_store`, `store_gone`, and `gone_for_operator`, which holds only a number, and the command `gone <number>` in `API/operator/command.py`, with a test of a restore on an empty server · FR-1217, FR-1218, SC-1206 · *After* T971
- [x] T974 [US3] Build `PAGES/deploy/DeleteNow.tsx` beside `DeleteStore.tsx`, and the page behind the link in `APP/app/link/LinkWork.tsx`, with what goes, the receipts to download, and the words about backups · FR-1211, FR-1215 · *After* T971 · *Then*: "In 14 days" is chosen already
- [x] T975 [P] [US3] Add the numbers of deleted stores to the steps for a new server in `infra/server/README.md`, and deleting at once to `docs/personal-data.md` and the draft of the privacy page · FR-1215, FR-1217, FR-1240 · *After* T973

**Checkpoint**: can go online alone, after Phase 2.

## Phase 5: Know what did not arrive, User Story 4 (P2)

**Goal**: wrong addresses are noticed. **Independent test**: pretended reports of all kinds reach the right person.

- [x] T976 [P] [US4] Write tests in `TESTS/integration/test_mail_reports.py`: a wrong password, too large, the same report twice, a message that is not ours, an address that does not fit, and every kind · FR-1220, FR-1223 · *After* T953
- [x] T977 [US4] Build `API/mail/reports.py` by contracts/lettr.md, with DM `messages.reports`, `mail_days.arrived`, `mail_days.bounced`, `mail_days.spam` · FR-1220 · *After* T976, T962 · *Then*: a report can never send, delete, or show anything
- [x] T978 [US4] Mark addresses with DM `silent_addresses.reason` and `silent_addresses.since`, send nothing to them, and let the person take the mark away with DM `silent_addresses.asked_again` · FR-1223, FR-1224 · *After* T977 · *Then*: only a fingerprint is kept, and the operator reads what to write to Lettr
- [x] T979 [US4] Tell owners on each page, and at the order "Our email did not arrive. Please call.", in `API/health/status.py`, `API/commerce/order_routes.py`, `APP/components/Frame.tsx`, and `PAGES/orders/`. Close "Now, for good" for such an address · FR-1214, FR-1223 · *After* T978, T971
- [x] T980 [US4] Build `GET /operator/mail` in `API/operator/routes.py` and `APP/app/operator/mail/`, with the alarms `mail_amount` and `mail_silent`, and one email at 80 percent · FR-1221, FR-1222 · *After* T977 · *Then*: no address and no store is in it

**Checkpoint**: can go online alone.

## Phase 6: Emails that look like the store, User Story 6 (P2)

**Goal**: shoppers trust the email. **Independent test**: two stores, two looks, and an answer that reaches the owner.

- [x] T981 [P] [US6] Write tests in `TESTS/unit/test_letter_looks.py`: links, code, and `{{…}}` in names and notes, a light main color, no logo, both languages, and the same content in text and look · FR-1229, FR-1230, FR-1233, SC-1209, SC-1210
- [x] T982 [US6] Build `API/mail/frames.py`, one frame for stores and one for Store Builder, from the same parts as the text · FR-1229, FR-1230, FR-1233 · *After* T981, T958 · *Then*: all present emails use it
- [x] T983 [P] [US6] Give the logo of an open store as PNG in `API/images/routes.py`, with a test that a closed store and another store's logo give nothing · FR-1229 · *After* T981
- [x] T984 [US6] Use it in `API/mail/orders.py`, with the receipt of a paid order from `API/shopping/receipt.py`, the store's name "through Store Builder", and answers to the public contact address · FR-1231, FR-1232 · *After* T982, T983 · *Then*: the sums are those of the page of the receipt

**Checkpoint**: can go online alone.

## Phase 7: Owners choose what they get, User Story 5 (P2)

**Goal**: useful emails, and no more than wanted. **Independent test**: a product runs out, Monday comes, and both can be switched off.

- [x] T985 [P] [US5] Write tests in `TESTS/integration/test_owner_mails.py`: one about stock a day, only what is new, Monday, a quiet week, one that is late, helpers, and the link for leaving · FR-1225 to FR-1228 · *After* T966
- [x] T986 [US5] Build the email `stock` in `API/mail/owners.py`, asked for in `API/commerce/stock.py`, with DM `stores.stock_told` · FR-1226 · *After* T985, T960
- [x] T987 [US5] Build the email `week` in `API/mail/owners.py` from the numbers of `API/commerce/overview.py`, begun by the worker · FR-1227 · *After* T985, T960 · *Then*: it says the same as the dashboard
- [x] T988 [US5] Build `GET`, `PUT /emails` and `POST /mail/stop` in `API/mail/choices.py`, with DM `mail_choices.stop_key`, and the pages `PAGES/emails/` and `APP/app/emails/stop/` · FR-1225, FR-1228 · *After* T986, T987 · *Then*: the link can only switch off, and opening it changes nothing

**Checkpoint**: can go online alone.

## Phase 8: Newsletters, User Story 7 (P3), locked

**Goal**: ready for the day on which the lawyer agrees. **Independent test**: with the lock off in a test, a shopper agrees, confirms, reads, and leaves.

- [x] T989 [P] [US7] Write tests in `TESTS/integration/test_newsletters.py`: the lock, an empty tick, confirming, leaving, 4 in 30 days, half of the day, 2,000 readers, complaints, and two stores · FR-1234 to FR-1238 · *After* T953
- [x] T990 [US7] Build the readers in `API/mail/news.py`, the tick in `API/shopping/forms.py`, and the pages for confirming and leaving in `API/shopping/pages.py`, with DM `readers.email`, `readers.state`, `readers.asked_at`, `readers.agreed_at`, `readers.words`, `readers.stop_key` · FR-1235 to FR-1237, FR-1239 · *After* T989, T982, T977 · *Then*: with the lock on, no page has changed
- [x] T991 [US7] Build writing, looking, and sending in `API/mail/news.py` and `PAGES/newsletters/`, with DM `newsletters.subject`, `newsletters.text`, `newsletters.state`, `newsletters.sent_at` · FR-1234, FR-1236, FR-1238 · *After* T990 · *Then*: the owner reads how many days it takes
- [x] T992 [US7] Let the operator allow and stop a store in `API/operator/routes.py` and `APP/app/operator/`, with DM `stores.news`, and stop by itself at too many complaints · FR-1234, FR-1238 · *After* T991
- [x] T993 [P] [US7] Add newsletters to `docs/personal-data.md` and, in brackets for the lawyer, to the draft of the privacy page · FR-1234, FR-1240 · *After* T990

## Phase 9: Final checks

- [ ] T994 [P] Collect all new texts for the Somali speaker in `docs/somali-texts.md`, from number 879 on · FR-1239 · *After* T991
- [ ] T995 [P] Write `tests/e2e/mail.spec.ts` for a phone: deleting at once, "Your emails", and leaving, and add the new pages to `tests/e2e/accessibility.spec.ts` · SC-1207, SC-1210 · *After* T988, T974 · *Then*: GitHub runs it
- [ ] T996 Remove each guard named in `plan.md` once, in a copy, and see that a test fails · FR-1202, FR-1204, FR-1205, FR-1210, FR-1212, FR-1220, FR-1233, FR-1234 · *After* T992
- [ ] T997 Run all server tests, page tests, types, and style in the background, and look at each new page and each kind of email, in light and dark, at the width of a phone and of a computer · *After* T994, T995, T996
- [ ] T998 **Needs the owner's yes, the proven domain, and the lawyer's answer about Lettr.** 20 real emails to the owner's mailboxes at four services, one to an address that does not exist, and one store deleted at once on the real server · SC-1201, SC-1202, R12 · *After* T997
- [ ] T999 Complete `TRACKER.md`, and say plainly what is not proven · SC-1208 needs five people · *After* T997

## Order

```text
Setup ─▶ US1 arrive ─┬─▶ US2 new orders ─────────────┐
                     ├─▶ US3 delete at once ─▶ US4 ──┼─▶ US6 look ─▶ US5 choose ─▶ US7 news ─▶ Final checks
                     └───────────────────────────────┘
```

**Side by side**: test tasks marked [P], and the guides. T964 can be done as soon as the owner has a test key, while the next phase is built.

**47 tasks**: setup 3, US1 9, US2 3, US3 8, US4 5, US6 4, US5 4, US7 5, final checks 6. Two need the owner's yes. Smallest useful part: Phases 1 and 2. With deleting at once: Phases 1, 2, and 4.
