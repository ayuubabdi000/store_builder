# Implementation Plan: I Already Sell

**Branch**: `012-already-selling` (work in `main`) | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/012-already-selling/spec.md`

## Summary

One question on the front page leads to today's way, or to four short steps for owners who sell already. New are own photos and logos, drafts made from photos, suggestions by an AI that can see, a brand and a shop arranged by fixed rules, and three looks. Products, tables, payment, checks, and publishing are reused. The facts are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13, TypeScript with Next.js 16, as today

**Primary Dependencies**: only existing ones (FastAPI, Pillow, httpx, PyMongo). **No new package, program, or outside service.**

**Storage**: MongoDB, 1 new collection and some new fields ([data-model.md](data-model.md)), migration `0044_own_things.py`

**Testing**: pytest with drawn photos and a pretend AI. No network. No browser tests here, as the owner decided. GitHub runs them.

**Target Platform**: the owner's server with Docker, and phones for the owners

**Project Type**: web application

**Performance Goals**: 10 photos of 4 MB are drafts within 60 seconds on a connection of 10 Mbit/s (proposed target, not measured)

**Constraints**: Cloudflare's free plan only; one photo is opened at a time; at most 200 pictures for each store; the whole way works with the AI switched off

**Scale/Scope**: about 400 photos a day for all stores together get suggestions (estimate), and fewer when pictures are made on the same day

## Constitution Check

| Principle | Before | After the design |
|-----------|--------|------------------|
| I. Own backend | Pass | Nothing comes from another shop system |
| II. AI only in the frontend sandbox | Pass | Looks are part of the shared storefront, written by us, and not by the AI |
| III. Untrusted until validated | Pass | Every photo is drawn again. Every suggestion is checked by code, and then approved by the owner. |
| IV. Isolation | Pass | Drafts belong to one store, through the shared data layer. New tests with two owners, a helper, and a shopper. |
| V. Deterministic | Pass | Colors, brand, arrangement, and prices are code. The AI only describes a photo. It is the present Product agent, behind a replaceable interface. |
| VI. Specification first | Pass | **The owner approves plan and tasks before code** |
| VII. People's data | Pass | Photos go only to a service that does not learn from them, after the owner's yes. Drafts are in the download, and deleted with the store. `docs/personal-data.md` gets a line. |
| VIII. Paid before provisioned | Not touched | |

No exception is needed.

## How It Fits Together

```text
front page ─▶ "I have an idea" ─▶ today's way, unchanged
     │
     └─▶ "I already sell"
            │
   1. business ─▶ brief + contact + brand by rules (+ logo, its colors)
   2. products ─▶ photo ─▶ drawn again ─▶ draft ─┬─▶ AI suggests, if wanted ─┐
            │                                    └─▶ owner types ◀───────────┘
            │                     complete ─▶ today's products ─▶ today's approval
            └─▶ table, or by hand, as today
   3. how you sell ─▶ today's records for payment and delivery, or later
   4. look ─▶ arranged by rules ─▶ today's checks ─▶ preview ─▶ publish
```

## Project Structure

### Documentation (this feature)

```text
specs/012-already-selling/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, preview.html
├── contracts/api.md
├── checklists/requirements.md
└── tasks.md, TRACKER.md        # the next step
```

### Source Code (repository root)

```text
apps/api/
├── migrations/0044_own_things.py
└── src/store_builder/
    ├── own/                       # the only new folder
    │   ├── routes.py              # the way, the business, the look
    │   ├── drafts.py              # photo drafts
    │   ├── photos.py              # taking in photos and logos
    │   ├── colors.py              # colors of a logo, readable ones, the plate. Only calculates.
    │   ├── branding.py            # a brand by rules. Only calculates.
    │   ├── arranging.py           # a shop by rules. Only calculates.
    │   └── suggesting.py          # the job for the AI
    ├── models_gateway/seeing.py   # the interface, and its three kinds
    ├── agents/product.py          # what is asked about a photo, and how the answer is checked
    ├── images/{files,storage,routes,jobs}.py        # logo, own photos
    ├── commerce/{products,provisioning,store_config}.py   # currency, rules in place of AI, logo and look
    ├── marketplace/{routes,jobs}.py                 # searching without a plan in an own store
    ├── workspaces/{routes,service,steps,allowed}.py
    ├── credits/{prices,costs}.py, jobs/registry.py, accounts/export.py
    └── core/{config,database}.py
apps/workspace/src/
├── app/page.tsx, app/workspaces/page.tsx            # the question
├── app/workspaces/[id]/own/{business,products,selling,look}/
├── app/workspaces/[id]/{brand,products,images}/     # logo and own photos for everybody
└── components/{Question,AddPhotos}.tsx, lib/{steps,unsaved}.ts
storefront/
├── config.schema.json
└── src/{lib/config.ts, app/layout.tsx, components/Header.tsx, styles/globals.css}
```

**Structure Decision**: one new folder `own/` in the present program. The worker gets two more kinds of work.

## Order, and What Is Useful When

1. **Own photos for everybody** (US5), with the checks for photos. Useful at once for every store, and the base for the rest.
2. **Name, logo, and colors** (US3).
3. **Photo drafts, without AI** (US2).
4. **Look and store by rules** (US4).
5. **The question** (US1). Only now can visitors find the short way, so nobody meets a half-finished one.
6. **Suggestions from photos** (US2). Last, because everything works without them, and because they need a real try first.

Each step can go to GitHub by itself. US5 has priority 2 in the specification, but comes first because the others are built on it.

## Testing

Tests first. New words for owners go into `texts/en.ts` and `texts/so.ts`, and the Somali ones into the list for the Somali speaker (FR-1130). Each guard is removed once, to see that a test fails: the owner's word for photos, their yes for the AI, "typed words win", "the AI never writes a price", drafts closed for shoppers, the store filter, and "only what arrived is charged". Stores from before are compared before and after: their settings must be the same, letter by letter.

## Risks

| Risk | What we do |
|------|------------|
| The AI names goods badly | The real try decides before it is switched on. Until then, owners type. |
| The free amount of a day is used up | The page says so, charges nothing, and the owner types or waits |
| A photo without rights, or of a person | The owner's word, today's rules for forbidden goods, and today's way to report a store. Code can't see who owns a photo. |
| The disk fills up | 200 pictures and 300 uploads a day for each store, as limits |
| An older storefront refuses new settings | Empty ones are left out, and a test builds an old store |

## Complexity Tracking

| Added | Why | Simpler way that was refused |
|-------|-----|------------------------------|
| `photo_drafts` | A photo without a name or price is no product yet | Products without a price: every sum and page would have to know about them |
| A shop arranged by rules | Without a paid plan there is no AI, and the way must still work (SC-1105) | Asking the AI, as today: it needs a business plan, credits, and time |
| `models_gateway/seeing.py` | The text service can't see photos, and learns from what it gets | One adapter for both: owners' photos could reach the wrong service by a wrong setting |
