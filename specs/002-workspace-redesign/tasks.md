# Tasks: Workspace Redesign

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md),
[contracts/](contracts/), [quickstart.md](quickstart.md)

**Tests**: Written first, because the project's rules ask for it.

**Numbers** start at T201, so that a commit never points to a task of the first specification. `[P]` means that it can be done
beside others. Every task belongs to the project owner, `ayuubabdi000`.

**Before any task**: the owner approved this folder on 2026-12-25 (Principle VI of the constitution). Building starts after the
five testers (T101 of the first specification), unless the owner says otherwise.

**After every story**: all automatic tests pass, the list of changed words is checked (FR-104), and the owner looks at the
result before the next story starts.

---

## Phase 1: Setup

- [ ] T201 Save the words of all owner pages as they are today with a small script, `tests/evaluation/page_words.py`, so that later changes can be compared · FR-104
- [ ] T202 [P] Name the maker, the license, and the changes of the design kit in `README.md` · FR-117

---

## Phase 2: Foundation

Everything that all stories need.

- [ ] T203 Write the test that finds colors outside the list and pairs that are hard to read, in light and dark, in `apps/workspace/tests/tokens.test.ts`, and add a `test` script to `apps/workspace/package.json` and to `.github/workflows/ci.yml` · FR-101, NFR-101
- [ ] T204 Create the list of colors, sizes, corners, spaces, and shadows from `HOW-IT-FITS.md`, each color with `light-dark()`, in `apps/workspace/src/app/tokens.css`. Until Story 5, `color-scheme` stays `light`. · FR-101, NFR-105
- [ ] T205 Replace the font with Geist and Inter, downloaded while building, in `apps/workspace/src/app/layout.tsx` · FR-101, NFR-107
- [ ] T206 [P] Add the icons as paths, with the license note of Lucide, in `apps/workspace/src/components/Icon.tsx` · NFR-107

**Checkpoint**: the list exists and is tested. No page looks different yet, except for its font.

---

## Phase 3: User Story 1 - Work in the new look (P1)

**Goal**: every page has the new colors, buttons, fields, cards, and messages, and works as before.

**Independent Test**: the complete journey in the new look, compared with the preview.

- [ ] T207 [US1] Extend `tests/e2e/accessibility.spec.ts`: things to press are at least 44 pixels high, text for reading and in fields at least 16, and everything else at least 13 · NFR-104, NFR-105
- [ ] T208 [US1] Rewrite the base of `apps/workspace/src/app/globals.css`: page, headings, links, focus, buttons, fields, cards, messages, and labels, with the same class names · FR-101, FR-102
- [ ] T209 [US1] Rewrite the rest of `apps/workspace/src/app/globals.css`, page by page, until T203 finds no old color · FR-101, FR-102, NFR-103
- [ ] T210 [P] [US1] Recolor the logo in `apps/workspace/src/components/Logo.tsx` · FR-102
- [ ] T211 [US1] Run all automatic tests, compare the words, and show the owner every page beside `design-preview.html` · FR-103, FR-104, SC-102, SC-103

**Checkpoint**: the new look can go online by itself. **The owner decides here whether they like it in real use.**

---

## Phase 4: User Story 2 - See every step of a store in one menu (P2)

**Goal**: one menu with nine steps on every page of a store, on a computer and on a phone.

**Independent Test**: open a store at each stage, and compare the menu with the rules in `data-model.md`.

- [ ] T212 [P] [US2] Write tests for each rule of `data-model.md` (`Step.id`, `Step.state`, and `Step.count`), for signed-out people, and for another owner, in `apps/api/tests/integration/test_steps.py` · FR-105 to FR-107, FR-109
- [ ] T213 [P] [US2] Write the browser test for the menu in `tests/e2e/menu.spec.ts`, as described in `contracts/menu-ui.md`: each stage, a locked step, another store, a phone, only a keyboard, and a state that cannot be read. Add it to `tests/e2e/published.config.ts`, where the sign-up limit has room. · FR-105 to FR-110, NFR-102
- [ ] T214 [US2] Implement `GET /workspaces/{id}/steps` as in `contracts/steps-api.md`, with `data-model.md` `Step.id`, `Step.state`, and `Step.count`, in `apps/api/src/store_builder/workspaces/steps.py`, and register it in `apps/api/src/store_builder/app.py` · FR-105, FR-106
- [ ] T215 [US2] Add the type of the steps to `apps/workspace/src/lib/api.ts`, and tell the menu about news of a job in `apps/workspace/src/lib/useStoreWork.ts` · FR-106
- [ ] T216 [US2] Build the menu with its steps, marks, counts, stores, and sign-out, and its phone version with `dialog`, in `apps/workspace/src/components/Menu.tsx` · FR-105 to FR-109
- [ ] T217 [US2] Build the frame with the menu and the top bar in `apps/workspace/src/components/Frame.tsx`, and use it in `apps/workspace/src/app/workspaces/[id]/layout.tsx` and `apps/workspace/src/app/workspaces/page.tsx` · FR-105, FR-110
- [ ] T218 [US2] Remove the old top bar from every page below `apps/workspace/src/app/workspaces/`, and keep the links to the page before · FR-103
- [ ] T219 [US2] Update the ways to pages in the existing browser tests in `tests/e2e/` where the menu makes a name appear twice, without changing what they prove, and run all tests · FR-103

**Checkpoint**: every step of a store can be reached from every page.

---

## Phase 5: User Story 3 - Use the pages that gain most (P3)

**Goal**: the pages with a very close match are arranged like the preview.

**Independent Test**: each page with a store that has content, beside the preview.

- [ ] T220 [P] [US3] Accounts: the colored side and the form, in `apps/workspace/src/components/AccountForm.tsx` · FR-111
- [ ] T221 [P] [US3] Your stores: cards with their status, in `apps/workspace/src/app/workspaces/page.tsx` · FR-111
- [ ] T222 [P] [US3] The AI at work: finished, running, and following steps, in `apps/workspace/src/components/Progress.tsx` · FR-111
- [ ] T223 [US3] Products: cards, groups to choose from, and the question about sizes, in `apps/workspace/src/app/workspaces/[id]/products/ProductsWork.tsx`, `ProductCard.tsx`, and `SizeQuestion.tsx`, with the choice of a group added to `tests/e2e/generate.spec.ts` · FR-111, FR-112
- [ ] T224 [P] [US3] Change the look: the large text box and the examples, in `apps/workspace/src/app/workspaces/[id]/edit/EditWork.tsx` · FR-111
- [ ] T225 [P] [US3] Review a change: summary, checks, colored lines, preview, and decisions, in `apps/workspace/src/app/workspaces/[id]/changes/[change]/ReviewWork.tsx` and `Diff.tsx` · FR-111
- [ ] T226 [P] [US3] Test orders: a table on a computer and blocks on a phone, in `apps/workspace/src/app/workspaces/[id]/orders/page.tsx` · FR-111, NFR-103
- [ ] T227 [US3] Run all automatic tests, compare the words, and show the owner these pages beside `design-preview.html` · FR-103, FR-104, SC-102

**Checkpoint**: the most used pages are finished.

---

## Phase 6: User Story 4 - Find the same design on all other pages (P4)

**Goal**: the remaining pages are arranged like the preview.

**Independent Test**: each page beside the preview.

- [ ] T228 [P] [US4] Home, in `apps/workspace/src/app/page.tsx` and `apps/workspace/src/components/IdeaBox.tsx` · FR-113
- [ ] T229 [P] [US4] Brief, still as one page that saves by itself, in `apps/workspace/src/app/workspaces/[id]/brief/BriefForm.tsx` · FR-103, FR-113
- [ ] T230 [P] [US4] Plan and questions, in `apps/workspace/src/app/workspaces/[id]/generate/PlanForm.tsx`, `PlanWork.tsx`, and `Questions.tsx` · FR-113
- [ ] T231 [P] [US4] Brand with its sample, in `apps/workspace/src/app/workspaces/[id]/brand/BrandForm.tsx` and `BrandPreview.tsx` · FR-113
- [ ] T232 [P] [US4] Product editor and search, in `apps/workspace/src/app/workspaces/[id]/products/ProductForm.tsx` and `search/SearchWork.tsx` · FR-113
- [ ] T233 [P] [US4] Pictures, in `apps/workspace/src/app/workspaces/[id]/images/ImagesWork.tsx` and `PlaceEditor.tsx` · FR-113
- [ ] T234 [P] [US4] Preview and publishing, in `apps/workspace/src/app/workspaces/[id]/preview/` and `apps/workspace/src/app/workspaces/[id]/deploy/DeployWork.tsx` · FR-113
- [ ] T235 [P] [US4] Error and "not found", in `apps/workspace/src/app/error.tsx` and `not-found.tsx` · FR-113
- [ ] T236 [US4] Run all automatic tests, compare the words, and show the owner these pages beside `design-preview.html` · FR-103, FR-104, SC-102

**Checkpoint**: all 22 screens match the preview in light.

---

## Phase 7: User Story 5 - Work in the dark (P5)

**Goal**: light and dark on every page, and the choice stays.

**Independent Test**: switch to dark, open every page, sign out, and come back.

- [ ] T237 [P] [US5] Extend `tests/e2e/accessibility.spec.ts` to both modes, and add the switch, the device's setting, coming back, and no flash to `tests/e2e/menu.spec.ts` · FR-114, FR-115, NFR-101
- [ ] T238 [US5] Read and write the cookie `theme` as in the section "Light or dark" of `data-model.md`, in `apps/workspace/src/lib/theme.ts`, and put it onto the page in `apps/workspace/src/app/layout.tsx`. Let `color-scheme` follow it in `apps/workspace/src/app/tokens.css`. · FR-114, FR-115
- [ ] T239 [US5] Build the switch in `apps/workspace/src/components/ThemeSwitch.tsx`, and use it in the menu, the top bar of the home page, and the account pages · FR-114
- [ ] T240 [US5] Check every page in dark, and correct what is hard to see in `apps/workspace/src/app/tokens.css` and `globals.css`. Stores and pictures keep their colors. · NFR-101, SC-103

**Checkpoint**: both modes are complete.

---

## Phase 8: Final Checks

- [ ] T241 Confirm that nothing changed in `storefront/`, `sandbox/`, `apps/api/migrations/`, and `apps/api/src/store_builder/agents/`, with the command in `quickstart.md` · FR-116
- [ ] T242 [P] Check long names, many stores, text at 200%, and motion turned off, in `tests/e2e/menu.spec.ts` · edge cases in the spec
- [ ] T243 [P] Update the screens and the style in `SCREENS.md`, and the pages in `HOW-IT-WORKS.md` if the owner wants it · FR-117
- [ ] T244 Measure the speed on the real server with `tests/evaluation/page_times.cjs`, and record it in `docs/measurements.md` · NFR-106
- [ ] T245 Go through `quickstart.md` on a computer and on a real phone, and record the result in `docs/acceptance.md`. **Needs the owner.** · SC-101, SC-104, SC-106
- [ ] T246 Ask at least five people which step comes next. They can be the same five as before. Add the question to `docs/five-testers.md`. **Needs the owner.** · SC-105

---

## Order

```text
Five testers → Setup → Foundation → Story 1 → Story 2 → Story 3 → Story 4 → Story 5 → Final checks
```

- Story 1 needs the foundation. All other stories need Story 1.
- Story 3 and Story 4 need the frame of Story 2, because it decides how much room a page has. They do not need each other.
- Story 5 comes last, so that every page is checked in dark only once.

**At the same time**: T212 and T213. T220, T221, T222, T224, T225, and T226. T228 to T235. They change different files, except for
their styles in `globals.css`, which are added one after another.

## Smallest Useful Part

Phases 1 to 3 (T201 to T211): the whole product in the new look, with no page rearranged. It can go online, and it can be taken
back by undoing its commits.

## Requirement Coverage

| Requirement | Tasks | Requirement | Tasks |
|-------------|-------|-------------|-------|
| **FR-101** | T203, T204, T205, T208, T209 | **FR-113** | T228 to T235 |
| **FR-102** | T208, T209, T210 | **FR-114** | T237, T238, T239 |
| **FR-103** | T211, T218, T219, T227, T229, T236 | **FR-115** | T237, T238 |
| **FR-104** | T201, T211, T227, T236 | **FR-116** | T241 |
| **FR-105** | T212, T213, T214, T216, T217 | **FR-117** | T202, T243 |
| **FR-106** | T212 to T216 | **NFR-101** | T203, T237, T240 |
| **FR-107** | T212, T213, T216 | **NFR-102** | T213 |
| **FR-108** | T213, T216 | **NFR-103** | T209, T226 |
| **FR-109** | T212, T213, T216 | **NFR-104** | T207 |
| **FR-110** | T213, T217 | **NFR-105** | T204, T207 |
| **FR-111** | T220 to T226 | **NFR-106** | T244 |
| **FR-112** | T223 | **NFR-107** | T205, T206 |
