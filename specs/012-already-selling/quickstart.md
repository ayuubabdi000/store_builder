# Quickstart: I Already Sell

**No test asks a real AI.** All photos are drawn by the tests, and all goods are invented.

| Try | See |
|-----|-----|
| `tests/unit/test_logo_colors.py` | Colors of a logo, a light one made darker, and the plate behind it |
| `tests/unit/test_own_arrangement.py` | 1, 12, and 100 products, and 1 to 15 categories, all pass the present checks |
| `tests/unit/test_photo_words.py` | Prices, sizes, materials, brands, people, and orders inside a photo never come through |
| `tests/unit/test_seeing.py` | Recorded shapes of answers: good, broken, busy, and used up for today |
| `tests/integration/test_own_way.py` | From the question to a store version with the AI switched off (SC-1105) |
| `tests/integration/test_photo_drafts.py` | Many at once, one bad, twice the same, a broken connection, together and apart, and typing while the AI looks |
| `tests/integration/test_photo_credits.py` | 1, 5, 6, and 30 photos, and 3 of 7 that did not arrive |
| `tests/security/test_who_sees_photos.py` | Two owners, a helper, and a shopper, hidden places (SC-1106), and what is sent to the AI (SC-1107) |
| `tests/e2e/own.spec.ts` | The whole way on a phone, and "I have an idea" as before. GitHub runs it, not this computer. |

## By hand

With `SEEING_MODEL_PROVIDER=stand_in`: open the front page signed out, choose "I already sell", sign up, choose 10 photos, put two together, enter one price for all, leave delivery for later, choose a look, and make the store.

## With the real AI (needs the owner's yes)

40 photos of invented goods, once. Written down: how many names a person accepts, everything that cannot be seen in the photo, and the real use for each photo.

## On the server

Set `SEEING_MODEL_PROVIDER=cloudflare` in Dokploy. Without it, the way works, and owners type names and descriptions.
