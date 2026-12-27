# Contract: Operator

All addresses are below `/api/v1/operator`. For everybody who is not the operator, also signed out: **404**, the same as for an unknown address. For the
operator without a second proof: 403 `proof_needed`, which only the operator can ever see.

| Request | Answer |
|---------|--------|
| `POST /proof` with `code` | 204. Six digits, each code once, 5 tries in 15 minutes. It lasts 30 minutes without use. |
| `GET /overview` | Numbers: accounts, stores, online, work today, failures today, new reports, and the state of each part |
| `GET /accounts?page=1`, `POST /accounts/search` | 25 for each page: address, created, confirmed, stores, use, blocked, being deleted |
| `GET /accounts/{id}` | The same, with its stores (address, state, dates), its last work (kind, state, times), and problems (codes) |
| `POST /accounts/{id}/block` with `reason`, `DELETE /accounts/{id}/block` | 204 |
| `POST /stores/{id}/block` with `reason`, `DELETE /stores/{id}/block` | 204 |
| `PUT /accounts/{id}/limits` | Own numbers for this person |
| `GET /reports?state=new`, `POST /reports/{id}` with `kept` or `blocked`, and `note` | Reports for the same store stand together with a number |
| `POST /stores/{id}/grant` with `reason` | 201 with `expires_at` |
| `GET /stores/{id}/private` | Brief, texts, unpublished pictures, and orders, only to read. 403 `reason_needed` without a valid grant. |
| `POST /invitations` with `email` | The link, shown once |
| `POST /accounts/{id}/link` with `kind` | A confirming or password link, shown once |
| `GET` and `PUT /settings` | Sign-up and the normal limits. `open` without a working email service: 409 `mail_needed`. `closed_itself`: more than 200 people signed up within an hour. Saving `sign_up` ends that alarm. |
| `GET /log?page=1` | What was done. There is no address to change or delete it. |
| `GET` and `POST /leaks` | The record of leaks |

Lists never contain the name of a business, a text, a shopper, or a store's private address. The public address of a published store is allowed.

**Before Release 5** these things work as commands on the server, and are recorded the same way:

```text
python -m store_builder.operator.command invite somebody@example.com
python -m store_builder.operator.command link somebody@example.com password
python -m store_builder.operator.command link somebody@example.com confirm
python -m store_builder.operator.command address old@example.com new@example.com
```
