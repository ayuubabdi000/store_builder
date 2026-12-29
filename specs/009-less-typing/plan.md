# Implementation Plan: Less Typing, From an Idea to a Live Link

**Branch**: `009-less-typing` (the work goes on in `main`) | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md), approved on 2026-12-28

## Summary

The AI that makes the plan already works out customers, kinds of products, style, country, and prices. It only has to be allowed to begin with one text. So most of this is **removing** questions and passing details on. New are the pictures while a store is made, the PDF, and publishing without forms.

## Technical Context

**Language/Version**: Python 3.13, TypeScript 5, as before

**New packages**: `fpdf2` 2.9.0 (352 KB, LGPL-3.0) for the PDF. It brings `fonttools` 4.69.1 (up to 3 MB, MIT). Approved with the specification. **No new service.**

**Storage**: MongoDB. Only new optional fields, so going back to the version before works.

**Testing**: pytest, Playwright, with pretended AI, pictures, and payments

**Constraints**: The final checks of 008 (T780 to T785) come first. Until the day of credits, publishing stays as it is.

## Constitution Check

| Principle | Result | How |
|-----------|--------|-----|
| II. AI only in the frontend | Pass | No AI gets a new right. It writes more fields of a plan that the owner confirms. |
| III. Nothing untrusted goes live | Pass | Texts and pictures go through the present checks. The owner sees them in the preview before publishing. |
| IV. Isolation | Pass | All details come from the same store, or from the account of its owner |
| V. Deterministic | Pass | Filling in known details, the PDF, and the link are plain code |
| VI. Specification first | Pass | Approved on 2026-12-28 |
| VII. People's data | Pass | Names and numbers are copied only inside one account. Shoppers' page: see decision L7. |

**One rule changes**: FR-301 of 004 (confirm the email before publishing) ends on the day of credits. Real orders keep it.

## Decisions

| No. | Decision | Why, and what else was possible |
|-----|----------|------|
| L1 | Only the description is needed. Country, currency, name, and style wait behind "More details", already filled in. | Removing them completely would take away a choice from those who want it |
| L2 | The plan AI also suggests the name. The brand uses it, and the store in your list gets it. | A separate AI call before the plan would cost more credits |
| L3 | The AI asks only when it cannot say what is sold | Today up to 3 questions. All but this one become suggestions in the plan. |
| L4 | What an owner has changed in a plan is kept in a list. A new plan by the AI puts exactly these back. | Trusting the AI to keep them would sometimes fail |
| L5 | The brand is made before the products, and both next AIs get all of it | Side by side is faster by about 15 seconds, but then products cannot follow the tone |
| L6 | Pictures are a step of making the store: main picture, and one for each product without one. No banner. They are in use at once. | Making them on the page "Pictures" as today needs one press for each to keep it |
| L7 | Publishing writes the contact by itself: the store's name, and the account's email address. The owner sees it before pressing. | An empty contact page would leave shoppers without anybody |
| L8 | The price of a store is 12, and 1 for each picture. **A picture that fails gives its credit back**, also if the store succeeds. | Until now, all or nothing came back. For 9 pictures that would be unfair. |
| L9 | A known detail is filled in as a suggestion, and saved only when the owner saves the page | Saving it unseen could show a private number to shoppers |

## Where Each Detail Lives

| Detail | Its one place | Filled in from there |
|--------|---------------|----------------------|
| Name of the store | Brand | List of stores, contact, PDF, link |
| Country | Plan | First delivery area |
| Email for shoppers | Contact, which begins with the account's | Order pages |
| Phone | Contact | Number for mobile money |
| Who gets the money | First way to pay | All other ways to pay |

**Never filled in by AI**: phone, account numbers, names of people.

## New Fields

| Where | New |
|-------|-----|
| `briefs` | `country` (text, 1 to 60; missing means Somalia) |
| `briefs.summary.identity` | `name`: suggested, 1 to 80 |
| `briefs.summary` | `kept`: names of fields that the owner has changed |
| `jobs.input` | `pictures`: how many were agreed |

## Risks

| Risk | What we do |
|------|------------|
| One sentence is too little, and plans get worse | 10 different texts are tried with the real AI (T811). If fewer than 9 are fine, we ask for the customers again. |
| Pictures by AI look wrong | A note in the preview, and "Change" beside each one |
| Making a store takes much longer | About 10 to 20 seconds for each picture, *not measured*. Each step is shown, and the page can be closed. |
| 95 free pictures a day are too few | 10 new stores a day use them up. Then stores begin with placeholders, and say when to try again. |
| Somebody publishes with a stranger's email address | Needs a paid plan. You can block the store. |

## Project Structure

```text
apps/api/
├── migrations/0037_less_typing.py
└── src/store_builder/
    ├── agents/          # business (one text, name, country), supervisor (order), product, design (brand)
    ├── commerce/        # brand_pdf.py (new), provisioning.py (pictures), selling_routes.py (filled in)
    ├── credits/, jobs/  # price with pictures, and giving a part back
    └── deployments/, trust/contact.py   # publishing without forms
apps/workspace/src/
├── components/IdeaBox.tsx, StoreLink.tsx (new)
└── app/workspaces/[id]/{brief,generate,brand,preview,selling,deploy}/
```
