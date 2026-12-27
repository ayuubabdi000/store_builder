# Data Model: Real Store Owners

All migrations can run while the earlier program still works, and can run twice. New fields are optional in the database.

## Store (changed, `0013`)

| Field | Values | Missing means |
|-------|--------|---------------|
| `closed_for` | A list with any of `owner`, `operator`, `deletion`, `contact` | Empty |

**Open** means: `public_access` is true **and** `closed_for` is empty. Only open stores run, show pages, take orders, answer with products, and use one
of the 6 places. A store that is being tested before its first publication is as today.

| Reason | Added by | Removed by |
|--------|----------|------------|
| `owner` | "Take offline" | "Put it back", if a place is free |
| `operator` | A block of the store or its account | Lifting the block |
| `deletion` | "Delete this store" or "Delete my account" | Changing one's mind. `owner` is added, so the store stays offline until it is put back. |
| `contact` | The worker, when `contact_due` has passed | Filling in the contact, if a place is free |

## Deletion (new collection `deletions`, `0013`)

| Field | Values |
|-------|--------|
| `_id` | |
| `kind` | `store`, `account`, `shopper` |
| `subject_id` | The store, the account, or the order |
| `requested_at`, `due_at` | `due_at` is 14 days later. For `shopper` it is the same time. |
| `state` | `waiting` → `finished`, or `waiting` → `withdrawn` |
| `finished_at` | A time, or nothing |
| `address_hash` | Only for a store that was published: the fingerprint of its address |

It holds no name, email address, or text. `finished` entries stay, so that a restored backup can be cleaned, and an address is never given away
again. Only one `waiting` entry can exist for the same subject.

The collection `server` holds two notes: `places`, which everybody changes who wants one of the 6 places, so that only one can count at a
time, and `restored`, which `backup.sh` leaves after restoring a backup.

**What goes with a store**: every collection in `STORE_COLLECTIONS`, `checkpoints` and `checkpoint_writes` of its jobs, reports about it, its workspace, and the store's own
record. **With an account**: all its stores, its sessions, links, messages, use, and the account. Entries in the operator's record stay, with the
account's number only.

## Account (`users`, changed, `0014`)

| Field | Values | Missing means |
|-------|--------|---------------|
| `confirmed_at` | A time, or nothing | The migration sets it for accounts that exist |
| `language` | `en`, `so` | `en` |
| `terms` | A list of `version` and `agreed_at` | Not agreed yet. Asked at the next sign-in (from `0015`). |
| `blocked` | `reason` (1 to 500 characters) and `at` (`0017`) | Not blocked |
| `limits` | Own numbers for some limits (`0016`) | The normal limits |
| `waiting` | `true` from an open sign-up until its first link is used (`0018`). Nobody can sign in, and it is deleted after 7 days. | Not waiting |

## One-time link (new collection `links`, `0014`)

| Field | Values |
|-------|--------|
| `token_hash` | The fingerprint, unique |
| `kind` | `confirm`, `password`, `new_email`, `invite`, `join` (`0018`) |
| `user_id` | The account. Nothing for `invite`. |
| `email` | The address that it is for. A link for confirming stops working when the address changes. |
| `expires_at` | `password` 60 minutes, `confirm`, `new_email`, and `join` 24 hours, `invite` 7 days. The database deletes it afterwards. |
| `used_at` | A time, or nothing. Using it is one change with the condition "not used yet". |

A new link of the same kind ends the earlier ones. A new password ends all sessions and all links of the account.

## Message (new collection `messages`, `0014`)

`email`, `user_id` where it is known, `kind`, `state` (`waiting`, `sent`, `failed`), `tries` (at most 5), `created_at`, `next_at`. Deleted after 3 days. It never holds
a link or a key. The language is the one of the account when it is sent. A message to an address without an account is deleted at
once. Kinds: `confirm`, `password`, `new_email`, `password_changed`, `email_changed`, `deletion_started`, `deletion_withdrawn`, and later
`have_account` and `blocked`.

## Signs of life (new collection `signs`, `0014`)

`_id` is the part (`worker`, `shops`, `previews`), with `at` and `trouble` (a list of names of outside services that keep failing: `text`, `pictures`, `search`, `mail`). The
backup writes the time of its last good copy into a file of its own.

## Contact and reports (`0015`)

| Record | Fields |
|--------|--------|
| Store: `contact` | `name` (2 to 80), `email`, `phone` (nothing, or `+` and 7 to 15 digits), `whatsapp` (yes or no), `updated_at` |
| Store: `contact_due` | For stores that are online at the time of the migration: 30 days later |
| `reports` | `on_store`, `reason` (`fraud`, `forbidden`, `copied`, `harmful`, `personal_data`, `other`), `text` (up to 1,000), `email` (optional), `created_at`, `state` (`new`, `kept`, `blocked`), `decided_at`, `note` |
| `leaks` | `found_at`, `what`. The rest follows with the overview in Release 5. |

Reports are deleted one year after the decision, and the email address of the reporter after 30 days.

## Use (new collection `usage`, `0016`)

One record for each account and month: `ai`, `searches`, `pictures`. Stores are counted when needed.

Searching for a product and adding it take only from the searches, although both also use a little AI.

A job gets `reserved` (`ai`, `searches`, `pictures`) and `settled` (yes or no). Taking is one change with the condition "still fits", in the transaction that starts the
job. Giving back happens once, in the transaction that ends it. It belongs to the month in which the job started.

| End of a job | What counts |
|--------------|-------------|
| Succeeded, or canceled by the owner | One piece of AI work if the AI was asked, and what was really used |
| Failed | Nothing |

## Operator (`0017`)

| Record | Fields |
|--------|--------|
| `settings`, one record | `sign_up` (`closed`, `open`), the normal limits, `updated_at`, `flooded_at` when it closed itself (`0018`) |
| `grants` | `store_id`, `reason` (10 to 500 characters), `created_at`, `expires_at` one hour later |
| `operator_log` (exists since `0014`) | `at`, `action`, `account_id`, `on_store`, `reason`. Only adding is possible in code. |
| `proofs` | The session and `until`. The last code that was used is a note in `server`. |

Actions: `link_made`, `invited`, `blocked`, `unblocked`, `report_decided`, `private_opened`, `limits_changed`, `sign_up_changed`.

## Index

`stores.closed_for`; `deletions` by `state` and `due_at`, and unique for one waiting `subject_id`, and by `address_hash`; `links.token_hash` unique; `messages` by `state` and `created_at`; `reports` by `state`
and `created_at`, and by `store_id`; `usage` by account and month, unique; `operator_log` by `account_id` and `at`.
