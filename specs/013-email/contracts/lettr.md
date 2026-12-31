# Contract: Lettr

## What we send

`POST https://app.lettr.com/api/emails`, with `Authorization: Bearer <key>` and `Idempotency-Key: <number of the message>`. No redirect is followed.

| Field | Value |
|-------|-------|
| `from`, `from_name` | always the address in `MAIL_FROM`. The name is "Store Builder", or "<store> through Store Builder". |
| `to` | exactly one address |
| `reply_to` | the store's public contact address, only for shoppers |
| `subject`, `html`, `text` | `text` always, `html` too |
| `metadata` | `{"message": "<number>"}` and nothing else |
| `tag` | the kind of message |
| `options` | `open_tracking: false`, `click_tracking: false`, `perform_substitutions: false`, `transactional`: false only for newsletters |
| `headers` | `Auto-Submitted: auto-generated`. For newsletters also `List-Id` of the store. |

Answers: research R4. At most 64 KB are read, within 20 seconds. The log gets the number, the kind, and the error's name. Never an address, a text, or the key.

## What we take in

`POST /hooks/lettr`, on the public address of the API like the messages of ChainPayments, with the name `lettr` and the password from `MAIL_REPORTS_PASSWORD`.

| Case | Answer |
|------|--------|
| Lettr is not the service, or no password is set | 404 |
| Wrong or missing password | 401, compared in the same time for every wrong one |
| More than 1 MB | 413 |
| Not a list of events | 400 |
| Everything else, also unknown events and unknown messages | 200 |

A report can only add to the numbers, mark the address of **a message that we sent**, or end a newsletter for its reader. The address comes from the report, and must fit the message by its fingerprint. A report can never send, delete, or show anything.

## Settings

| Setting | For | Rule |
|---------|-----|------|
| `MAIL_PROVIDER=lettr` | API, worker | |
| `LETTR_KEY` | **only the worker** | begins with `lttr_`. On the real server, one that begins with `lttr_sandbox_` stops the start. |
| `MAIL_FROM` | API, worker | an address of the proven domain |
| `MAIL_REPORTS_PASSWORD` | API | at least 32 characters. Without it: no numbers of what arrived. |
| `MAIL_PER_DAY`, `MAIL_PER_MONTH` | API, worker | 100 and 3,000. 0 means without a limit. |
| `NEWSLETTERS` | API, worker | `off` (used if not set) or `on` |

The key at Lettr gets only the permission "Sending Only", and only for this domain.
