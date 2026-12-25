# Quickstart Validation: Workspace Redesign

How to prove that the redesign is right. Setup is in [README.md](../../README.md).

## Automatic checks

```powershell
uv run --directory apps/api pytest
```

```powershell
npm --prefix apps/workspace test
```

```powershell
npm --prefix tests/e2e test
```

```powershell
npm --prefix tests/e2e run test:published
```

| Check | Expect | Covers |
|-------|--------|--------|
| `test_steps.py` | Each step has the right state at each stage, and another owner gets 404 | FR-105 to FR-107, FR-109 |
| `tokens.test.ts` | No color outside `tokens.css`, and every pair of text and background is readable in both modes | FR-101, NFR-101 |
| `menu.spec.ts` | The menu at each stage, on a computer and a phone, with a keyboard, and light and dark | FR-105 to FR-110, FR-114, FR-115 |
| `accessibility.spec.ts` | Every page, both modes, three widths, sizes of buttons and text | NFR-101 to NFR-105 |
| All earlier journeys | They still pass | FR-103, SC-102 |

## By eye

Open [design-preview.html](../../design-preview.html) beside the real website.

| Step | Do this | Expect |
|------|---------|--------|
| 1 | Choose each owner screen in the preview, and open the same page | The same look and arrangement, with today's words |
| 2 | Repeat it with "Dark" and with "Phone" | The same |
| 3 | Open the website on a real phone | Everything can be read and pressed, and the menu works |
| 4 | Set the device to dark, and open the website in a private window | It is dark from the first moment |
| 5 | Open a published store | It looks exactly as before |

## Nothing else changed

```powershell
git diff --stat main -- storefront sandbox apps/api/migrations apps/api/src/store_builder/agents
```

It must print nothing (FR-116).

## Speed

Run `tests/evaluation/page_times.cjs` as before, and compare the result with [measurements.md](../../docs/measurements.md) (NFR-106).
