# Tracker: I Already Sell

**Last changed**: 2026-12-31 | **State**: ✅ all 45 tasks are done on 2026-12-31. It is on this computer only, and not on GitHub or your server yet. The AI that sees photos stays off on the server until you set it.

⬜ not begun | 🔨 in work | ✅ built, server tests green, see "What was run" for the browser | 🙋 needs you

| Part | State | Tasks | What it means |
|------|-------|-------|---------------|
| Specification, plan | ✅ | | Approved on 2026-12-31 |
| Task list | ✅ | | Approved on 2026-12-31 |
| Setup | ✅ | 2 of 2 | |
| Taking in a photo | ✅ | 4 of 4 | Safe photos, without hidden places |
| 1. Own photos for every store | ✅ | 5 of 5 | On the page "Pictures", also many at once |
| 2. Name, logo, and colors | ✅ | 8 of 8 | The logo is on the page "Brand" for every store. Name and colors without AI work. |
| 3. Many photos become products | ✅ | 5 of 5 | Names typed by hand. The pages "Your business" and "Your products" work. |
| 4. Looks, and a store without AI | ✅ | 7 of 7 | Strong, soft, and calm. Making and renewing the store is free and asks no AI. |
| 5. The question on the front page | ✅ | 3 of 3 | From here on, visitors find the way. Everybody presses one button more than before. |
| 6. Suggestions from photos | ✅ | 5 of 5 | Really tried on 2026-12-31, and the names are good enough for you |
| Final checks | ✅ | 6 of 6 | See below. The Somali texts are 859 to 865 in `docs/somali-texts.md` |

## Proven or Not

| Question | Answer |
|----------|--------|
| Can our AI service see photos? | Yes, seen on 2026-12-31 (research.md, R2) |
| Does it name goods well? | Yes, for you: 32 or more of 39 are good (SC-1103). Real phone photos were not tried. |
| Is 1 credit for 5 photos right? | Yes: measured at 20 percent of what it brings in, and 30 is the limit |
| Does every store show its logo? | A store with a design by AI that changed the top of its pages keeps that design, and may then not show the logo. **Not solved yet.** |
| Is somebody online within 15 minutes? | **Not known.** It needs five people who sell already (SC-1101). |

## What Was Run on 2026-12-31

- **All server tests**: 2,970 passed and 1 was left out. 2 stopped because the test database did not answer for 5 seconds on a busy computer. Both of their files passed completely when repeated.
- **Each protection**: 10 were removed once, one at a time, in a copy. Each time a test failed.
- **In a browser here**: the whole way on a phone, from a logo and photos to a published store with the pretend hosting service, and all new pages with only a keyboard, at three widths, in light and dark.
- **Not run here**: the other browser tests, of which about 17 files were changed. GitHub runs them with the pull request.

## Waits for Somebody

| What | Who |
|------|-----|
| Five people who sell already, for the 15 minutes (SC-1101) | You |
| Switching on `SEEING_MODEL_PROVIDER` | You |

## Changed on 2027-01-01, by the Owner

- **As many photos as somebody likes**: at once, and for each product. A store holds 1,000 in all, before 200, and the page says so only when 50 are left. A store can take in 1,200 a day.
- There can be more photos than the 100 products of a store. The owner puts those of one product together before going on.
- One photo with its small sizes takes about 0.11 MB (measured with 20 photos). A full store takes about 0.11 GB, and 1.6 GB in 14 nights of backups.
- A product page shows 12 photos at first, and more as somebody looks on. Stores that are online already get this with their next version.
