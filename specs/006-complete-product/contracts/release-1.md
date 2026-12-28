# Contract: Release 1

Errors have the form of all others: `code`, what happened, and what to do next.

## Rules

| Address | What it does | Answers |
|---------|--------------|---------|
| `GET /rules` (public) | Names and texts of all rules that are on, with the date of the last change | |
| `POST /workspaces/{id}/brief/submit` | As today | 409 `forbidden` with `rule` and `review_id`, if a clear word is found |
| `POST /workspaces/{id}/reviews/{review}/objection` | `text`, 3 to 500 letters. Once. | 409 `already_objected` |
| `GET /workspaces/{id}/reviews` | The owner's own: rule, subject, state, answer | |
| `POST /workspaces/{id}/deployments` | As today | 409 `review_needed` while a question waits, and 409 `forbidden` after a no |
| `GET /workspaces/{id}/products` | Each product also has `held`, yes or no. The rule is in the list of reviews. | |

A held product answers 404 to shoppers, cannot be put into a cart, and is named "not available" in a cart that has it already.

## Operator

| Address | What it does | Answers |
|---------|--------------|---------|
| `GET /operator/rules`, `PUT /operator/rules/{id}`, `POST /operator/rules` | All rules with their words. Changing needs `revision`. | 409 `rule_changed` |
| `POST /operator/rules/try` | `text`: what each rule would find in it. Saves nothing. | |
| `GET /operator/reviews` | Waiting questions, the oldest first | |
| `POST /operator/reviews/{id}` | `allowed` or `refused` with `answer` | 409 `decided_already` |
| `POST /operator/accounts/{id}/second-step/remove` | `reason` | 409 `not_on` |

## Photos

| Address | What it does |
|---------|--------------|
| `GET /images/{id}?w=160`, `400`, `800`, `1200`, or `full` | At a published store's own address, answered by Store Builder. Without `w`: 800 for a product, and 1200 for the big pictures of a store. Never larger than the picture itself. Anything else: 404. May be kept for a day, and the address never changes its picture. |

Only kept pictures of this open store, as today. In a preview, the owner's own store program answers as before.

## Signing in

| Address | What it does | Answers |
|---------|--------------|---------|
| `POST /auth/sign-in` | As today. With a second step: 202 with `ticket`, and **no session** | |
| `POST /auth/second` | `ticket` and `code` (6 digits, or a spare code) | 401 `wrong_code`, 429 after 5 tries in 15 minutes. The ticket ends after 5 minutes. |
| `POST /account/second-step` | Password. Gives the key and the link for the app. Nothing is on yet. | 409 `already_on`, 409 `not_offered` |
| `POST /account/second-step/confirm` | A code from the app. Now it is on. Gives 8 spare codes, once. | 401 `wrong_code` |
| `POST /account/second-step/spare` | Password and code. New spare codes, and the old ones end. | |
| `DELETE /account/second-step` | Password and code | |
| `GET /account/sessions`, `DELETE /account/sessions/{id}` | Where somebody is signed in. This device is marked. | |

Switching it on or off, new spare codes, and the operator's removal send a message to the owner, if there is an email service.
