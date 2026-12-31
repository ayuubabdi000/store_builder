---
name: Store Builder
description: A calm workspace in which people without technical knowledge make and run an online store.
colors:
  canvas: "light-dark(#fbfcfd, #0b0e13)"
  sidebar: "light-dark(#f6f7f9, #0a0d13)"
  surface: "light-dark(#ffffff, #111721)"
  subtle: "light-dark(#f1f4f7, #151c26)"
  tint: "light-dark(#e9f4f2, #102329)"
  line: "light-dark(#e3e7ec, #232b37)"
  field: "light-dark(#7c8794, #5d6b7d)"
  ink: "light-dark(#10151c, #e9edf3)"
  second: "light-dark(#3b4552, #c6cdd8)"
  body: "light-dark(#4e5865, #a6aebb)"
  muted: "light-dark(#66707c, #8b95a3)"
  link: "light-dark(#15748f, #63a8d8)"
  bad: "light-dark(#b4232b, #f19399)"
  warn: "light-dark(#8a5a12, #e8be72)"
  danger: "#b4232b"
  on-accent: "#ffffff"
  accent-a: "#1f66c7"
  accent-b: "#12758f"
  accent-c: "#0f7a70"
  deep-b: "#146a72"
  focus: "#2c7be5"
typography:
  display:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "clamp(2.25rem, 7vw, 3.75rem)"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Geist, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 500
rounded:
  s: "8px"
  m: "10px"
  l: "12px"
  xl: "18px"
components:
  button-primary:
    textColor: "{colors.on-accent}"
    rounded: "{rounded.m}"
    padding: "0.5rem 1.25rem"
    height: "2.75rem"
  button-quiet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.m}"
    padding: "0.5rem 1.25rem"
    height: "2.75rem"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.m}"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.l}"
    padding: "clamp(1rem, 4vw, 1.5rem)"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.m}"
    padding: "0.6rem 0.75rem"
    height: "2.75rem"
  tag:
    backgroundColor: "{colors.subtle}"
    textColor: "{colors.second}"
    rounded: "{rounded.s}"
    padding: "0.125rem 0.625rem"
---

# Design System: Store Builder

Read from `apps/workspace/src/app/tokens.css` and `globals.css` on 2026-12-30. It describes the workspace only. Each store in `storefront/` takes its colors and font from its own brand.

## Overview

A light, calm workspace for people who are not experts. Cool white surfaces, thin lines, soft shadows, and one blue-to-green color for what matters most. Every color has a light and a dark value, and the device decides until somebody chooses.

A named guiding picture ("north star") does not exist in the project, and none was invented here.

**Key Characteristics:**
- Quiet surfaces, and one strong button for the next step
- Large, readable text and controls
- Plain words before icons: every icon has a word beside it, or a name for screen readers
- The same page in light and dark

## Colors

Cool neutrals with one blue-green family.

### Primary
- **Accent gradient** (120deg, #1f66c7 to #12758f at 55% to #0f7a70): the main button. Dark enough for white text.
- **Deep teal** (#146a72): the sales box and the side of the brief. The front page and account pages use the deep gradient (#17528d, #146a72, #0f6e5a).
- **Link** (light #15748f, dark #63a8d8): links, and what is chosen, together with the tint.

### Neutral
- **Canvas, Sidebar, Surface, Subtle**: page, menu, cards, and quiet fills.
- **Ink, Second, Body, Muted**: headings, labels, normal text, and hints.
- **Line** separates. **Field** is the darker line around what can be typed in.

### Messages
- **Bad** for errors and for buttons that take something away, **Warn** for examples and things to notice, **Tint** for success.

### Named Rules
**The One Place Rule.** Colors stand only in `tokens.css`. `tests/tokens.test.ts` checks them.
**The Readable Rule.** Text has at least 4.5 to 1, in light and in dark.

## Typography

**Display Font:** Geist. **Body Font:** Inter. Both are served from the site itself.

### Hierarchy
- **Display** (600, clamp(2.25rem, 7vw, 3.75rem)): only the front page and the box for an idea.
- **Headline** (600, 1.75rem): the name of a page.
- **Title** (600, 1.25rem): the name of a card or a part.
- **Body** (400, 1rem, 1.5): normal text.
- **Label** (500, 0.9375rem): labels and hints. The smallest text is 0.8125rem (13 pixels).

## Layout

- A menu of 17.5rem at the left from 53.75em, and a "Menu" button below that. The operator's menu changes at 60rem.
- Pages are at most 76rem wide. Pages with only forms and cards are 52rem (`.slim`), and typed fields at most 47rem.
- Distances in use: 0.375, 0.5, 0.75, 1, 1.25, and 1.5rem. There are no tokens for them.
- Lists of cards fill the width by themselves, from 16 or 17rem for each card.

## Elevation & Depth

Flat, with a soft shadow.
- **Low** (`0 2px 8px -1px`): cards and quiet buttons.
- **High** (`0 12px 36px -12px`): the box for an idea, the preview of a store, and questions on the page.
- Two soft lights lie behind every page.

## Shapes

Corners: 8px for labels, 10px for buttons and fields, 12px for cards, 18px for large boxes. Lines are 1px. The box for an idea is a pill with 1.75rem.

## Components

- **Button, main**: gradient, white text, 44 pixels high. One for each part of a page. Hover is a little brighter.
- **Button, quiet**: white with a thin line. For everything beside the main step.
- **Button, danger**: solid red for the last step, and red text on white for opening the question.
- **Disabled button**: dashed line on a quiet fill.
- **Focus**: 3px outline in #2c7be5, 2px away, on everything.
- **Card**: surface, thin line, 12px, low shadow. Its heading is a title.
- **Field**: label above, hint below or beside it, darker line. A mistake turns the line red and says what to do.
- **Tag**: small quiet label for a state. "good" and "warn" have their own colors.
- **Question on the page**: `lib/ask.ts`, a small dialog. Escape means no.
- **Steps of the AI**: a list with "Done", "Working", and "Did not work", and a thin bar.

## Do's and Don'ts

### Do:
- **Do** use the colors of `tokens.css`, and give each new color a light and a dark value.
- **Do** keep controls at least 2.75rem (44px) high.
- **Do** ask before something is taken away, in a sentence that says what stays.

### Don't:
- **Don't** write a color into a component or into `globals.css`.
- **Don't** use color alone to say something. A word always stands beside it.
- **Don't** put a card into a card.
- **Don't** give a store of an owner the look of the workspace.
