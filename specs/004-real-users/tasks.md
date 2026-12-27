# Tasks: Real Store Owners

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Written first, because the project's rules ask for it.

**Numbers** start at T401. `[P]` means that it can be done beside others. Every task belongs to the project owner, `ayuubabdi000`.

**Order**: by release, as in the specification. That is why Story 2 comes before Story 1.

**After every release**: all automatic tests pass, the owner looks at the pages, and decides about sending them to the server.

---

## Phase 1: Foundation

- [x] T401 Build a helper that makes two owners with two stores each, and one record in every collection of the database, in `apps/api/tests/filled.py`. It fails when a collection has no example. · NFR-301
- [ ] T402 [P] Record the answers on services, country, lawyer, and Somali speaker, once they exist, under "Decisions" in `specs/004-real-users/spec.md`. **Needs the owner**, but does not stop Releases 1 to 3. · FR-321

---

## Phase 2: Release 1 - Take offline, download, delete (Story 2)

**Goal**: an owner can leave, and take everything along.

**Independent Test**: publish, take offline, put back, download, delete the account, and search every record for what is left.

- [x] T403 [P] [US2] Write tests for closing and opening, overlapping reasons, orders of a closed store, and two owners who want the last place, in `apps/api/tests/integration/test_closing.py` · FR-308, NFR-305
- [x] T404 [P] [US2] Write tests for deleting with two owners, every collection, changing one's mind, running work, a restart in the middle, the address, and an old backup, in `apps/api/tests/integration/test_deleting.py` · FR-309 to FR-311, FR-313, NFR-301
- [x] T405 [P] [US2] Write tests for the download and for forgetting one shopper in `apps/api/tests/integration/test_export.py` · FR-312, FR-314, NFR-301
- [x] T406 [P] [US2] Write the browser test in `tests/e2e/closing.spec.ts`, and add it to `tests/e2e/published.config.ts` · FR-308, FR-309, FR-312
- [x] T407 [US2] Write the migration for `Store.closed_for` and `deletions` of `data-model.md` in `apps/api/migrations/0013_closing.py` · FR-308, FR-309
- [x] T408 [US2] Ask one shared question "is it open?" in `HostedData`, `PublicData`, and the counting of places in `apps/api/src/store_builder/core/database.py` · FR-308, NFR-305
- [x] T409 [US2] Build "offline" and "online", with taking a place in one transaction, in `apps/api/src/store_builder/accounts/closing.py` · FR-308
- [x] T410 [US2] Build asking for and withdrawing a deletion of a store or account, and refuse all other changes meanwhile, in `apps/api/src/store_builder/accounts/deleting.py` · FR-309, FR-310
- [x] T411 [US2] Let the worker delete what is due, in portions that can be repeated, and keep the fingerprint of the address, in `apps/api/src/store_builder/accounts/deleting.py` and `apps/api/src/store_builder/jobs/worker.py` · FR-309, FR-310, FR-313
- [x] T412 [US2] Delete backups by age, keep the requests while restoring, and delete again afterwards, in `infra/server/backup.sh` and `apps/api/src/store_builder/accounts/purge.py` · FR-311
- [x] T413 [US2] Build the download, one picture at a time, in `apps/api/src/store_builder/accounts/export.py` · FR-312
- [x] T414 [US2] Build forgetting the shopper of one order in `apps/api/src/store_builder/commerce/order_routes.py`, with a button in `apps/workspace/src/app/workspaces/[id]/orders/page.tsx` · FR-314
- [x] T415 [US2] Add "Take offline", "Put it back", and "Delete this store" to `apps/workspace/src/app/workspaces/[id]/deploy/DeployWork.tsx`, and the page "This store is closed" to `apps/api/src/store_builder/deployments/gateway.py` · FR-308, FR-309
- [x] T416 [US2] Build the first form of "Your account" with download and deletion in `apps/workspace/src/app/account/page.tsx`, reached from `apps/workspace/src/components/Menu.tsx` · FR-310, FR-312
- [x] T417 [US2] Update the steps for restoring in `infra/server/README.md` · FR-311
- [ ] T418 [US2] Run all tests, and show the owner the pages · NFR-302, NFR-305

**Checkpoint**: this can go online by itself. Nobody is trapped any more.

---

## Phase 3: Release 2 - A safe account (Story 1)

**Goal**: nobody loses their stores because of a forgotten password.

**Independent Test**: confirm, forget the password, set a new one, and the second browser is signed out.

- [x] T419 [P] [US1] Write tests for links, the same answers for known and unknown addresses, ending sessions, and a changed address, in `apps/api/tests/integration/test_accounts.py` · FR-301 to FR-305, NFR-304
- [x] T420 [P] [US1] Write tests for messages, a mail service that is slow, wrong, or off, and a planted key, in `apps/api/tests/integration/test_mail.py` · FR-306, FR-307, NFR-304, NFR-306
- [x] T421 [P] [US1] Write the browser test in both languages in `tests/e2e/account.spec.ts` · FR-301 to FR-305, FR-339
- [x] T422 [US1] Write the migration for `Account.confirmed_at`, `Account.language`, `links`, `messages`, and `signs` of `data-model.md` in `apps/api/migrations/0014_accounts.py` · FR-301, FR-302
- [x] T423 [US1] Build links that work once in `apps/api/src/store_builder/accounts/links.py` · FR-302, NFR-304
- [x] T424 [P] [US1] Build the exchangeable part for email with `off`, `pretend`, and `smtp` in `apps/api/src/store_builder/mail/` · FR-306, NFR-306
- [x] T425 [US1] Let the worker make the link and send the message in `apps/api/src/store_builder/mail/sending.py`, with settings in `core/config.py`, `infra/server/compose.yaml`, `infra/server/make_settings.py`, and names only in `.env.example` · FR-306, NFR-304
- [x] T426 [US1] Build registering by invitation, "forgot", using a link, and confirming in `apps/api/src/store_builder/auth/routes.py` · FR-301 to FR-303
- [x] T427 [US1] Build changing password and address, and signing out everywhere, in `apps/api/src/store_builder/accounts/routes.py`, and refuse publishing without a confirmed address in `apps/api/src/store_builder/deployments/service.py` · FR-301, FR-304, FR-305
- [x] T428 [US1] Build the commands for an invitation and a link, with a record, in `apps/api/src/store_builder/operator/command.py` · FR-307
- [x] T429 [US1] Build the choice of language in `apps/workspace/src/lib/language.ts` and `apps/workspace/src/components/LanguageSwitch.tsx`, the texts in `apps/workspace/src/texts/{en,so}.ts`, and a check that none is missing. Somali stays off until T455. · FR-339
- [x] T430 [US1] Build or change `sign-in`, `register`, `forgot`, `link`, and `account` in `apps/workspace/src/app/`. The page to register says before the first field that shoppers cannot pay. · FR-301 to FR-305, FR-338, FR-339
- [ ] T431 [US1] Run all tests, and show the owner the pages · NFR-302

**Checkpoint**: works without an email service, with links handed over personally.

---

## Phase 4: Release 3 - It keeps running (Story 3)

**Goal**: the operator knows before the customers do.

**Independent Test**: stop each part, one alarm each, and one message when it runs again.

- [x] T432 [P] [US3] Write tests for each kind of trouble, and for planted private words, in `apps/api/tests/integration/test_status.py` · FR-315, FR-317, FR-318
- [x] T433 [P] [US3] Write tests for the watcher with a pretend receiver: no answer, two in a row, one alarm, over again, in `apps/api/tests/unit/test_watch.py` · FR-316 to FR-318
- [x] T434 [US3] Leave signs of life from the worker, stores, and previews, and count failures of outside services, in `apps/api/src/store_builder/health/signs.py` · FR-315, FR-317
- [x] T435 [US3] Build `/status` as in `contracts/public-pages.md` in `apps/api/src/store_builder/health/status.py`, and open its address in `infra/server/compose.yaml` · FR-315, FR-317, FR-318
- [x] T436 [US3] Let the backup write the time of its last good copy in `infra/server/backup.sh` and `infra/server/compose.yaml` · FR-317
- [ ] T437 [US3] Build the watcher in `infra/watch/watch.py`, and propose its first place in `.github/workflows/watch.yml`. **Needs the owner's yes** before it is switched on. · FR-316
- [x] T438 [US3] Say it to owners in plain words when an outside service does not answer, in `apps/workspace/src/components/Notice.tsx` · NFR-306
- [x] T439 [US3] Restore a backup on an empty server with the steps of `infra/server/README.md` only, correct the steps, and record the time in `docs/measurements.md` · FR-319
- [x] T440 [US3] Run all tests, stop each part on the development computer, and show the owner an alarm · FR-315, FR-316

**Checkpoint**: you hear of problems first.

---

## Phase 5: Release 4 - Trust (Story 4)

**Goal**: everybody can see who is behind Store Builder and each store, and can report a store.

**Independent Test**: as a shopper, find the owner's name and the report in three presses.

- [x] T441 [US4] **First of all**: try the added line on a published store with its own design, on a phone, while moving between pages, and look for errors. Write the result into `specs/004-real-users/research.md`. If it does not hold, stop and ask the owner about the fallback. · FR-324, NFR-305
- [x] T442 [P] [US4] Write tests for terms, legal texts without approval, contact, and the 30 days, in `apps/api/tests/integration/test_trust.py` · FR-320 to FR-323, FR-340
- [x] T443 [P] [US4] Write tests for reports, many reports, and planted code in texts, in `apps/api/tests/integration/test_reports.py` · FR-326
- [x] T444 [P] [US4] Write tests with AI changes that try to hide the line in `apps/api/tests/security/test_store_line.py` · FR-324, FR-325, NFR-307
- [x] T445 [P] [US4] Write the browser test in `tests/e2e/trust.spec.ts`, and add it to `tests/e2e/published.config.ts` · FR-320, FR-323 to FR-326
- [x] T446 [US4] Write the migration for `Store.contact`, `Store.contact_due`, `Account.terms`, `reports`, and `leaks` of `data-model.md` in `apps/api/migrations/0015_contact.py` · FR-322, FR-323, FR-326, FR-327
- [x] T447 [P] [US4] Write the list of all personal data, reasons, times, services, and countries in `docs/personal-data.md`, checked against the code · FR-321
- [x] T448 [US4] Build the legal pages with version and approval in `apps/workspace/src/app/{privacy,terms,contact}/page.tsx`, `apps/workspace/src/texts/legal/`, and `apps/workspace/src/components/LegalLinks.tsx`, with drafts that say "draft" · FR-320, FR-321, FR-339
- [x] T449 [US4] Build agreeing to the terms and being 18 in `apps/api/src/store_builder/trust/terms.py` and the pages `register` and `account` · FR-322
- [x] T450 [US4] Build the contact with its form, the condition for publishing, and the 30 days for stores that are online, in `apps/api/src/store_builder/trust/contact.py` and `apps/workspace/src/app/workspaces/[id]/deploy/DeployWork.tsx` · FR-323, FR-340
- [x] T451 [US4] Add the locked line in `apps/api/src/store_builder/trust/line.py` and `apps/api/src/store_builder/previews/pages.py`, and forbid its name in `apps/api/src/store_builder/sandbox/code_policy.py` · FR-324, FR-325, NFR-307
- [x] T452 [US4] Build the three pages of a store in `apps/api/src/store_builder/trust/pages.py`, answered by `apps/api/src/store_builder/deployments/gateway.py` · FR-323 to FR-325, FR-339, FR-340
- [x] T453 [US4] Build reports, with a command to read them until the overview exists, in `apps/api/src/store_builder/trust/reports.py` · FR-326
- [x] T454 [P] [US4] Write the plan for a leak in `docs/leak-plan.md`, build the command that lists affected people, and practice it once · FR-327
- [ ] T455 [US4] Get the legal texts approved by a lawyer and the Somali texts by a Somali speaker, and then set their marks in `apps/workspace/src/texts/`. **Needs the owner.** · FR-320, FR-321, FR-339
- [x] T456 [US4] Run all tests, open every store that is online, and show the owner the pages · NFR-302, NFR-305

**Checkpoint**: more testers can be invited.

---

## Phase 6: Release 5, first half - Fair use (Story 5)

**Goal**: nobody can use up what belongs to others.

**Independent Test**: small limits, and 20 requests at the same moment.

- [x] T457 [P] [US5] Write tests for taking, giving back once, failures, a month's end, and 20 requests at once, in `apps/api/tests/integration/test_usage.py` · FR-328 to FR-330
- [x] T458 [US5] Write the migration for `usage`, `Account.limits`, and `reserved` and `settled` of jobs from `data-model.md` in `apps/api/migrations/0016_usage.py` · FR-328
- [x] T459 [US5] Build the limits in `apps/api/src/store_builder/usage/limits.py`, and use them where jobs start and end in `apps/api/src/store_builder/jobs/queue.py` · FR-328, FR-330
- [x] T460 [US5] Say for each kind of job what it may need in `apps/api/src/store_builder/jobs/kinds.py` and `registry.py`, and limit new stores in `apps/api/src/store_builder/workspaces/service.py` · FR-328
- [x] T461 [US5] Show use, the note from 80 of 100, and the page for a reached limit with `apps/workspace/src/components/Use.tsx` · FR-329
- [x] T462 [US5] Run all tests, and show the owner the pages · FR-329, NFR-302

---

## Phase 7: Release 5, second half - The operator's overview (Story 6)

**Goal**: see everything that matters, and nothing that is private.

**Independent Test**: a normal owner finds nothing there. Block and lift a store and an account.

- [x] T463 [P] [US6] Write tests for the second proof, blocking, the record, and the answer 404 at every address, in `apps/api/tests/integration/test_operator.py` · FR-331, FR-332, FR-334
- [x] T464 [P] [US6] Plant private words in every store collection, and look for them in all answers without a grant, in `apps/api/tests/security/test_operator_privacy.py` · FR-333, NFR-301
- [x] T465 [P] [US6] Write the browser test in `tests/e2e/operator.spec.ts` · FR-331 to FR-333
- [x] T466 [US6] Write the migration for `settings`, `grants`, `operator_log`, `proofs`, and `Account.blocked` of `data-model.md` in `apps/api/migrations/0017_operator.py` · FR-331 to FR-334
- [x] T467 [US6] Build `OperatorData`, which names each field that it may return, in `apps/api/src/store_builder/core/database.py` · FR-331, FR-333
- [x] T468 [US6] Build the second proof in `apps/api/src/store_builder/operator/proof.py`, with the secret made by `infra/server/make_settings.py` · FR-331, NFR-304
- [x] T469 [US6] Build accounts, search, blocking, reports, limits, leaks, and the record as in `contracts/operator-api.md` in `apps/api/src/store_builder/operator/routes.py` · FR-326, FR-327, FR-331, FR-332, FR-334
- [x] T470 [US6] Build opening private content with a reason in `apps/api/src/store_builder/operator/private.py`, and show it to the owner in `apps/workspace/src/app/account/page.tsx` · FR-333
- [x] T471 [US6] Build the pages in `apps/workspace/src/app/operator/`, and what a blocked person sees · FR-331, FR-332
- [x] T472 [US6] Move invitations and links from the command to the overview in `apps/api/src/store_builder/operator/routes.py` · FR-307, FR-335
- [x] T473 [US6] Run all tests, and show the owner the pages · NFR-302
- [ ] T474 [US6] Go through "Before the first real owner" in `specs/004-real-users/spec.md`, and record each point in `docs/acceptance.md`. **Needs the owner.** · SC-309

**Checkpoint**: the first real owners, by invitation, if every point of T474 is done.

---

## Phase 8: Release 6 - Open sign-up (Story 7)

**Goal**: everybody can come, and fakes cost nothing.

**Independent Test**: accounts made by a program and by hand, also many from one address.

- [x] T475 [P] [US7] Write tests for closed and open, 50 people behind one address, 1,000 fakes, and closing by itself, in `apps/api/tests/integration/test_sign_up.py` · FR-335 to FR-337, FR-303
- [x] T476 [US7] Build the switch and the open sign-up in `apps/api/src/store_builder/auth/routes.py` and `apps/api/src/store_builder/operator/routes.py` · FR-303, FR-335
- [x] T477 [US7] Refuse everything before confirming, delete such accounts after 7 days, and close at 200 an hour, in `apps/api/src/store_builder/accounts/routes.py` and `apps/api/src/store_builder/accounts/deleting.py` · FR-336, FR-337
- [x] T478 [US7] Change `apps/workspace/src/app/register/page.tsx` for closed and open, and try it with a keyboard only · FR-335, FR-337, FR-338
- [ ] T479 [US7] Go through "Before open sign-up" in `specs/004-real-users/spec.md`. **Needs the owner.** The switch stays closed until then. · FR-335
- [ ] T480 [US7] Run all tests, and show the owner the page · NFR-302

---

## Phase 9: Final checks

- [ ] T481 [P] Add every new route to `apps/api/tests/security/test_store_isolation.py`, and every new key to `apps/api/tests/security/test_secret_leaks.py` · NFR-301, NFR-304
- [ ] T482 [P] Add all new pages in both languages to `tests/e2e/accessibility.spec.ts` · NFR-302
- [ ] T483 [P] Measure the new pages at 400 kilobits a second, and record it in `docs/measurements.md` · NFR-303
- [ ] T484 Switch off email, alarm, AI, and picture services one after another, and confirm that agents and sandbox got nothing new, with `quickstart.md` · NFR-306, NFR-307
- [ ] T485 Update `docs/production-ready.md`, `docs/acceptance.md`, `SCREENS.md`, and `PHASES.md` · FR-320
- [ ] T486 Go through `quickstart.md` on the real server and on a real phone. **Needs the owner.** · FR-315, FR-319

T481 and T482 are also done in part after each release, for what is new in it.

---

## Order

```text
Foundation → Release 1 → Release 2 → Release 3 → Release 4 → Release 5 → Release 6 → Final checks
```

- Release 1 needs only T401. It works without email, a lawyer, or money.
- Release 3 needs the migration of Release 2 for the signs of life. Otherwise it stands alone.
- Release 4 needs the languages of Release 2. Story 6 needs the reports of Release 4 and the limits of Story 5.
- Release 6 needs everything, and an email service.

**At the same time**: the tests at the beginning of each release, and T424 beside T423. Migrations and `core/database.py` never.

## Smallest Useful Part

Phases 1 and 2 (T401 to T418): owners can take a store offline, take their data, and leave.

## Requirement Coverage

| Requirement | Tasks | Requirement | Tasks |
|-------------|-------|-------------|-------|
| **FR-301** | T419, T421, T422, T426, T427, T430 | **FR-325** | T444, T445, T451, T452 |
| **FR-302** | T419, T421, T422, T423, T426, T430 | **FR-326** | T443, T445, T446, T453, T469 |
| **FR-303** | T419, T421, T426, T430, T475, T476 | **FR-327** | T446, T454, T469 |
| **FR-304** | T419, T421, T427, T430 | **FR-328** | T457, T458, T459, T460 |
| **FR-305** | T419, T421, T427, T430 | **FR-329** | T457, T461, T462 |
| **FR-306** | T420, T424, T425 | **FR-330** | T457, T459 |
| **FR-307** | T420, T428, T472 | **FR-331** | T463, T465, T466, T467, T468, T469, T471 |
| **FR-308** | T403, T406, T407, T408, T409, T415 | **FR-332** | T463, T465, T466, T469, T471 |
| **FR-309** | T404, T406, T407, T410, T411, T415 | **FR-333** | T464, T465, T466, T467, T470 |
| **FR-310** | T404, T410, T411, T416 | **FR-334** | T463, T466, T469 |
| **FR-311** | T404, T412, T417 | **FR-335** | T472, T475, T476, T478, T479 |
| **FR-312** | T405, T406, T413, T416 | **FR-336** | T475, T477 |
| **FR-313** | T404, T411 | **FR-337** | T475, T477, T478 |
| **FR-314** | T405, T414 | **FR-338** | T430, T478 |
| **FR-315** | T432, T434, T435, T440, T486 | **FR-339** | T421, T429, T430, T448, T452, T455 |
| **FR-316** | T433, T437, T440 | **FR-340** | T442, T450, T452 |
| **FR-317** | T432, T433, T434, T435, T436 | **NFR-301** | T401, T404, T405, T464, T481 |
| **FR-318** | T432, T433, T435 | **NFR-302** | T418, T431, T456, T462, T473, T480, T482 |
| **FR-319** | T439, T486 | **NFR-303** | T483 |
| **FR-320** | T442, T445, T448, T455, T485 | **NFR-304** | T419, T420, T423, T425, T468, T481 |
| **FR-321** | T402, T442, T447, T448, T455 | **NFR-305** | T403, T408, T418, T441, T456 |
| **FR-322** | T442, T446, T449 | **NFR-306** | T420, T424, T438, T484 |
| **FR-323** | T442, T445, T446, T450, T452 | **NFR-307** | T444, T451, T484 |
| **FR-324** | T441, T444, T445, T451, T452 |  |  |
