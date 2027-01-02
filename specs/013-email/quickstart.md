# Quickstart: How to See That It Works

## Without Lettr

`MAIL_PROVIDER=pretend` writes each email into a folder, now also with its look. A pretend Lettr in the tests answers in every way of research R4. **No test may reach the internet**: `tests/conftest.py` already stops `cloudflare.com`, and gets `lettr.com` too.

| Test | Proves |
|------|--------|
| `tests/unit/test_lettr.py` | the three switches are off in every email (SC-1209), every answer of R4, no key or address in a log |
| `tests/unit/test_letter_looks.py` | words of strangers stay words, `{{…}}` stays, text and look say the same (SC-1210) |
| `tests/integration/test_sending.py` | ranks, reserve, 3 days, 23 hours; 1,000 emails with broken connections (SC-1203); 500 waiting (SC-1204) |
| `tests/integration/test_mail_reports.py` | wrong password, twice the same, foreign numbers, marks (FR-1220, FR-1223) |
| `tests/integration/test_order_mails.py` | one for each order, the 11th, helpers, no name of a shopper (FR-1209, FR-1210) |
| `tests/integration/test_owner_mails.py` | stock, week, choices, the link for leaving |
| `tests/integration/test_deleting_now.py` | each proof left out once (SC-1207), every reason of FR-1214, two stores (SC-1205), a restore (SC-1206) |
| `tests/security/test_mail_privacy.py` | two owners, a helper, a shopper, a thief with the password |
| `tests/integration/test_newsletters.py` | off by default, tick, confirm, leave, 4 a month, too many complaints |
| `tests/e2e/mail.spec.ts` | the whole deleting on a phone, and the page "Your emails". Runs on GitHub. |

## With Lettr, only with the owner's yes

1. **Test key** (`lttr_sandbox_…`) on this computer: 5 emails. All go to the owner's own mailbox, whatever address is written. Look at them on a phone, in light and dark.
2. **Real key** on the server: 20 emails to mailboxes of the owner at four services (SC-1201). Then one to an address that does not exist, to see the first real report.
3. Delete an invented store at once, with the real link.
