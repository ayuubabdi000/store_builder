# Contract: Public Pages, Stores, and Status

## Workspace

| Address | What | Languages |
|---------|------|-----------|
| `/privacy`, `/terms`, `/contact` | Legal pages, also signed out. On the real server only texts with the mark `approved`. | Somali, English |
| `/register`, `/sign-in`, `/forgot`, `/link` | Sign-up, sign-in, asking for a link, and using one | Somali, English |
| `/account` | Address, password, language, use, download, deletion, the operator's accesses | Somali, English |
| `/operator` and below | The overview. Not found for everybody else. | English |

Every page ends with Privacy, Terms, Contact, and the choice of language. A translated part names its language for screen readers.

## Published stores

The program that shows stores adds one line to each page, at the top, below "This is a test store":

> Contact · Privacy · Report this store. If you order, the owner of this store sees your name and email address for 30 days.

- It is added only to whole pages with status 200, never to files or parts of pages.
- Its style is locked in the same way as the test notice. The name of its class is on the list of names that an AI change may not use.
- Previews show the same line, without working links.

| Address in the store | What |
|----------------------|------|
| `/-/contact` | The name of the owner, the email address, and a phone or WhatsApp number if there is one, with the sentence that Store Builder takes no part in a sale agreed there |
| `/-/privacy` | What is collected, why, who sees it, how long, and how to have it deleted |
| `/-/report` | A form that works without JavaScript. Reason, text, and an optional email address. 5 from one address in an hour. |

These pages are never answered by the store's own code. Texts from people are shown as plain text. They are in Somali and English. A store that has a page
of its own below `/-/` cannot exist, because `/-/` belongs to us.

**Offline**: every address of the store answers 404 with our own page "This store is closed". It names neither the store nor the reason. Carts and orders
answer 404 too.

## Status

`GET https://api.{domain}/status` answers 200, or 503 when something is wrong:

```json
{ "status": "trouble", "parts": ["worker", "backup"] }
```

`parts` is only shown with the watcher's key in a header. Without it there is only `ok` or `trouble`.

| Part | Trouble when |
|------|--------------|
| `database` | It does not accept changes |
| `worker`, `shops`, `previews` | No sign for 2 minutes |
| `stores` | A published store has not opened for 5 minutes, although the program runs |
| `backup` | No good copy for 26 hours |
| `space` | Less than 15 of 100 free |
| `text`, `pictures`, `search`, `mail` | 5 failures in a row over at least 10 minutes |
| `sign_up` | It closed itself (Release 6) |

The watcher asks every 5 minutes or more often. Two bad answers in a row, or none, make one alarm. Two good ones make one message that it is over.
