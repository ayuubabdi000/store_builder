# Research: Workspace Redesign

**Date**: 2026-12-25

## Decisions

| Topic | Decision | Why | Rejected |
|-------|----------|-----|----------|
| Styling | Keep one plain stylesheet and its class names | 375 places use the names, and the browser tests rely on them. A new system would change every page twice. | Tailwind, CSS modules, or a component package |
| Colors in two modes | `light-dark()` with `color-scheme` | One list with both values beside each other. The device's choice works without any script. All current browsers have it since 2024. | Two lists of variables, which can drift apart |
| Remembering the choice | A cookie with one word | The server knows it before sending the page, so nothing flashes. It holds nothing personal. | The browser's local storage (flashes), or the account (needs a database change) |
| Default mode | What the device is set to | It is what people expect. The spec allows a switch on every page. | Always light |
| Menu in a layout | A layout for all pages of one store | It stays in place while moving between pages | The menu inside each page, which is drawn again every time |
| State of the steps | One new read-only route | One request, and one place with the rules | Six existing requests for each page |
| Steps not possible yet | They open their page, which already explains what is missing | No new messages, and nobody meets a dead button | Disabled entries, which cannot explain themselves on a phone |
| Phone menu | The browser's own `dialog` element | It keeps the keyboard inside, closes with Escape, and returns the focus by itself | An own solution, which often gets one of these wrong |
| Icons | About 25 Lucide paths in one file | No package for 25 small drawings | The `lucide-react` package |
| Fonts | Geist and Inter, downloaded while building | The way that the workspace already uses. Both have an open license. | Loading them from Google in the browser, which contacts another website |

## Colors that differ from the design kit

White on the kit's button gradient reaches 4.1, 3.6, and 3.1 to 1, and its small gray text 3.1. WCAG AA needs 4.5. The replacements
in HOW-IT-FITS.md reach 5.0 to 5.9. The kit's own colors stay for the logo, progress bars, and decoration.

All 30 screens of the preview were checked with these colors on 2026-12-25, in light, in dark, and at phone size. No problem was
found.

## Not checked yet

- How the design looks on a real phone. Only a narrow window on a computer was used.
- Whether testers understand the menu better than today's pages (SC-105).
