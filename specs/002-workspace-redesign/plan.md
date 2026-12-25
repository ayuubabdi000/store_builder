# Implementation Plan: Workspace Redesign

**Branch**: `002-workspace-redesign` | **Date**: 2026-12-25 | **Spec**: [spec.md](./spec.md)

## Summary

The workspace keeps its pages, its class names, and its behavior. It gets a new list of colors and sizes, new styles, a frame with
a menu around all pages of a store, and a new arrangement of its pages. One new read-only route tells the menu how far a store is.
Nothing in the storefront, the agents, or the database changes.

## Technical Context

**Language/Version**: TypeScript 7.1 with React 19.3 in the workspace, Python 3.13 in the API

**Primary Dependencies**: Next.js 16.5 and FastAPI, as today. **No new package** for either.

**Storage**: None. The choice of light or dark is in a cookie. No migration.

**Testing**: pytest for the new route, Node's own test runner for the color list, Playwright with axe for pages, as today

**Target Platform**: Current versions of Chrome, Edge, Firefox, and Safari, from 360 to 1440 pixels wide

**Project Type**: Web application in an existing repository

**Performance Goals**: 95% of page loads within 3 seconds, as measured on 2026-12-25 (proposed target)

**Constraints**: WCAG 2.2 AA in light and dark, no request to other websites, no change to stores that are already published

**Scale/Scope**: 13 pages and 2 error pages, one stylesheet of about 1,100 lines, 21 browser tests

## Constitution Check

| Principle | Effect of this feature | Result |
|-----------|------------------------|--------|
| I. Store Builder owns the commerce backend | No change | Pass |
| II. Frontend-only AI sandbox | No change. The agents never see the workspace. | Pass |
| III. Generated output is untrusted | The review of a change still shows the summary, the exact changes, the checks, and the preview before the decision. | Pass |
| IV. Store isolation | The new route reads one store through the shared data layer and the existing ownership check. The existing two-owner test covers it by itself, because it calls every route. | Pass |
| V. Deterministic by default | The state of each step is calculated by plain code. | Pass |
| VI. Specification before code | The owner approved this folder on 2026-12-25. Building starts with Story 1, before the five testers. | Pass |

**After the design (Phase 1)**: unchanged. There is no violation to justify.

## How It Is Built

### 1. One list of colors and sizes

`apps/workspace/src/app/tokens.css` holds every value from HOW-IT-FITS.md. Each color has its light and its dark value side by side:

```css
--surface: light-dark(#ffffff, #111721);
```

The browser picks one by `color-scheme`, so there is no second list that can be forgotten. No other stylesheet may contain a color.
A small test enforces this (FR-101).

### 2. Same class names, new styles

`globals.css` is rewritten section by section. The class names stay, because the pages and the browser tests use them. Only new
parts get new names. Story 1 is therefore mostly one file.

### 3. The frame and the menu

- `components/Frame.tsx` draws the menu, the top bar, and the space for the page.
- `app/workspaces/[id]/layout.tsx` puts the frame around every page of a store. A layout stays in place while the owner moves
  between pages, so the menu does not flicker. `app/workspaces/page.tsx` uses the same frame without steps.
- `components/Menu.tsx` runs in the browser. It marks the open step from the address, asks for the state again after each move to
  another page and whenever a job reports something new, and handles the phone version.
- The `Link` elements to the page before ("Your brand", "Your products") stay on phones and computers, because tests and people
  use them.

If the state cannot be read, the menu shows the steps without marks, and the page works (edge case in the spec).

### 4. The state of the steps

`GET /api/v1/workspaces/{id}/steps` answers all marks at once. Without it, the menu would need six requests for each page, and would
repeat the rules in the browser. The rules are in [data-model.md](data-model.md), and the answer in
[contracts/steps-api.md](contracts/steps-api.md). A step that is not possible yet still opens its page, because each page already
says what has to be done first (FR-107).

### 5. Light and dark

The choice is a cookie with the single word `light` or `dark`. The server writes it onto the page before sending it, so there is no
flash. Without a cookie, `color-scheme: light dark` lets the device decide. The preview of a store is a separate page in a frame and
keeps its own colors.

### 6. Fonts and icons

Geist and Inter are downloaded once while building, like today's font, and are then served from the workspace's own address. About
25 icons from Lucide (ISC license) are copied as paths into `components/Icon.tsx`.

## Risks

| Risk | Answer |
|------|--------|
| A page is forgotten in dark mode | The accessibility journey runs on every page in both modes |
| New words slip in | All text differences are listed and checked before each story is finished (FR-104) |
| A new test creates too many accounts for the sign-up limit | New journeys go into the "published" group, which has room |
| Testers see a half-finished design | Each story is complete by itself, and only finished stories are sent to the server |
| The owner does not like it in real use | Story 1 can be judged alone, before any page is rearranged |

## Project Structure

### Documentation (this feature)

```text
specs/002-workspace-redesign/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── steps-api.md
│   └── menu-ui.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
apps/api/
├── src/store_builder/workspaces/steps.py        # new: the state of each step
└── tests/integration/test_steps.py              # new
apps/workspace/
├── src/app/tokens.css                           # new: the only place with colors
├── src/app/globals.css                          # rewritten, same class names
├── src/app/layout.tsx                           # fonts, light or dark
├── src/app/workspaces/[id]/layout.tsx           # new: the frame
├── src/app/**                                   # pages, rearranged
├── src/components/{Frame,Menu,Icon,ThemeSwitch}.tsx   # new
├── src/lib/theme.ts                             # new
└── tests/tokens.test.ts                         # new
tests/e2e/
├── menu.spec.ts                                 # new, in the "published" group
└── accessibility.spec.ts                        # also in dark
```

**Structure Decision**: Everything stays in the two existing programs. `storefront/`, `sandbox/`, the agents, and the migrations are
not touched, and the final check confirms it (FR-116).

## Complexity Tracking

No violations. One addition goes beyond pure styling: the route for the steps. The alternative, six requests on each page and the
same rules written twice, would be slower and could disagree with the API.
