# Research: Email With Lettr, and Deleting a Store at Once

All facts about Lettr are from its public documentation, read on 2026-12-31. No account was opened, and no email was sent. What only a real try can show is in R12.

## R1. How emails are sent

- **Decision**: Lettr's API (`POST https://app.lettr.com/api/emails`), as a third kind of `Mail` beside `pretend` and `smtp`, called `lettr`. It uses `httpx`, which we have.
- **Why**: Only the API has a key against double emails, tells how much of the day is left, and takes our number along, which comes back in reports ([send](https://docs.lettr.com/api-reference/emails/send-email.md)). `smtp` stays, so another service can take over without new code (edge case "Lettr is replaced").
- **Refused**: SMTP alone (no protection against double emails). Lettr's Python package (one more package for one call).

## R2. Lettr changes texts unless told not to

- Lettr follows opens and clicks by default, and changes links for that ([tracking](https://docs.lettr.com/learn/sending/tracking.md)). **Every** email says `open_tracking: false` and `click_tracking: false`.
- Lettr replaces `{{…}}` in texts ([language](https://docs.lettr.com/learn/templates/template-language.md)). A product or a note of a shopper that is called `{{…}}` could change an email. **Every** email says `perform_substitutions: false`, and a test sends such a name.
- The three are set in one place that no caller can change.

## R3. Never twice

- **Facts**: With an `Idempotency-Key`, the same key and content within **24 hours** sends nothing again. The same key with another content is refused with `409 idempotency_key_conflict` ([source](https://docs.lettr.com/learn/sending/idempotency.md)).
- **Problem**: Our emails are written at the moment of sending, and each try makes a fresh link. So the second try has another content.
- **Decision**: The key is the number of the message. `idempotency_key_conflict` then means "the first try arrived", and the message counts as sent. A link remembers its message, and a new try no longer ends the links of the same message, so the link in the email that arrived still works. A new request ends them, as today.
- If it is **not known** whether a try arrived, it is repeated only within 23 hours of the first such try. After that, it is given up as "not known", because "never twice" is more important than "surely once".
- A clear refusal, such as a used-up amount, is not such a try, and can be repeated for 3 days.

## R4. What happens after each answer

| Answer | What we do |
|--------|------------|
| 200 | Sent |
| 409 `idempotency_key_conflict` | Sent, by the try before |
| 409 `idempotency_in_progress`, 429 `rate_limit_exceeded`, 503 | Again after `Retry-After` |
| 429 `daily_…`, `hourly_…`, `quota_exceeded` | All wait until the amount begins anew. This is no failed try. |
| 422 | Given up: the address or the text cannot be used. If it names `to`, the address is marked. |
| 400 `unconfigured_domain` or `invalid_domain`, 401, 403 | The setting is wrong. **All** wait, and the operator gets an alarm. Lettr blocks for 15 minutes after 5 wrong keys, so it is tried every 10 minutes only. |
| 500, 502, no answer | Not known. Again after 1, 5, 30 minutes, then each hour (R3). |

Lettr takes 3 requests a second. The worker sends one after another, at most 2 a second.

## R5. The amount of a day

- Free: 100 a day and 3,000 a month, for everybody together, from midnight UTC ([source](https://docs.lettr.com/learn/sending/usage-quotas.md)). New teams have lower limits for a while, and their number is not published.
- **Decision**: Two settings, `MAIL_PER_DAY=100` and `MAIL_PER_MONTH=3000`. We count ourselves. If Lettr's answer says that less is left, the smaller number counts. So the unknown limit for new teams is respected by itself.
- The first rank may use everything. The others stop when only 20 percent is left. Newsletters stop at **half** of the day, so that they never push out an order (FR-1238).
- An email to an address that is on Lettr's own block list counts too. So we do not send to marked addresses at all.

## R6. What arrived

- **Facts**: Lettr sends reports to an address of ours, with a name and password in the request ([authorization](https://docs.lettr.com/learn/webhooks/authorization.md)). There is no signature. They come up to 7 times within 35 hours, and can come twice. Our metadata comes back as `rcpt_meta`.
- **Decision**: One door, `POST /hooks/lettr`, with a password of its own (`MAIL_REPORTS_PASSWORD`, at least 32 characters). Only four kinds are used: `delivery`, `bounce`, `spam_complaint`, and `list_unsubscribe` or `link_unsubscribe` for newsletters. Others are answered with 200 and forgotten.
- Our metadata is only the message's number. Each message notes which reports it has had, so the same one counts once, without a list of all reports.
- Only bounce classes 10 and 30 (no such mailbox), and 25 (blocked at Lettr), mark an address. A full mailbox does not.
- Reports are written to the database before the answer, which takes milliseconds. Lettr waits 30 seconds.

## R7. Addresses that do not work

- **We keep only a fingerprint** of the address, with the day and the reason. That is enough to ask "is this address marked?".
- ⚠️ **Lettr has no function to take an address off its block list.** Only their support does it, by email ([source](https://docs.lettr.com/learn/suppressions/suppressions-page.md)). So for a **corrected** address, everything works by itself. For the **same** address that works again, the owner can take away our mark, but Lettr still blocks it. The operator then sees "Write to support@lettr.com", with the reason. FR-1224 is changed accordingly.

## R8. Deleting at once, and backups

- **Facts from our code**: A restore on the **same** server lays the list of deletions aside and puts it back (`keep_deletions` in `infra/server/backup.sh`). So deleted stores stay deleted there, also with the new way. Nothing needs to change.
- **The gap**: If the whole server is lost, the list of the last days is lost too. After 14 days of waiting, nearly every backup already holds the request. A store that is deleted at once is in no older backup's list.
- **Decision**: For each store that is deleted at once, the **operator** gets an email with only its number and the day. After a restore on a new server, the operator enters the numbers from emails that are newer than the backup: `python -m store_builder.operator.command gone <number>`. The mailbox is outside the server, so no new storage is needed. The steps go into the server's guide and its yearly practice.
- **Refused**: A list in a file on the server (lost with it). A second service for storage (costs money, and a new contract).

## R9. How the deleting itself runs

- `LeavingData.request(..., due=now)` and `delete_due` exist, delete everything of a store, and can continue after a stop. The new way only makes them due at once. If the store waits already, its day is moved to now.
- Today the worker looks once an hour. It will look every 30 seconds, with one small question to the database that has an index.
- The link is a new kind, `delete_store`, with the store's number. It is separate for each store: asking for one store does not end the link of another.
- Pressing the last button checks everything **again**: the owner, open orders, reports, blocks, and the address. An hour can pass in between.

## R10. Emails with a look

- One frame, written by us with tables and styles inside the tags, because email programs do not read style sheets. Every word is made safe. No script, no form, no font from outside.
- Colors: the brand's, with the present rule for readable words.
- **The logo is kept as WebP, which some email programs cannot show.** A public address gives the logo of a published store as PNG, at most 400 pixels wide, made when it is asked for and kept in the browser.
- Owners' emails have Store Builder's own plain frame. All emails have a text version, which is made from the same parts, so both always say the same.

## R11. New emails for owners

- **New order**: written into the queue in the same all-or-nothing change as the order, one message for each person who wants it. It holds only numbers of records. The text is made at sending.
- From the 11th in an hour, one message for the hour is kept instead, and goes out when the hour is over.
- **Stock**: looked at when an order takes pieces. One message a day for each store and person, found by its name (`stock/<store>/<person>/<day>`), 10 minutes later, so that several changes come together. What was told is remembered, and told again only after it was filled up.
- **Week**: Mondays from 5:00 UTC, which is 8:00 in Mogadishu, by the same names. Left out after Monday has ended.
- "Do not send me this" has a random key of its own for each person and store. It can only switch emails off, so it is no danger if somebody else sees it.

## R12. Not known until a real try

| Question | How it is answered |
|----------|--------------------|
| Do emails land in the inbox, and not among spam? | 20 real emails, with the owner's yes (SC-1201) |
| Does Lettr accept `garaadcommerce.tech`? | The operator adds it. `.tech` loses 20 of 100 points, and an age below one month 40 more. Below 50, a person looks at it ([source](https://docs.lettr.com/learn/domains/approval.md)). |
| Is the number of Lettr's report the one that we sent along? | The first real report. The documentation shows it as `rcpt_meta`. |
| What does the limit for new teams say? | The first real answer |

## R13. Where Lettr keeps data

- Lettr says: hosted in the EU, with an agreement about data protection in its terms ([source](https://lettr.com/pricing)). Emails and events about 10 days, logs of requests 30 days, block list without end ([source](https://docs.lettr.com/knowledge-base/compliance/data-retention.md)).
- Its documentation names **SparkPost** as the service that delivers in the end. The lawyer should know this too.
- Whether the logs of requests hold the text of emails is **not said clearly**. So no email holds a password, a payment number, or a shopper's address.

## R14. Newsletters

- They are sent through the same queue with `transactional: false`, so Lettr adds the button for leaving that Gmail and others ask for, and keeps a list for each store by its `List-Id`. Our own link for leaving is in the text too.
- **Refused**: Lettr's contacts and campaigns. Shoppers' addresses would be kept there without end, and it costs extra above 500 people.
- With the free plan, half a day is 50 emails. A newsletter to 200 people then takes 4 days. The owner is told before sending.
