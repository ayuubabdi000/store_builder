# Tasks: Less Typing, From an Idea to a Live Link

**Input**: [spec.md](spec.md), [plan.md](plan.md), [implementation.md](implementation.md)

**State**: one text is enough (T786 to T791), and the name of a store follows its brand (T793).

**Tests**: written first, as in all phases before.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `PAGES` = `apps/workspace/src/app`. `[P]` = can be done beside others.

## Before This

- [ ] The final checks of 008 that need no owner: T780, T781, T782, T785

## Phase 1: Setup

- [x] T786 Write the migration `apps/api/migrations/0037_less_typing.py` with the new fields of `plan.md` · FR-803, FR-806

## Phase 2: One Text Is Enough, User Story 1 (P1)

**Goal**: a plan from one sentence. **Independent Test**: only a description, and no other field.

- [x] T787 [P] [US1] Write tests for a brief with only a description, with and without a country, another currency, a text that nobody understands, and forbidden goods, in `TESTS/integration/test_one_text.py` · FR-801 to FR-804
- [x] T788 [US1] Let `API/workspaces/briefs.py` and `API/agents/business.py` begin with one text: Somalia, a suggested name, and one question at most · FR-801 to FR-804
- [x] T789 [US1] Keep what the owner has changed when the AI makes the plan again, in `API/workspaces/summary.py` and `_save_spec` of `API/agents/graph.py` · FR-806
- [x] T790 [US1] Make the start one box, in `apps/workspace/src/components/IdeaBox.tsx` and `PAGES/workspaces/[id]/brief/`, with "More details" closed and filled in. No name is asked. · FR-801, FR-805
- [x] T791 [US1] Mark suggestions in the plan, in `PAGES/workspaces/[id]/generate/PlanForm.tsx` · FR-802

## Phase 3: Nothing Twice, User Story 2 (P1)

**Goal**: each detail once. **Independent Test**: the list of `spec.md`, page by page.

- [x] T792 [P] [US2] Write tests that known details arrive, that changed ones stay, and that no number or person's name is ever made up, in `TESTS/integration/test_nothing_twice.py` · FR-805 to FR-807
- [x] T793 [US2] Give the store in the list the name of its brand, in `API/commerce/brand.py` · FR-805
- [x] T794 [US2] Suggest the phone, who gets the money, and the first delivery area in `API/commerce/selling_routes.py` and `PAGES/workspaces/[id]/selling/` · FR-805, FR-807

## Phase 4: Publishing Gives the Link, User Story 3 (P1)

**Goal**: press, and get the link. **Independent Test**: a new account with a plan, on a phone.

- [x] T795 [P] [US3] Write tests for publishing without confirming and without a contact, before and after the day of credits, and for real orders that still need both, in `TESTS/integration/test_simple_publishing.py` · FR-808, FR-809, FR-811
- [x] T796 [US3] Write the contact while publishing, and let go of the confirmation from the day of credits, in `API/deployments/routes.py` and `API/trust/contact.py` · FR-808, FR-809
- [x] T797 [US3] Show what shoppers will see, and afterwards the link with open, copy, and WhatsApp, in `PAGES/workspaces/[id]/deploy/` and `apps/workspace/src/components/StoreLink.tsx` · FR-809, FR-810

**After this phase, the shorter way can be shown (MVP).**

## Phase 5: Pictures in the First Preview, User Story 4 (P2)

**Goal**: no gray boxes. **Independent Test**: 8 products, 8 pictures.

- [x] T798 [P] [US4] Write tests for a store with 8 products, two pictures that fail, a service that is off, stopping in the middle, and the exact credits in each case, in `TESTS/integration/test_pictures_with_store.py` · FR-812 to FR-814
- [x] T799 [US4] Add the price with pictures, and giving back only a part, in `API/credits/prices.py`, `API/jobs/queue.py`, and `UsageData.settle` · FR-813, FR-814
- [x] T800 [US4] Make the pictures as a step of `BUILD_STORE` in `API/commerce/provisioning.py`, with the code of `API/images/jobs.py` · FR-812, FR-814
- [x] T801 [US4] Show the price, the step, and the note about AI pictures in `PAGES/workspaces/[id]/preview/` · FR-812, FR-813

## Phase 6: The Whole Brand, User Story 5 (P2)

**Goal**: one brand for people and for AIs. **Independent Test**: the PDF beside the texts.

- [x] T802 [P] [US5] Write tests for the order of the agents, for what each one gets, and for work that waited during an update, in `TESTS/unit/test_supervisor.py` and `TESTS/integration/test_whole_brand.py` · FR-816
- [x] T803 [US5] Make the brand first, and give all of it to `API/agents/product.py` and `API/agents/design.py` · FR-816
- [x] T804 [P] [US5] Write tests for the PDF: each part, long and strange texts, a changed brand, and others who ask, in `TESTS/integration/test_brand_pdf.py` · FR-815
- [x] T805 [US5] Add `fpdf2`, build `API/commerce/brand_pdf.py`, and the button in `PAGES/workspaces/[id]/brand/` · FR-815

## Phase 7: Borders, User Story 6 (P3)

- [x] T806 [US6] **Needs the owner**: a screenshot of both places, or the names of the pages
- [x] T807 [US6] Make the idea box one input with one border, like a chat, in `components/IdeaBox.tsx` and `PAGES/globals.css`, with pictures before and after · FR-817

## Phase 8: Final Checks

- [x] T808 Write `tests/e2e/one-text.spec.ts` for the whole way, and count fields and presses · NFR-801, NFR-802
- [x] T809 Correct the browser tests that fill in the old fields, 004 and 001 where this replaces them, and the legal draft about the contact · NFR-803
- [ ] T810 Measure how long a store takes with pictures, and write it into `docs/measurements.md`
- [ ] T811 Try 10 different texts with the real AI. **Needs the owner's yes**, because it uses your AI service. · SC-801, SC-803
- [x] T812 ~~Ask a lawyer whether a store's name and an email address are enough. **Needs the owner.**~~ **Dropped by the owner on 2026-12-31.** Nobody was asked.
- [ ] T813 Run all tests, write the results into `TRACKER.md`, and say plainly what is not proven

## Phase 9: Better Agents

What was weak was found on 2026-12-28 by reading the code beside LangChain's own guide. The owner wants all seven fixed.

- [x] T814 Count answers, tokens, time, and answers asked for again, for each agent, in `API/jobs/queue.py`, `apps/api/migrations/0038_agents.py`, and on the page "Earnings"
- [x] T815 Search the marketplaces while the brand is made, in `API/agents/graph.py` and `API/agents/product.py`
- [x] T816 Let the review read descriptions and the tone, and send unclear texts back once, in `API/agents/review.py`
- [x] T817 Check single products and samples for words that the brand avoids, and name a word that stays, in `API/agents/product.py`
- [x] T818 Ask services for the exact form of an answer, and stop if they refuse, in `API/models_gateway/compatible.py`
- [x] T819 Allow more than one request at the same time, with `CODING_MODEL_AT_ONCE`
- [x] T820 Write the scoring with 10 invented texts in `tests/evaluation/texts.py`. It tries itself with the pretended AI.
- [ ] T821 Score with the real AI, once before and once after each doubtful change. **Needs the owner's yes** (the same as T811).

## Order

```text
008 final checks -> Setup -> US1 -> US2 -> US3 -> show it -> US4 -> US5 -> US6 -> Final checks
```

US4 and US5 do not need each other. Borders can come at any time, once there is a picture.

**36 tasks**, of which 4 need the owner (T806, T811, T812, T821).
