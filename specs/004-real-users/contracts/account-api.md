# Contract: Accounts, Closing, and Use

All addresses are below `/api/v1`. As today: whole-number money, problems with a `code`, what happened, and what to do next. "Password" means that the present
password is in the body. 10 tries in 15 minutes are the most, right or wrong.

## Closing and deleting (Release 1)

| Request | Answer |
|---------|--------|
| `POST /workspaces/{id}/offline` | 200 with the state. Also when it is offline already. |
| `POST /workspaces/{id}/online` | 200, or 409 `no_place`, `never_published`, `contact_missing`, `blocked`, `being_deleted`. Publishing another version also opens a store that its owner took offline. |
| `POST /workspaces/{id}/deletion` with `name` and password | 200 with `due_at` |
| `DELETE /workspaces/{id}/deletion` | 200. The store stays offline. |
| `POST /account/deletion` with password, `DELETE /account/deletion` | The same for the account |
| `POST /account/download` with password | A `.zip` file. 429 after 3 in a day. |
| `POST /workspaces/{id}/orders/{number}/forget` | 204. The order stays without name and email address. |

While a store is being deleted, every other change answers 409 `being_deleted`, and nothing new can start.

## Accounts (Release 2)

| Request | Answer |
|---------|--------|
| `POST /auth/register` with `invite`, `email`, `password`, `language` | 201. Without a valid invitation, or an address on the server's own list, always 403 `sign_up_closed`, whatever the address is. While sign-up is open: always an empty 202, and a message has the rest. |
| `POST /auth/forgot` with `email` | Always 202 with the same text |
| `POST /auth/links/look` with `key` | What a link is for: `kind` and `email`. Uses nothing. |
| `POST /auth/links` with `key` and, for `password` and `join`, `password` | 200 with the same. `join` needs the password that was chosen at sign-up (403 `wrong_password`), and signs in. 410 `link_over` when used, old, or unknown. |
| `GET /auth/options` | `mail`: messages can be sent. `by_invitation`: sign-up is closed. `open`: everybody may join. |
| `POST /auth/confirm` | 202. Sends the confirming link again, 3 times in 15 minutes at most. 409 `mail_off` without an email service. |
| `POST /account/password` with password and `new` | 204. All other sessions end. |
| `POST /account/email` with password and `email` | 202, always the same |
| `POST /auth/sign-out-everywhere` | 204 |
| `GET /account` | Email address, confirmed or not, language, terms, use, deletion, and accesses of the operator |
| `PATCH /account` with `language` | 200 |

Publishing without a confirmed address: 409 `not_confirmed`.

`AccountView` never holds a password, a link, or its fingerprint.

## Terms and contact (Release 4)

| Request | Answer |
|---------|--------|
| `POST /account/terms` with `version` and `adult: true` | 204. Until then every change answers 409 `terms_needed`, except download, deletion, and signing out. |
| `GET` and `PUT /workspaces/{id}/contact` | The contact of the store |

## Use (Release 5)

`GET /account` has `use`: for `stores`, `online`, `ai`, `searches`, and `pictures` the numbers `used`, `limit`, and `resets_at`.

A limit that is reached: 409 `limit_reached` with `what` and `resets_at`. Nothing was started.

A blocked account: 403 `blocked` with the reason for every change, except download, deletion, and signing out.
