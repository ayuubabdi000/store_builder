# Implementation Plan: From a Working Store to a Complete Product

**Branch**: `006-complete-product` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

## Summary

The specification has five releases. **This plan and [tasks.md](tasks.md) cover Release 1 in full**: forbidden businesses, fast photos, and a second step when signing in. The other releases
are only sketched at the end. Each gets its own detailed plan when it is its turn, because what is learned before will change it.

Release 1 needs no new package and no new service.

## Technical Context

**Language/Version**: Python 3.13, TypeScript 7

**Primary Dependencies**: the present ones only: FastAPI, Pydantic, PyMongo, Pillow, Next.js 16, React 19

**Storage**: MongoDB with transactions. Three new collections, and new fields on `users`, `sessions`, and `products` ([data-model.md](data-model.md)).

**Testing**: pytest with a real database, Playwright with Chrome and axe, and the measurement `tests/e2e/speed.spec.ts`

**Target Platform**: the owner's server with Dokploy

**Project Type**: web application with an API, a worker, and a program that shows stores

**Performance Goals**: the first photo of a product within 5 seconds at 400 kilobits a second (NFR-504, proposed)

**Constraints**: AI refuses nobody. Stores that are online get faster photos without being published again. Nobody can be locked out for good.

**Scale/Scope**: 6 stores online, 200 pictures each, about 15 rules

## Constitution Check

*Checked before and after the design, with version 1.5.0.*

| Principle | Result | How |
|-----------|--------|-----|
| I. Own commerce backend | Pass | All of it is in Store Builder |
| II. AI only in the frontend | Pass | No agent gets a new tool. The Business Agent may name a rule in its answer, which only asks for a person. |
| III. Checked before use | Pass | A named rule must exist. Everything else in the answer is ignored. |
| IV. Stores are apart | Pass | The operator sees the words that a rule found, and not the whole store. Opening more needs a reason, as today. |
| V. Deterministic | Pass | Refusing is done by fixed words, or by a person |
| VI. Specification first | Pass | Approved on 2026-12-28. Every task names its requirement. |
| VII. People's data | Pass | Sessions get the kind of device, and no internet address. Download and deletion cover it. |
| No payments | Pass | Not touched |
| Change gate: pull requests | **Exception** | As until now |

## The Parts of Release 1

| Part | What it does | Where |
|------|--------------|-------|
| Rules | What is forbidden, with words in English and Somali | `trust/rules.py`, page `/rules`, operator's page "Rules" |
| Check | Looks for the words in briefs, products, and before publishing | `trust/checking.py`, called by `workspaces/briefs.py`, `commerce/products.py`, `deployments/routes.py` |
| Questions for a person | Unclear cases and objections | `trust/reviews.py`, operator's page "To decide" |
| Small photos | Sizes made once and kept | `images/sizes.py`, answered by `deployments/gateway.py` |
| Photos in the store | The browser chooses the size | `storefront/src/components/Picture.tsx` and the gallery |
| Second step | Codes, spare codes, switching off | `auth/second.py`, pages "Your account" and "Sign in" |
| Devices | Where somebody is signed in | `auth/service.py`, page "Your account" |

## How a Brief or a Product Is Checked

```text
words of the owner
   → a clear word of a rule ("handguns")       → refused, with the rule and a way to object
   → a word that can mean two things ("pistol") → goes on, but publishing waits for the operator
   → the Business Agent names a rule            → the same: publishing waits for the operator
   → nothing                                    → goes on
operator says yes → the same words are not asked about again in this store
```

## Project Structure

### Documentation

```text
specs/006-complete-product/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md
├── checklists/requirements.md
└── contracts/release-1.md
```

### Source Code

```text
apps/api/
├── migrations/0023_small_photos.py, and one for each later part
├── src/store_builder/trust/     rules.py checking.py reviews.py
├── src/store_builder/images/    sizes.py
├── src/store_builder/auth/      second.py, and changes in routes.py service.py
└── tests/integration/           test_rules.py test_image_sizes.py test_second_step.py
apps/workspace/src/app/          rules/  operator/rules/  operator/decide/, and changes in sign-in and account
storefront/src/components/       Picture.tsx, and the gallery
```

## The Later Releases, in Short

| Release | Main idea | To find out first |
|---------|-----------|-------------------|
| 2. Selling better | One place calculates every sum: price, discount, code, delivery, tax. Cart, order, and receipt ask it. | How long receipts must be kept |
| 3. Easier work | Counting visits with a number that changes every day. Roles are checked where the workspace is opened. | Certificates for addresses of others, and what a file from a table program looks like |
| 4. Trust | Photos are cleaned like all others. Remembered details stay in a cookie. | Nothing |
| 5. Growing | Stores without a design of their own share one program, and the others sleep while nobody comes | How long waking up takes, and the price of a bigger server |

## Complexity Tracking

| What | Why it is needed | Simpler way, and why not |
|------|------------------|--------------------------|
| Two kinds of words for each rule | "Water pistol" must not be refused, and "handguns" must be | One list. It would refuse honest owners, or let too much through. |
| Sizes made at the first visit instead of when a picture is saved | Works for all present pictures without a long job | Making them when saving. Old pictures would stay slow. |
