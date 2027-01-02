---
description: "Tasks for I Already Sell"
---

# Tasks: I Already Sell

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/api.md](contracts/api.md)

**State**: approved by the owner on 2026-12-31. Building.

**Tests**: written first, with drawn photos and invented goods. **No task asks a real AI**, except T945 after the owner's yes.

**Short names**: `API` = `apps/api/src/store_builder`, `TESTS` = `apps/api/tests`, `APP` = `apps/workspace/src`, `PAGES` = `APP/app/workspaces/[id]`, `SHOP` = `storefront/src`, `DM` = `data-model.md`. *After* = depends on. *Then* = what must be true.

## Phase 1: Setup

- [x] T908 Write the migration `apps/api/migrations/0044_own_things.py` with DM `stores.way`, `stores.look`, `stores.photos_allowed`, `stores.photos_to_ai`, DM `store_images.kind`, `store_images.job_id`, `store_images.own`, `store_images.added_by`, `store_images.fingerprint`, `store_images.colors`, and the collection DM `photo_drafts`. Add it to `STORE_COLLECTIONS` in `API/core/database.py`, to `API/accounts/export.py`, and to the examples in `TESTS/security/test_store_isolation.py` and `TESTS/filled.py` · FR-1128, FR-1129 · *Then*: it runs twice, the version before still works, and drafts are downloaded and deleted with the store
- [x] T909 [P] Keep the settings of 3 stores from before in `TESTS/recorded/`, and write a test in `TESTS/unit/test_store_config.py` that they stay the same letter by letter, and that an older storefront still accepts them · FR-1129 · *Then*: it passes now, and must pass after every later phase

## Phase 2: Taking in a photo (needed by all)

- [x] T910 [P] Write tests with hidden places, photos on their side, wrong kinds, too large, too small, damaged, and the same photo twice, in `TESTS/integration/test_own_photos.py` · FR-1114, SC-1106
- [x] T911 [P] Write tests with two owners, a helper for products, a helper for orders, and a shopper, in `TESTS/security/test_who_sees_photos.py` · FR-1111, FR-1115, FR-1128, SC-1107
- [x] T912 Build `API/own/photos.py`: read one body up to 10 MB, one at a time, draw it again, give it white edges, know it by DM `store_images.fingerprint`, and keep the limits of 200 pictures and 300 uploads a day for each store · FR-1112, FR-1114 · *After* T908, T910 · *Then*: the same number sent twice gives one photo
- [x] T913 Build `POST /own/photos-allowed` in `API/own/routes.py` with DM `stores.photos_allowed`, and refuse every photo and logo before it · FR-1115 · *After* T911, T912 · *Then*: helpers read "Ask the owner"

## Phase 3: Own photos for everybody, User Story 5 (P2, first because the others are built on it)

**Goal**: every store can show real photos. **Independent test**: replace an AI picture with an own photo, and see it in the store.

- [x] T914 [US5] Build `POST /products/{product}/photos` in `API/own/photos.py`, with at most 5 for each product, and add it to `API/workspaces/allowed.py` · FR-1111 · *After* T913 · *Then*: the first photo replaces the placeholder, and "make missing pictures" leaves the product out
- [x] T915 [US5] Show `own` in `API/images/routes.py`, and keep the owner's original when the AI changes a copy · FR-1123 · *After* T914
- [x] T916 [US5] Give each product its `number` from the table in `API/commerce/products.py` · FR-1122 · *After* T914
- [x] T917 [US5] Build `APP/components/AddPhotos.tsx`: many at once, two at the same time, progress, a reason for each bad one, sending again after a broken connection, and the owner's word before the first one · FR-1112, FR-1115 · *After* T913
- [x] T918 [US5] Use it in `PAGES/images/` and `PAGES/products/`, choose the first photo, and give many photos to products, where a file named like a product's number is suggested · FR-1111, FR-1122 · *After* T915 to T917

**Checkpoint**: can go to GitHub by itself.

## Phase 4: Name, logo, and colors, User Story 3 (P1)

**Goal**: customers recognize the shop. **Independent test**: name, logo, and color with the AI switched off.

- [x] T919 [P] [US3] Write tests for colors of a logo, a very light color, a logo without color, and the plate behind it, in `TESTS/unit/test_logo_colors.py` · FR-1108, FR-1109
- [x] T920 [US3] Build `API/own/colors.py` · FR-1109 · *After* T919 · *Then*: words on every result pass the present contrast rule
- [x] T921 [US3] Build `PUT` and `DELETE /logo` in `API/own/photos.py`, with DM `store_images.colors`, see-through parts, and the shape as it came · FR-1108 · *After* T913, T920
- [x] T922 [US3] Add the optional `logo` to `API/commerce/store_config.py`, `API/commerce/provisioning.py`, and `storefront/config.schema.json`, left out completely when there is none, and keep a logo that a version shows · FR-1108, FR-1129 · *After* T909, T921
- [x] T923 [US3] Show it in `SHOP/components/Header.tsx`, `SHOP/lib/config.ts`, and `SHOP/styles/globals.css`, with its plate, and the name for screen readers · FR-1108 · *After* T922 · *Then*: without a logo, the page is as before
- [x] T924 [US3] Add the logo to `PAGES/brand/` for stores of both ways · FR-1108, FR-1110 · *After* T921
- [x] T925 [P] [US3] Write tests for a brand by rules and for `PUT /own/business`, in `TESTS/integration/test_own_way.py` · FR-1107, FR-1110
- [x] T926 [US3] Build `API/own/branding.py`, and `GET /own`, `PUT /own/business`, and DM `stores.way` in `API/own/routes.py`, `API/workspaces/routes.py`, and `service.py`. It saves brief, contact, and brand together · FR-1105, FR-1107, FR-1110 · *After* T920, T925 · *Then*: nothing is asked twice, and no AI is needed

**Checkpoint**: can go to GitHub by itself. The new addresses exist, and no page leads to them yet.

## Phase 5: From photos to products, User Story 2 (P1), without AI

**Goal**: many photos become products. **Independent test**: 10 photos, 10 names, 10 prices, 10 products.

- [x] T927 [P] [US2] Write tests for 30 at once with one bad, a broken connection, together and apart, one price for all, a newer change on another device, and 100 products, in `TESTS/integration/test_photo_drafts.py` · FR-1112, FR-1113, FR-1118 to FR-1120
- [x] T928 [US2] Build adding, reading, changing, and removing drafts in `API/own/drafts.py`, with DM `photo_drafts.position`, `.photos`, `.name`, `.description`, `.category`, `.price_minor`, `.options`, and `.revision` · FR-1105, FR-1112, FR-1120 · *After* T926, T927
- [x] T929 [US2] Add putting together, taking apart, and one price for empty ones · FR-1113, FR-1119 · *After* T928 · *Then*: no photo is ever lost or in two drafts
- [x] T930 [US2] Build `POST /photo-drafts/finish`, which makes products that wait for today's approval, and take the currency of an own store from its brief in `API/commerce/products.py` and `API/marketplace/{routes,jobs}.py` · FR-1118, FR-1122, FR-1127 · *After* T929 · *Then*: rules for forbidden goods hold, and a missing name or price stops it with the names of the drafts
- [x] T931 [US2] Build `PAGES/own/business/` and `PAGES/own/products/` like the preview, with everything saved while typing, and the ways to a table and to typing by hand · FR-1103, FR-1105, FR-1107, FR-1112, FR-1113, FR-1119, FR-1120, FR-1122 · *After* T917, T924, T930

## Phase 6: Look and publish, User Story 4 (P1)

**Goal**: a store online without AI. **Independent test**: each look, a publication, and a test order.

- [x] T932 [P] [US4] Write tests for 1, 12, and 100 products and 1 to 15 categories, in English and Somali, in `TESTS/unit/test_own_arrangement.py` · FR-1125, FR-1126
- [x] T933 [US4] Build `API/own/arranging.py` with the present shape of an arrangement and the present checks · FR-1126 · *After* T932
- [x] T934 [US4] Build `make_own_store` in `API/commerce/provisioning.py`, `API/jobs/registry.py`, and `API/credits/prices.py`: free, without a plan, without AI, and without new pictures. Updates of own stores use the same rules · FR-1123, FR-1125, FR-1126 · *After* T930, T933 · *Then*: the way from the start to a version passes with every AI switched off (SC-1105)
- [x] T935 [US4] Add the looks "strong", "soft", and "calm" (DM `stores.look`) to `API/commerce/store_config.py`, `API/own/routes.py`, `storefront/config.schema.json`, `SHOP/app/layout.tsx`, and `SHOP/styles/globals.css` · FR-1125, FR-1129 · *After* T909, T922 · *Then*: a store without a look is as before, and a design by AI still wins
- [x] T936 [US4] Build `PAGES/own/selling/` with the present records for payment and delivery, and "Later" with what waits for it · FR-1124 · *After* T931
- [x] T937 [US4] Build `PAGES/own/look/`: three small pictures with the owner's products, "Make my store", the present preview, and the present publishing with its link to share · FR-1125, FR-1126 · *After* T934 to T936
- [x] T938 [US4] Give own stores their four steps in `API/workspaces/steps.py`, `APP/lib/steps.ts`, and `APP/components/Menu.tsx`, with a plan, suppliers, and AI pictures as extra help · FR-1103, FR-1105, FR-1127 · *After* T937 · *Then*: after publishing, the menu for running a store is the same as for others

**Checkpoint**: the whole short way works by its address.

## Phase 7: The question, User Story 1 (P1)

**Goal**: everybody finds their way. **Independent test**: each answer, signed out and signed in.

- [x] T939 [US1] Build `PUT /own/way` in `API/own/routes.py`, with tests in `TESTS/integration/test_own_way.py` that nothing entered is lost · FR-1104 · *After* T926
- [x] T940 [US1] Build `APP/components/Question.tsx`, and use it in `APP/app/page.tsx` and `APP/app/workspaces/page.tsx`. The answer waits on the device through signing up, like the idea today, in `APP/lib/unsaved.ts` · FR-1101, FR-1102, FR-1104 · *After* T938, T939 · *Then*: "I have an idea" leads to today's box and way
- [x] T941 [US1] Say before the first step what needs a paid plan, what it costs, and what works without one, once credits have begun, in `PAGES/own/` · FR-1106 · *After* T940

**Checkpoint**: can go to GitHub. This is the smallest useful whole.

## Phase 8: Suggestions from photos, User Story 2 (P1), with AI

**Goal**: the owner types only prices. **Independent test**: 10 photos with the pretend AI.

- [x] T942 [P] [US2] Write tests for recorded answers in `TESTS/unit/test_seeing.py`, for words that must not come through in `TESTS/unit/test_photo_words.py`, and for 1, 5, 6, and 30 photos and 3 of 7 that did not arrive in `TESTS/integration/test_photo_credits.py` · FR-1116, FR-1117, FR-1121
- [x] T943 [US2] Build `API/models_gateway/seeing.py` with `off`, `stand_in`, and `cloudflare`, the setting `SEEING_MODEL_PROVIDER` in `API/core/config.py`, and its line in `README.md` · FR-1116 · *After* T942 · *Then*: `stand_in` is refused on a real website, and tests can't reach a real address
- [x] T944 [US2] Build the job `suggest_from_photos` in `API/own/suggesting.py` and `API/agents/product.py`, with DM `stores.photos_to_ai`, `photo_drafts.suggested`, and `photo_drafts.looked`, its price in `API/credits/{prices,costs}.py`, and only for what arrived · FR-1116 to FR-1118, FR-1121 · *After* T928, T943 · *Then*: typed words win, no price is ever written, and photos go nowhere without the owner's yes
- [x] T945 [US2] **Needs the owner's yes**: try 40 photos of invented goods once with the real service, on the free plan, and prepare a page in `docs/scores/` for a person to judge the names · SC-1103, SC-1104, SC-1109 · *After* T944 · *Then*: the form of the request and the real use are known. The price of 1 credit for 5 photos is confirmed, or asked about again. **Done on 2026-12-31** with 39 photos (`experiments/photos/run.py`). The owner counts 32 or more as good, so SC-1103 is reached. 1 credit for 5 photos holds.
- [x] T946 [US2] Show the suggestions in `PAGES/own/products/`: the question before the first time, price, progress, "Suggested by the AI. Please check it.", and what to do when it does not work · FR-1116, FR-1118, FR-1121 · *After* T931, T944

**Checkpoint**: can go to GitHub. It stays switched off on the server until T945 is good enough.

## Phase 9: Final checks

- [x] T947 Put all new words into `APP/texts/en.ts` and `APP/texts/so.ts`, and the Somali ones into `docs/somali-texts.md` · FR-1130 · *After* T946 · *Then*: Somali stays off until a speaker has approved it
- [x] T948 [P] Write `tests/e2e/own.spec.ts` for a phone: the whole way, a logo, and "I have an idea" as before, and add the new pages to `tests/e2e/accessibility.spec.ts` · SC-1102, SC-1108 · *After* T946 · *Then*: GitHub runs it, and not this computer
- [x] T949 [P] Add photos and logos to `docs/personal-data.md`, the example text for the privacy page in `APP/texts/legal/` for the lawyer, and the new setting to `infra/server/README.md` · FR-1116, FR-1128 · *After* T943
- [x] T950 Remove each guard named in `plan.md` once, and see that a test fails · FR-1115 to FR-1118, FR-1121, FR-1128 · *After* T946
- [x] T951 Run all server tests, page tests, types, and style in the background, and look at each new page in light and dark at the width of a phone and of a computer · *After* T947 to T950
- [x] T952 Complete `TRACKER.md`, and say plainly what is not proven · SC-1101 needs five people who sell already · *After* T951

## Order

```text
Setup ─▶ Taking in a photo ─▶ US5 ─▶ US3 ─▶ US2 without AI ─▶ US4 ─▶ US1 ─▶ US2 with AI ─▶ Final checks
```

**Side by side**: test tasks marked [P], and T920 beside T914 to T918. T945 can be tried as soon as T944 is done, while pages are built.

**45 tasks**: setup 2, photos 4, US5 5, US3 8, US2 10, US4 7, US1 3, final checks 6. One needs the owner's yes. Smallest useful part: Phases 1 to 3. The whole short way without AI: Phases 1 to 7.
